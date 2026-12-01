"""로그인과 토큰 검증 (FR-01)."""

from collections.abc import Callable

import pytest

from app.domain.enums import Role
from app.domain.errors import UnauthorizedError
from app.domain.ports import UnitOfWork
from app.infra.security import JwtTokenService
from app.services.auth_service import LOGIN_FAILED_MESSAGE, AuthService
from tests.fakes import FakeHasher, FixedClock
from tests.world import PASSWORD, World

SECRET = "test-secret-key-for-unit-tests-only-1234"  # noqa: S105


@pytest.fixture
def tokens(clock: FixedClock) -> JwtTokenService:
    return JwtTokenService(SECRET, "HS256", expire_minutes=60, clock=clock)


@pytest.fixture
def service(
    uow_factory: Callable[[], UnitOfWork], hasher: FakeHasher, tokens: JwtTokenService
) -> AuthService:
    return AuthService(uow_factory, hasher, tokens)


def test_login_correct_password_issues_token_for_user(service: AuthService, world: World) -> None:
    result = service.login("student01", PASSWORD)

    assert result.user.id == world.student1.id
    assert result.token.expires_in == 3600
    assert service.authenticate(result.token.access_token).username == "student01"


def test_login_wrong_password_and_unknown_user_give_same_message(
    service: AuthService, world: World, hasher: FakeHasher
) -> None:
    with pytest.raises(UnauthorizedError) as wrong_password:
        service.login("student01", "wrong-password")
    with pytest.raises(UnauthorizedError) as unknown_user:
        service.login("nobody", PASSWORD)

    assert wrong_password.value.message == unknown_user.value.message == LOGIN_FAILED_MESSAGE
    assert wrong_password.value.code == unknown_user.value.code == "LOGIN_FAILED"
    # 없는 아이디도 해시 비교를 수행해 응답 시간 차이를 줄입니다.
    assert hasher.verify_calls == 2


def test_authenticate_expired_token_raises(
    service: AuthService, world: World, clock: FixedClock
) -> None:
    token = service.login("prof01", PASSWORD).token.access_token
    clock.advance(minutes=61)

    with pytest.raises(UnauthorizedError) as error:
        service.authenticate(token)

    assert error.value.code == "TOKEN_EXPIRED"


def test_authenticate_token_with_changed_role_is_rejected(
    service: AuthService, world: World, tokens: JwtTokenService
) -> None:
    forged = tokens.issue(world.student1.id or 0, Role.ADMIN).access_token

    with pytest.raises(UnauthorizedError):
        service.authenticate(forged)


def test_authenticate_token_of_deleted_user_is_rejected(
    service: AuthService, world: World, tokens: JwtTokenService
) -> None:
    token = tokens.issue(9999, Role.STUDENT).access_token

    with pytest.raises(UnauthorizedError):
        service.authenticate(token)
