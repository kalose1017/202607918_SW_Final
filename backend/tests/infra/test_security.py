import jwt
import pytest

from app.domain.enums import Role
from app.domain.errors import UnauthorizedError
from app.infra.security import (
    BcryptPasswordHasher,
    JwtTokenService,
    hash_password,
    verify_password,
)
from tests.fakes import FixedClock

SECRET = "test-secret-key-for-unit-tests-only-1234"  # noqa: S105


def test_hash_and_verify_password() -> None:
    hashed = hash_password("sample-password", rounds=4)

    assert hashed != "sample-password"
    assert verify_password("sample-password", hashed)
    assert not verify_password("wrong-password", hashed)


def test_hash_is_salted() -> None:
    assert hash_password("same", rounds=4) != hash_password("same", rounds=4)


def test_verify_rejects_malformed_hash() -> None:
    assert not verify_password("anything", "not-a-bcrypt-hash")


def test_bcrypt_hasher_round_trip() -> None:
    hasher = BcryptPasswordHasher(rounds=4)

    assert hasher.verify("pw-1234567", hasher.hash("pw-1234567"))


# ───────── JWT


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock()


@pytest.fixture
def tokens(clock: FixedClock) -> JwtTokenService:
    return JwtTokenService(SECRET, "HS256", expire_minutes=30, clock=clock)


def test_issue_then_decode_returns_same_claims(tokens: JwtTokenService) -> None:
    issued = tokens.issue(7, Role.INSTRUCTOR)

    claims = tokens.decode(issued.access_token)

    assert (claims.user_id, claims.role) == (7, Role.INSTRUCTOR)
    assert issued.expires_in == 30 * 60


def test_decode_expired_token_raises(tokens: JwtTokenService, clock: FixedClock) -> None:
    token = tokens.issue(7, Role.STUDENT).access_token
    clock.advance(minutes=30)

    with pytest.raises(UnauthorizedError) as error:
        tokens.decode(token)

    assert error.value.code == "TOKEN_EXPIRED"


def test_decode_token_signed_with_other_secret_raises(
    tokens: JwtTokenService, clock: FixedClock
) -> None:
    other = JwtTokenService("another-secret-key-for-tests-0123456789", "HS256", 30, clock)

    with pytest.raises(UnauthorizedError) as error:
        tokens.decode(other.issue(7, Role.ADMIN).access_token)

    assert error.value.code == "INVALID_TOKEN"


def test_decode_token_without_sub_raises(tokens: JwtTokenService) -> None:
    token = jwt.encode({"exp": 9_999_999_999, "role": "ADMIN"}, SECRET, algorithm="HS256")

    with pytest.raises(UnauthorizedError):
        tokens.decode(token)


def test_decode_token_with_unknown_role_raises(tokens: JwtTokenService) -> None:
    token = jwt.encode({"exp": 9_999_999_999, "sub": "1", "role": "ROOT"}, SECRET, "HS256")

    with pytest.raises(UnauthorizedError):
        tokens.decode(token)


def test_decode_alg_none_token_raises(tokens: JwtTokenService) -> None:
    # 서명 없는(alg=none) 위조 토큰을 일부러 만듭니다.
    token = jwt.encode({"exp": 9_999_999_999, "sub": "1", "role": "ADMIN"}, None, "none")  # type: ignore[arg-type]

    with pytest.raises(UnauthorizedError):
        tokens.decode(token)
