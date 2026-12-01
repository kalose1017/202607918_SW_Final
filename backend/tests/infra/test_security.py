from app.infra.security import hash_password, verify_password


def test_hash_and_verify_password() -> None:
    hashed = hash_password("sample-password", rounds=4)

    assert hashed != "sample-password"
    assert verify_password("sample-password", hashed)
    assert not verify_password("wrong-password", hashed)


def test_hash_is_salted() -> None:
    assert hash_password("same", rounds=4) != hash_password("same", rounds=4)


def test_verify_rejects_malformed_hash() -> None:
    assert not verify_password("anything", "not-a-bcrypt-hash")
