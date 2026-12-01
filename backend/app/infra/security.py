"""비밀번호 해시(bcrypt)와 JWT 발급·검증.

평문 비밀번호는 어디에도 저장하지 않습니다. (코딩 규칙 5.5)
"""

from datetime import timedelta

import bcrypt
import jwt

from app.domain.enums import Role
from app.domain.errors import UnauthorizedError
from app.domain.ports import Clock, IssuedToken, TokenClaims

DEFAULT_ROUNDS = 12


def hash_password(plain: str, rounds: int = DEFAULT_ROUNDS) -> str:
    return bcrypt.hashpw(plain.encode("utf-8"), bcrypt.gensalt(rounds=rounds)).decode("ascii")


def verify_password(plain: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(plain.encode("utf-8"), hashed.encode("ascii"))
    except ValueError:
        return False


class BcryptPasswordHasher:
    """PasswordHasher 포트 구현."""

    def __init__(self, rounds: int = DEFAULT_ROUNDS) -> None:
        self._rounds = rounds

    def hash(self, plain: str) -> str:
        return hash_password(plain, self._rounds)

    def verify(self, plain: str, hashed: str) -> bool:
        return verify_password(plain, hashed)


class JwtTokenService:
    """TokenService 포트 구현. 토큰에는 사용자 ID와 역할만 담습니다."""

    def __init__(self, secret: str, algorithm: str, expire_minutes: int, clock: Clock) -> None:
        self._secret = secret
        self._algorithm = algorithm
        self._expire = timedelta(minutes=expire_minutes)
        self._clock = clock

    def issue(self, user_id: int, role: Role) -> IssuedToken:
        now = self._clock.now()
        payload = {
            "sub": str(user_id),
            "role": role.value,
            "iat": int(now.timestamp()),
            "exp": int((now + self._expire).timestamp()),
        }
        token = jwt.encode(payload, self._secret, algorithm=self._algorithm)
        return IssuedToken(access_token=token, expires_in=int(self._expire.total_seconds()))

    def decode(self, token: str) -> TokenClaims:
        try:
            payload = jwt.decode(
                token,
                self._secret,
                algorithms=[self._algorithm],
                options={"require": ["exp", "sub"], "verify_exp": False},
            )
            # 만료는 주입받은 시계로 확인합니다(테스트에서 시간을 고정할 수 있게).
            if int(payload["exp"]) <= int(self._clock.now().timestamp()):
                raise UnauthorizedError("로그인이 만료되었습니다.", code="TOKEN_EXPIRED")
            return TokenClaims(user_id=int(payload["sub"]), role=Role(payload["role"]))
        except UnauthorizedError:
            raise
        except (jwt.InvalidTokenError, KeyError, ValueError) as exc:
            raise UnauthorizedError("인증 정보가 올바르지 않습니다.", code="INVALID_TOKEN") from exc
