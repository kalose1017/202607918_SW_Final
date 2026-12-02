"""검토·통계 API: 권한, 처리 흐름, 학생 화면 반영."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from app.bootstrap import Container
from tests.world import World

Login = Callable[[str], dict[str, str]]


@pytest.fixture
def feedback_id(api: TestClient, world: World, login: Login) -> int:
    """오답 제출을 채점하고 규칙 기반 피드백(검토 대기)을 만듭니다."""
    response = api.post(
        f"/api/assignments/{world.assignment_id}/submissions",
        json={"language": "JAVA", "source_code": "class Main {}"},
        headers=login("student01"),
    )
    container: Container = api.app.state.container  # type: ignore[attr-defined]
    container.grading_service().grade_next()
    feedback = container.feedback_service()
    created = feedback.request(response.json()["id"])
    feedback.process_next()
    assert created is not None
    return created


def test_queue_and_detail_for_instructor(
    api: TestClient, world: World, login: Login, feedback_id: int
) -> None:
    headers = login("prof01")

    queue = api.get("/api/reviews/queue", headers=headers).json()
    detail = api.get(f"/api/feedbacks/{feedback_id}", headers=headers).json()

    assert queue["total"] == 1
    item = queue["items"][0]
    assert item["feedback_id"] == feedback_id
    assert item["student_username"] == "student01"
    assert item["error_type"] == "WRONG_ANSWER"
    assert "신뢰도" in item["route"]
    assert detail["feedback"]["status"] == "NEEDS_REVIEW"
    assert detail["submission"]["source_code"] == "class Main {}"
    assert detail["reviews"] == []


@pytest.mark.parametrize("username", ["student01"])
def test_students_cannot_use_review_api(
    api: TestClient, world: World, login: Login, feedback_id: int, username: str
) -> None:
    headers = login(username)

    assert api.get("/api/reviews/queue", headers=headers).status_code == 403
    assert api.get(f"/api/feedbacks/{feedback_id}", headers=headers).status_code == 403
    assert (
        api.post(
            f"/api/feedbacks/{feedback_id}/review", json={"decision": "APPROVE"}, headers=headers
        ).status_code
        == 403
    )


def test_other_instructor_gets_404(
    api: TestClient, world: World, login: Login, feedback_id: int
) -> None:
    assert api.get(f"/api/feedbacks/{feedback_id}", headers=login("prof02")).status_code == 404


def test_edit_approve_then_student_sees_reviewed_feedback(
    api: TestClient, world: World, login: Login, feedback_id: int
) -> None:
    hints = [
        "출력 형식을 확인하세요.",
        "main 메서드에서 출력하는지 보세요.",
        "결과를 한 줄로 출력해 보세요.",
    ]

    reviewed = api.post(
        f"/api/feedbacks/{feedback_id}/review",
        json={"decision": "EDIT_APPROVE", "edited": {"hints": hints}, "comment": "힌트 보완"},
        headers=login("prof01"),
    )
    again = api.post(
        f"/api/feedbacks/{feedback_id}/review",
        json={"decision": "REJECT"},
        headers=login("prof01"),
    )
    submission_id = reviewed.json()["submission"]["id"]
    student = api.get(f"/api/submissions/{submission_id}", headers=login("student01")).json()

    assert reviewed.status_code == 200
    assert reviewed.json()["feedback"]["status"] == "APPROVED"
    assert reviewed.json()["reviews"][0]["comment"] == "힌트 보완"
    assert again.status_code == 409
    assert student["feedback"]["state"] == "published"
    assert student["feedback"]["source"] == "rule_reviewed"  # 규칙 기반 + 교수 확인
    assert student["feedback"]["content"]["hints"] == hints


def test_edit_with_wrong_hint_count_is_422(
    api: TestClient, world: World, login: Login, feedback_id: int
) -> None:
    response = api.post(
        f"/api/feedbacks/{feedback_id}/review",
        json={"decision": "EDIT_APPROVE", "edited": {"hints": ["하나"]}},
        headers=login("prof01"),
    )

    assert response.status_code == 422


def test_reject_shows_unavailable_to_student(
    api: TestClient, world: World, login: Login, feedback_id: int
) -> None:
    reviewed = api.post(
        f"/api/feedbacks/{feedback_id}/review",
        json={"decision": "REJECT", "comment": "원인 설명 부정확"},
        headers=login("prof01"),
    ).json()

    student = api.get(
        f"/api/submissions/{reviewed['submission']['id']}", headers=login("student01")
    ).json()

    assert student["feedback"] == {"state": "unavailable", "source": None, "content": None}


def test_stats_and_csv(api: TestClient, world: World, login: Login, feedback_id: int) -> None:
    headers = login("prof01")

    stats = api.get(f"/api/stats/assignments/{world.assignment_id}", headers=headers).json()
    csv = api.get(f"/api/stats/assignments/{world.assignment_id}/grades.csv", headers=headers)

    assert stats["submission_count"] == 1
    assert stats["review_pending"] == 1
    assert stats["score_policy"] == "best"
    assert csv.status_code == 200
    assert csv.headers["content-type"].startswith("text/csv")
    assert "attachment" in csv.headers["content-disposition"]
    assert csv.content.startswith("﻿".encode())
    assert "student01" in csv.text
    assert (
        api.get(
            f"/api/stats/assignments/{world.assignment_id}", headers=login("student01")
        ).status_code
        == 403
    )
