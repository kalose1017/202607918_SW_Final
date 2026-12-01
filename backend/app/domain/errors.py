"""도메인 예외 계층.

HTTP 상태 코드와의 대응은 API 계층(app/api/errors.py)에서만 다룹니다. (코딩 규칙 4.5)
"""

from typing import Any


class AppError(Exception):
    """모든 도메인 예외의 부모."""

    default_code = "INTERNAL_ERROR"

    def __init__(self, message: str, *, code: str | None = None, detail: Any = None) -> None:
        super().__init__(message)
        self.message = message
        self.code = code or self.default_code
        self.detail = detail


class ValidationError(AppError):
    """입력이나 업무 규칙 위반."""

    default_code = "VALIDATION_ERROR"


class UnauthorizedError(AppError):
    """인증 실패."""

    default_code = "UNAUTHORIZED"


class ForbiddenError(AppError):
    """권한 없음."""

    default_code = "FORBIDDEN"


class NotFoundError(AppError):
    """대상 없음."""

    default_code = "NOT_FOUND"


class ConflictError(AppError):
    """상태 충돌(중복 처리 등)."""

    default_code = "CONFLICT"
