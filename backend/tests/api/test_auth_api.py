"""인증 API (FR-01, FR-02)."""

from collections.abc import Callable

from fastapi.testclient import TestClient

from tests.fakes import FixedClock
from tests.world import PASSWORD, World


def test_login_returns_token_and_user_without_password_hash(api: TestClient, world: World) -> None:
    response = api.post("/api/auth/login", json={"username": "prof01", "password": PASSWORD})

    body = response.json()
    assert response.status_code == 200
    assert body["token_type"] == "bearer"
    assert body["user"] == {
        "id": world.prof1.id,
        "username": "prof01",
        "name": "가상 prof01",
        "role": "INSTRUCTOR",
    }
    assert "password" not in response.text


def test_login_failure_returns_401_with_common_error_format(api: TestClient, world: World) -> None:
    response = api.post("/api/auth/login", json={"username": "prof01", "password": "nope"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "LOGIN_FAILED"
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_login_empty_fields_returns_422(api: TestClient) -> None:
    response = api.post("/api/auth/login", json={"username": "", "password": ""})

    assert response.status_code == 422


def test_me_returns_current_user(
    api: TestClient, world: World, login: Callable[[str], dict[str, str]]
) -> None:
    response = api.get("/api/auth/me", headers=login("student01"))

    assert response.status_code == 200
    assert response.json()["role"] == "STUDENT"


def test_me_without_token_returns_401(api: TestClient) -> None:
    response = api.get("/api/auth/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "NOT_AUTHENTICATED"


def test_me_with_garbage_token_returns_401(api: TestClient) -> None:
    response = api.get("/api/auth/me", headers={"Authorization": "Bearer not-a-jwt"})

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "INVALID_TOKEN"


def test_me_with_expired_token_returns_401(
    api: TestClient, world: World, login: Callable[[str], dict[str, str]], clock: FixedClock
) -> None:
    headers = login("student01")
    clock.advance(hours=2)

    response = api.get("/api/auth/me", headers=headers)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "TOKEN_EXPIRED"


def test_courses_listed_for_current_user(
    api: TestClient, world: World, login: Callable[[str], dict[str, str]]
) -> None:
    response = api.get("/api/courses", headers=login("student01"))

    assert response.status_code == 200
    assert [c["code"] for c in response.json()] == ["CS101"]
