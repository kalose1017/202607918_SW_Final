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


class Page[T](BaseModel):
    """목록 응답. total은 limit·offset 적용 전 전체 건수입니다. (코딩 규칙 5.6)"""

    items: list[T]
    total: int
    limit: int
    offset: int


def paginate[T](items: list[T], limit: int, offset: int) -> Page[T]:
    return Page[T](
        items=items[offset : offset + limit], total=len(items), limit=limit, offset=offset
    )


# 인증이 필요한 엔드포인트가 OpenAPI 문서에 공통으로 표시할 오류 응답
AUTH_ERRORS: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorResponse, "description": "로그인이 필요하거나 토큰이 만료됨"},
    403: {"model": ErrorResponse, "description": "권한 없음"},
}
