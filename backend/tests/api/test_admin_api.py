"""관리자 API (FR-03): 관리자만 사용할 수 있습니다."""

from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from tests.world import World

Login = Callable[[str], dict[str, str]]


@pytest.mark.parametrize("username", ["student01", "prof01"])
def test_non_admin_gets_403(api: TestClient, world: World, login: Login, username: str) -> None:
    response = api.get("/api/admin/users", headers=login(username))

    assert response.status_code == 403


def test_admin_lists_users_by_role(api: TestClient, world: World, login: Login) -> None:
    response = api.get("/api/admin/users?role=STUDENT", headers=login("admin01"))

    body = response.json()
    assert response.status_code == 200
    assert [u["username"] for u in body["items"]] == ["student01", "student02"]
    assert "password_hash" not in response.text


def test_admin_creates_user_who_can_log_in(api: TestClient, world: World, login: Login) -> None:
    body = {
        "username": "student03",
        "name": "가상 학생 03",
        "role": "STUDENT",
        "password": "pw-1234567",
    }

    created = api.post("/api/admin/users", json=body, headers=login("admin01"))
    logged_in = api.post(
        "/api/auth/login", json={"username": "student03", "password": "pw-1234567"}
    )

    assert created.status_code == 201
    assert logged_in.status_code == 200


def test_admin_create_duplicated_user_returns_409(
    api: TestClient, world: World, login: Login
) -> None:
    body = {"username": "student01", "name": "중복", "role": "STUDENT", "password": "pw-1234567"}

    response = api.post("/api/admin/users", json=body, headers=login("admin01"))

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "USERNAME_TAKEN"


def test_admin_create_user_short_password_returns_422(
    api: TestClient, world: World, login: Login
) -> None:
    body = {"username": "student09", "name": "가상", "role": "STUDENT", "password": "short"}

    assert api.post("/api/admin/users", json=body, headers=login("admin01")).status_code == 422


def test_admin_enrolls_student_and_student_sees_course(
    api: TestClient, world: World, login: Login
) -> None:
    admin = login("admin01")
    url = f"/api/admin/courses/{world.course2_id}/enrollments"

    enrolled = api.post(url, json={"user_id": world.student2.id}, headers=admin)
    listed = api.get(url, headers=admin)
    duplicated = api.post(url, json={"user_id": world.student2.id}, headers=admin)
    courses = api.get("/api/courses", headers=login("student02"))

    assert enrolled.status_code == 204
    assert listed.json()["student_ids"] == [world.student2.id]
    assert duplicated.status_code == 409
    assert [c["code"] for c in courses.json()] == ["CS102"]


def test_admin_enroll_unknown_course_returns_404(
    api: TestClient, world: World, login: Login
) -> None:
    response = api.post(
        "/api/admin/courses/9999/enrollments",
        json={"user_id": world.student2.id},
        headers=login("admin01"),
    )

    assert response.status_code == 404
