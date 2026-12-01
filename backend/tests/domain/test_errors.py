import pytest

from app.domain.errors import (
    AppError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
    ValidationError,
)


@pytest.mark.parametrize(
    ("error_type", "code"),
    [
        (AppError, "INTERNAL_ERROR"),
        (ValidationError, "VALIDATION_ERROR"),
        (UnauthorizedError, "UNAUTHORIZED"),
        (ForbiddenError, "FORBIDDEN"),
        (NotFoundError, "NOT_FOUND"),
        (ConflictError, "CONFLICT"),
    ],
)
def test_default_code_matches_error_type(error_type: type[AppError], code: str) -> None:
    error = error_type("메시지")

    assert error.code == code
    assert error.message == "메시지"
    assert error.detail is None


def test_custom_code_and_detail_override_defaults() -> None:
    error = NotFoundError("없음", code="SUBMISSION_NOT_FOUND", detail={"id": 1})

    assert error.code == "SUBMISSION_NOT_FOUND"
    assert error.detail == {"id": 1}


def test_all_domain_errors_are_app_errors() -> None:
    for error_type in (
        ValidationError,
        UnauthorizedError,
        ForbiddenError,
        NotFoundError,
        ConflictError,
    ):
        assert issubclass(error_type, AppError)
