import pytest
from pydantic import ValidationError

from app.config import Settings


def test_settings_requires_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("JWT_SECRET", raising=False)

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_rejects_short_jwt_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET", "too-short")

    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_settings_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET", "a-sufficiently-long-secret-value")
    for name in ("APP_ENV", "ANTHROPIC_API_KEY", "GEMINI_API_KEY", "FEEDBACK_GENERATOR", "GRADER"):
        monkeypatch.delenv(name, raising=False)

    settings = Settings(_env_file=None)

    assert settings.app_env == "dev"
    assert settings.feedback_generator == "auto"
    assert settings.grader == "fake"
    assert settings.gemini_api_key is None
    assert settings.database_url == "sqlite:///./data/app.db"
    assert settings.cors_origins == ["http://localhost:5173"]
    assert settings.anthropic_api_key is None


def test_settings_secret_is_masked_in_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("JWT_SECRET", "a-sufficiently-long-secret-value")

    settings = Settings(_env_file=None)

    assert "a-sufficiently-long-secret-value" not in repr(settings)
