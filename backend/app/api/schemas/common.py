"""공통 응답 스키마."""

from typing import Any

from pydantic import BaseModel


class ErrorBody(BaseModel):
    """오류 응답의 내용. (코딩 규칙 5.4)"""

    code: str
    message: str
    detail: Any | None = None


class ErrorResponse(BaseModel):
    """모든 오류 응답이 따르는 공통 형식."""

    error: ErrorBody
