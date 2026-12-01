"""공통 오류 응답 형식(코딩 규칙 5.4)을 검증합니다."""

from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.domain.errors import (
    AppError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    ValidationError,
)


def _add_raising_route(app: FastAPI, path: str, exc: Exception) -> None:
    def handler() -> None:
        raise exc

    app.add_api_route(path, handler)


@pytest.mark.parametrize(
    ("exc", "status", "code"),
    [
        (ValidationError("잘못된 값입니다."), 400, "VALIDATION_ERROR"),
        (UnauthorizedError("로그인이 필요합니다."), 401, "UNAUTHORIZED"),
        (ForbiddenError("권한이 없습니다."), 403, "FORBIDDEN"),
        (
            NotFoundError("과제를 찾을 수 없습니다.", code="ASSIGNMENT_NOT_FOUND"),
            404,
            "ASSIGNMENT_NOT_FOUND",
        ),
        (ConflictError("이미 처리되었습니다."), 409, "CONFLICT"),
        (AppError("처리할 수 없습니다."), 500, "INTERNAL_ERROR"),
    ],
)
def test_domain_error_is_converted_to_common_response(
    app: FastAPI, client: TestClient, exc: AppError, status: int, code: str
) -> None:
    _add_raising_route(app, "/__test__/raise", exc)

    response = client.get("/__test__/raise")

    assert response.status_code == status
    assert response.json() == {"error": {"code": code, "message": exc.message, "detail": None}}


def test_unauthorized_response_has_bearer_challenge_header(
    app: FastAPI, client: TestClient
) -> None:
    _add_raising_route(app, "/__test__/raise", UnauthorizedError("로그인이 필요합니다."))

    response = client.get("/__test__/raise")

    assert response.headers["www-authenticate"] == "Bearer"


def test_domain_error_detail_is_included(app: FastAPI, client: TestClient) -> None:
    detail: dict[str, Any] = {"field": "due_at"}
    _add_raising_route(app, "/__test__/raise", ValidationError("마감일 오류", detail=detail))

    response = client.get("/__test__/raise")

    assert response.json()["error"]["detail"] == detail


def test_unexpected_error_hides_internal_message(app: FastAPI, client: TestClient) -> None:
    _add_raising_route(app, "/__test__/raise", RuntimeError("내부 비밀 정보"))

    response = client.get("/__test__/raise")

    assert response.status_code == 500
    body = response.json()
    assert body["error"]["code"] == "INTERNAL_ERROR"
    assert "내부 비밀 정보" not in response.text


def test_request_validation_error_uses_common_format(app: FastAPI, client: TestClient) -> None:
    def handler(number: int) -> dict[str, int]:
        return {"number": number}

    app.add_api_route("/__test__/number", handler)

    response = client.get("/__test__/number", params={"number": "abc"})

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "REQUEST_VALIDATION_ERROR"
    assert isinstance(body["error"]["detail"], list)


def test_unknown_path_returns_common_not_found(client: TestClient) -> None:
    response = client.get("/api/does-not-exist")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"
