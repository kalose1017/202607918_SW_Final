"""제출 API: 202 접수, 채점 후 결과 조회, 학생 응답의 정보 노출 범위 (FR-07, FR-08)."""

from collections.abc import Callable

from fastapi.testclient import TestClient

from app.bootstrap import Container
from app.domain.enums import Verdict
from app.domain.ports import CaseOutcome, CodeRunner, RunResult
from app.services.grading_service import GradingService
from tests.fakes import ScriptedRunner
from tests.world import HIDDEN_INPUT, REFERENCE, World

Login = Callable[[str], dict[str, str]]


def _grading(api: TestClient, runner: CodeRunner | None = None) -> GradingService:
    container: Container = api.app.state.container  # type: ignore[attr-defined]
    return container.grading_service(runner)


def _submit(api: TestClient, headers: dict[str, str], assignment_id: int, code: str = REFERENCE):
    return api.post(
        f"/api/assignments/{assignment_id}/submissions",
        json={"language": "JAVA", "source_code": code},
        headers=headers,
    )


def test_submit_returns_202_and_queued(api: TestClient, world: World, login: Login) -> None:
    response = _submit(api, login("student01"), world.assignment_id)

    body = response.json()
    assert response.status_code == 202
    assert body["status"] == "QUEUED"
    assert body["attempt_no"] == 1
    assert body["student_username"] is None


def test_graded_result_hides_hidden_test_details_from_student(
    api: TestClient, world: World, login: Login
) -> None:
    submission_id = _submit(api, login("student01"), world.assignment_id).json()["id"]
    assert _grading(api).grade_next() == submission_id

    response = api.get(f"/api/submissions/{submission_id}", headers=login("student01"))

    body = response.json()
    assert body["view"] == "student"
    assert body["status"] == "GRADED"
    assert body["score"] == 100.0
    assert body["passed_count"] == body["test_count"] == 2
    public, hidden = body["results"]
    assert public["is_hidden"] is False
    assert public["actual_output"] == "3\n"
    assert hidden == {
        "is_hidden": True,
        "test_case_id": world.hidden_case_id,
        "name": "히든 1",
        "weight": 60,
        "verdict": "AC",
        "points": 60.0,
    }
    assert HIDDEN_INPUT.strip() not in response.text


def test_instructor_sees_hidden_details_and_student_name(
    api: TestClient, world: World, login: Login
) -> None:
    submission_id = _submit(api, login("student01"), world.assignment_id).json()["id"]
    _grading(api).grade_next()

    body = api.get(f"/api/submissions/{submission_id}", headers=login("prof01")).json()

    assert body["view"] == "instructor"
    assert body["student_username"] == "student01"
    assert body["results"][1]["input_data"] == HIDDEN_INPUT


def test_compile_error_message_is_shown_to_student(
    api: TestClient, world: World, login: Login
) -> None:
    submission_id = _submit(api, login("student01"), world.assignment_id, "class Main {").json()[
        "id"
    ]
    _grading(api).grade_next()

    body = api.get(f"/api/submissions/{submission_id}", headers=login("student01")).json()

    assert body["score"] == 0.0
    assert "괄호" in body["compile_output"]
    assert {r["verdict"] for r in body["results"]} == {"CE"}


def _stderr_runner(stderr: str) -> ScriptedRunner:
    """모든 테스트에서 런타임 오류와 stderr를 내는 실행기."""
    return ScriptedRunner(
        lambda a: RunResult(
            compiled=True,
            compile_output="",
            outcomes=[CaseOutcome(c.id or 0, "", stderr, 3, Verdict.RE) for c in a.test_cases],
        )
    )


def test_runtime_stderr_of_hidden_test_is_not_exposed(
    api: TestClient, world: World, login: Login
) -> None:
    secret = "Exception at input 999"
    submission_id = _submit(api, login("student01"), world.assignment_id).json()["id"]
    _grading(api, _stderr_runner(secret)).grade_next()

    response = api.get(f"/api/submissions/{submission_id}", headers=login("student01"))

    assert response.json()["results"][0]["stderr"] == secret  # 공개 테스트는 보여 줌
    assert response.text.count(secret) == 1  # 히든 테스트의 stderr는 응답에 없음


