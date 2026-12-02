"""정확도 측정 API (FR-23, FR-24)."""

from collections.abc import Callable

from fastapi.testclient import TestClient

from app.bootstrap import Container
from app.domain.entities import EvalCase
from app.domain.enums import ErrorType
from tests.world import World

Login = Callable[[str], dict[str, str]]


def _add_eval_case(api: TestClient, world: World, login: Login) -> None:
    """컴파일 오류가 나는 제출 1건을 채점하고 평가 세트로 등록합니다."""
    response = api.post(
        f"/api/assignments/{world.assignment_id}/submissions",
        json={"language": "JAVA", "source_code": "class Main {"},
        headers=login("student01"),
    )
    container: Container = api.app.state.container  # type: ignore[attr-defined]
    container.grading_service().grade_next()
    with container.uow() as uow:
        uow.evaluations.add_case(
            # 테스트는 가짜 채점기를 쓰므로 컴파일 로그의 첫 줄이 "[가짜 채점기] ..." 입니다.
            EvalCase(None, response.json()["id"], ErrorType.COMPILE_ERROR, "괄호 짝", "가짜 채점기")
        )
        uow.commit()


def test_start_run_then_worker_finishes_and_report_shows_metrics(
    api: TestClient, world: World, login: Login
) -> None:
    _add_eval_case(api, world, login)
    headers = login("prof01")

    started = api.post("/api/eval/runs", headers=headers)
    container: Container = api.app.state.container  # type: ignore[attr-defined]
    evaluation = container.evaluation_service()
    while evaluation.process_next() is not None:
        pass
    overview = api.get("/api/eval/runs", headers=headers).json()
    detail = api.get(f"/api/eval/runs/{started.json()['id']}", headers=headers).json()

    assert started.status_code == 202
    assert started.json()["status"] == "running"
    assert started.json()["total_cases"] == 1
    assert overview["targets"] == {
        "diagnosis_accuracy": 0.8,
        "citation_accuracy": 0.95,
        "leak_rate": 0.02,
    }
    run = overview["runs"][0]
    assert run["status"] == "finished"
    assert run["model"] == "rule-based"
    assert run["diagnosis_accuracy"] == 1.0
    assert run["meets_targets"] is True
    assert detail["results"][0]["expected_error_type"] == "COMPILE_ERROR"
    assert detail["by_error_type"]["COMPILE_ERROR"]["cases"] == 1
    assert overview["review"]["approval_rate"] is None


def test_students_cannot_use_evaluation_api(api: TestClient, world: World, login: Login) -> None:
    headers = login("student01")

    assert api.get("/api/eval/runs", headers=headers).status_code == 403
    assert api.post("/api/eval/runs", headers=headers).status_code == 403


def test_unknown_run_is_404(api: TestClient, world: World, login: Login) -> None:
    assert api.get("/api/eval/runs/999", headers=login("admin01")).status_code == 404
