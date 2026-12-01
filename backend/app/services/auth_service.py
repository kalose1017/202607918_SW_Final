"""로그인과 토큰 검증 (FR-01)."""

from collections.abc import Callable
from dataclasses import dataclass

from app.domain.entities import User
from app.domain.errors import UnauthorizedError
from app.domain.ports import IssuedToken, PasswordHasher, TokenService, UnitOfWork

LOGIN_FAILED_MESSAGE = "아이디 또는 비밀번호가 올바르지 않습니다."


@dataclass(frozen=True, slots=True)
class LoginResult:
    token: IssuedToken
    user: User


class AuthService:
    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork],
        hasher: PasswordHasher,
        tokens: TokenService,
    ) -> None:
        self._uow_factory = uow_factory
        self._hasher = hasher
        self._tokens = tokens
        self._dummy_hash: str | None = None

    def login(self, username: str, password: str) -> LoginResult:
        """성공하면 토큰을 발급합니다. 실패 문구는 아이디·비밀번호 구분 없이 같습니다."""
        with self._uow_factory() as uow:
            user = uow.users.get_by_username(username)
        if user is None or user.id is None:
            # 없는 아이디도 해시 비교를 한 번 수행해, 응답 시간으로 계정 존재를
            # 짐작할 수 없게 합니다.
            self._hasher.verify(password, self._get_dummy_hash())
            raise UnauthorizedError(LOGIN_FAILED_MESSAGE, code="LOGIN_FAILED")
        if not self._hasher.verify(password, user.password_hash):
            raise UnauthorizedError(LOGIN_FAILED_MESSAGE, code="LOGIN_FAILED")
        return LoginResult(token=self._tokens.issue(user.id, user.role), user=user)

    def _get_dummy_hash(self) -> str:
        if self._dummy_hash is None:
            self._dummy_hash = self._hasher.hash("dummy-password-for-timing")
        return self._dummy_hash

    def authenticate(self, token: str) -> User:
        """토큰을 검증하고 현재 사용자를 돌려줍니다. 역할이 바뀐 토큰은 거부합니다."""
        claims = self._tokens.decode(token)
        with self._uow_factory() as uow:
            user = uow.users.get(claims.user_id)
        if user is None or user.role != claims.role:
            raise UnauthorizedError("인증 정보가 올바르지 않습니다.", code="INVALID_TOKEN")
        return user