def test_other_student_gets_404_for_submission(api: TestClient, world: World, login: Login) -> None:
    submission_id = _submit(api, login("student01"), world.assignment_id).json()["id"]

    response = api.get(f"/api/submissions/{submission_id}", headers=login("student02"))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "SUBMISSION_NOT_FOUND"


def test_submission_history_paging(api: TestClient, world: World, login: Login) -> None:
    headers = login("student01")
    for _ in range(3):
        _submit(api, headers, world.assignment_id)

    page = api.get("/api/submissions?limit=2&offset=0", headers=headers).json()

    assert page["total"] == 3
    assert [item["attempt_no"] for item in page["items"]] == [3, 2]


def test_instructor_history_filtered_by_assignment(
    api: TestClient, world: World, login: Login
) -> None:
    _submit(api, login("student01"), world.assignment_id)

    page = api.get(
        f"/api/submissions?assignment_id={world.assignment_id}", headers=login("prof01")
    ).json()

    assert page["items"][0]["student_username"] == "student01"


def test_submit_rule_violations(api: TestClient, world: World, login: Login) -> None:
    headers = login("student01")

    wrong_language = api.post(
        f"/api/assignments/{world.assignment_id}/submissions",
        json={"language": "CPP", "source_code": "int main(){}"},
        headers=headers,
    )
    empty = api.post(
        f"/api/assignments/{world.assignment_id}/submissions",
        json={"language": "JAVA", "source_code": ""},
        headers=headers,
    )
    by_instructor = _submit(api, login("prof01"), world.assignment_id)

    assert wrong_language.status_code == 400
    assert wrong_language.json()["error"]["code"] == "LANGUAGE_NOT_ALLOWED"
    assert empty.status_code == 422
    assert by_instructor.status_code == 403


# ───────── AI 피드백 표시 (FR-15~19): 학생에게는 공개 가능한 피드백만


def _grade_and_feedback(api: TestClient) -> None:
    container: Container = api.app.state.container  # type: ignore[attr-defined]
    graded = container.grading_service().grade_next()
    assert graded is not None
    feedback = container.feedback_service()
    feedback.request(graded)
    feedback.process_next()


def test_published_feedback_is_shown_to_student_without_internal_details(
    api: TestClient, world: World, login: Login
) -> None:
    submission_id = _submit(api, login("student01"), world.assignment_id, "class Main {").json()[
        "id"
    ]
    _grade_and_feedback(api)

    body = api.get(f"/api/submissions/{submission_id}", headers=login("student01")).json()

    feedback = body["feedback"]
    assert feedback["state"] == "published"
    assert feedback["source"] == "rule_based"
    assert feedback["content"]["error_type"] == "COMPILE_ERROR"
    assert len(feedback["content"]["hints"]) == 3
    assert "confidence" not in feedback["content"]
    assert "verification" not in feedback


def test_feedback_waiting_for_review_is_hidden_from_student_but_visible_to_instructor(
    api: TestClient, world: World, login: Login
) -> None:
    # 오답(규칙 기반 신뢰도 0.5) → 교수 검토 대기
    submission_id = _submit(api, login("student01"), world.assignment_id, "class Main {}").json()[
        "id"
    ]
    _grade_and_feedback(api)

    student = api.get(f"/api/submissions/{submission_id}", headers=login("student01")).json()
    instructor = api.get(f"/api/submissions/{submission_id}", headers=login("prof01")).json()

    assert student["feedback"] == {"state": "reviewing", "source": None, "content": None}
    assert instructor["feedback"]["status"] == "NEEDS_REVIEW"
    assert instructor["feedback"]["confidence"] == 0.5
    assert instructor["feedback"]["verification"]["passed"] is True
    assert instructor["feedback"]["content"]["error_type"] == "WRONG_ANSWER"


def test_full_score_submission_has_no_feedback(api: TestClient, world: World, login: Login) -> None:
    submission_id = _submit(api, login("student01"), world.assignment_id).json()["id"]
    _grade_and_feedback(api)

    body = api.get(f"/api/submissions/{submission_id}", headers=login("student01")).json()

    assert body["score"] == 100.0
    assert body["feedback"] is None
