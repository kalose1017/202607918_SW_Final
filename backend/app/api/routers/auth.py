"""인증 라우터 (FR-01). 로그아웃은 클라이언트가 토큰을 버리는 방식입니다."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import CurrentUser, get_auth_service
from app.api.schemas.common import ErrorResponse
from app.api.schemas.users import LoginRequest, TokenRead, UserRead
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/login",
    summary="로그인하고 JWT 발급",
    response_model=TokenRead,
    status_code=200,
    responses={401: {"model": ErrorResponse, "description": "아이디 또는 비밀번호 불일치"}},
)
def login(body: LoginRequest, auth: Annotated[AuthService, Depends(get_auth_service)]) -> TokenRead:
    result = auth.login(body.username, body.password)
    return TokenRead(
        access_token=result.token.access_token,
        expires_in=result.token.expires_in,
        user=UserRead.from_entity(result.user),
    )


@router.get(
    "/me",
    summary="현재 로그인한 사용자",
    response_model=UserRead,
    responses={401: {"model": ErrorResponse, "description": "로그인 필요"}},
)
def read_me(user: CurrentUser) -> UserRead:
    return UserRead.from_entity(user)
