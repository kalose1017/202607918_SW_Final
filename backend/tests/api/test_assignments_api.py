"""과제 API: 역할별 허용·거부와 학생 응답의 정보 노출 범위 (FR-02, FR-04~06)."""

from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from tests.world import HIDDEN_INPUT, REFERENCE, World

Login = Callable[[str], dict[str, str]]

NEW_ASSIGNMENT: dict[str, Any] = {
    "title": "문자열 뒤집기",
    "description": "입력 문자열을 거꾸로 출력하세요.",
    "languages": ["C", "CPP"],
    "time_limit_ms": 1000,
    "memory_limit_mb": 128,
    "max_attempts": 5,
    "due_at": "2027-01-31T14:59:59Z",
    "review_mode": "AUTO",
    "reference_solution": "int main(void) { return 0; }",
}
NEW_CASE = {"name": "공개 A", "input_data": "abc\n", "expected_output": "cba\n", "weight": 100}


def _create(api: TestClient, headers: dict[str, str], course_id: int) -> Any:
    body = {**NEW_ASSIGNMENT, "course_id": course_id, "test_cases": [NEW_CASE]}
    return api.post("/api/assignments", json=body, headers=headers)


# ───────── 학생 조회와 노출 범위


def test_student_list_shows_enrolled_assignments_with_paging(
    api: TestClient, world: World, login: Login
) -> None:
    response = api.get("/api/assignments", headers=login("student01"))

    body = response.json()
    assert response.status_code == 200
    assert body["total"] == 1
    assert body["limit"] == 20
    assert body["items"][0]["course_code"] == "CS101"
    assert body["items"][0]["attempts_used"] == 0


def test_student_detail_hides_hidden_cases_and_reference_solution(
    api: TestClient, world: World, login: Login
) -> None:
    response = api.get(f"/api/assignments/{world.assignment_id}", headers=login("student01"))

    body = response.json()
    assert response.status_code == 200
    assert body["view"] == "student"
    assert [c["name"] for c in body["public_test_cases"]] == ["공개 1"]
    assert body["hidden_test_case_count"] == 1
    assert body["total_weight"] == 100
    assert "reference_solution" not in body
    assert "test_cases" not in body
    # 응답 어디에도 히든 입력값과 모범 답안이 나오지 않아야 합니다.
    assert HIDDEN_INPUT.strip() not in response.text
    assert "모범 답안" not in response.text


def test_instructor_detail_includes_everything(api: TestClient, world: World, login: Login) -> None:
    response = api.get(f"/api/assignments/{world.assignment_id}", headers=login("prof01"))

    body = response.json()
    assert body["view"] == "instructor"
    assert body["reference_solution"] == REFERENCE
    assert [c["is_hidden"] for c in body["test_cases"]] == [False, True]


@pytest.mark.parametrize("username", ["student02", "prof02"])
def test_detail_not_visible_returns_404(
    api: TestClient, world: World, login: Login, username: str
) -> None:
    response = api.get(f"/api/assignments/{world.assignment_id}", headers=login(username))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "ASSIGNMENT_NOT_FOUND"


def test_list_requires_login(api: TestClient, world: World) -> None:
    assert api.get("/api/assignments").status_code == 401


def test_list_invalid_limit_returns_422(api: TestClient, world: World, login: Login) -> None:
    response = api.get("/api/assignments?limit=1000", headers=login("prof01"))

    assert response.status_code == 422


# ───────── 과제 관리 권한


def test_instructor_creates_updates_and_deletes_assignment(
    api: TestClient, world: World, login: Login
) -> None:
    headers = login("prof01")

    created = _create(api, headers, world.course1_id)
    assert created.status_code == 201
    assignment_id = created.json()["id"]
    assert created.json()["test_cases"][0]["name"] == "공개 A"

    updated = api.put(
        f"/api/assignments/{assignment_id}",
        json={**NEW_ASSIGNMENT, "title": "문자열 뒤집기(수정)"},
        headers=headers,
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "문자열 뒤집기(수정)"

    deleted = api.delete(f"/api/assignments/{assignment_id}", headers=headers)
    assert deleted.status_code == 204
    assert api.get(f"/api/assignments/{assignment_id}", headers=headers).status_code == 404


def test_student_cannot_create_assignment(api: TestClient, world: World, login: Login) -> None:
    response = _create(api, login("student01"), world.course1_id)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ROLE_FORBIDDEN"


def test_instructor_cannot_create_in_other_course(
    api: TestClient, world: World, login: Login
) -> None:
    response = _create(api, login("prof02"), world.course1_id)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "COURSE_FORBIDDEN"


def test_admin_can_create_in_any_course(api: TestClient, world: World, login: Login) -> None:
    assert _create(api, login("admin01"), world.course2_id).status_code == 201


def test_create_with_naive_due_date_returns_422(
    api: TestClient, world: World, login: Login
) -> None:
    body = {**NEW_ASSIGNMENT, "course_id": world.course1_id, "due_at": "2027-01-31T14:59:59"}

    response = api.post("/api/assignments", json=body, headers=login("prof01"))

    assert response.status_code == 422


def test_create_with_unknown_language_returns_422(
    api: TestClient, world: World, login: Login
) -> None:
    body = {**NEW_ASSIGNMENT, "course_id": world.course1_id, "languages": ["PYTHON"]}

    response = api.post("/api/assignments", json=body, headers=login("prof01"))

    assert response.status_code == 422


def test_create_with_duplicated_language_returns_400(
    api: TestClient, world: World, login: Login
) -> None:
    body = {**NEW_ASSIGNMENT, "course_id": world.course1_id, "languages": ["C", "C"]}

    response = api.post("/api/assignments", json=body, headers=login("prof01"))

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "LANGUAGES_DUPLICATED"


# ───────── 테스트케이스 관리


def test_instructor_manages_test_cases(api: TestClient, world: World, login: Login) -> None:
    headers = login("prof01")
    base = f"/api/assignments/{world.assignment_id}/testcases"

    created = api.post(base, json=NEW_CASE, headers=headers)
    assert created.status_code == 201
    case_id = created.json()["id"]

    updated = api.put(
        f"{base}/{case_id}", json={**NEW_CASE, "is_hidden": True, "weight": 5}, headers=headers
    )
    assert updated.status_code == 200
    assert updated.json()["is_hidden"] is True

    assert api.delete(f"{base}/{case_id}", headers=headers).status_code == 204
    assert api.delete(f"{base}/{case_id}", headers=headers).status_code == 404


def test_student_cannot_add_test_case(api: TestClient, world: World, login: Login) -> None:
    response = api.post(
        f"/api/assignments/{world.assignment_id}/testcases",
        json=NEW_CASE,
        headers=login("student01"),
    )

    assert response.status_code == 403


def test_test_case_weight_must_be_positive(api: TestClient, world: World, login: Login) -> None:
    response = api.post(
        f"/api/assignments/{world.assignment_id}/testcases",
        json={**NEW_CASE, "weight": 0},
        headers=login("prof01"),
    )

    assert response.status_code == 422
