"""환경 변수 기반 설정. 값은 환경 변수(또는 .env)에서만 읽습니다. (코딩 규칙 4.7)"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """애플리케이션 설정. 비밀 값(jwt_secret 등)은 기본값을 두지 않습니다."""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_env: Literal["dev", "test", "prod"] = "dev"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    database_url: str = "sqlite:///./data/app.db"
    cors_origins: list[str] = ["http://localhost:5173"]

    jwt_secret: SecretStr
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = Field(default=60, ge=1)

    # 채점 워커. fake는 실제로 실행하지 않는 가짜 채점기(M3), docker는 샌드박스 채점(M4)입니다.
    grader: Literal["fake", "docker"] = "fake"
    sandbox_image: str = "sw-final-sandbox:latest"
    sandbox_cpus: float = Field(default=1.0, gt=0, le=4)
    worker_poll_seconds: float = Field(default=1.0, gt=0, le=60)
    grading_timeout_seconds: int = Field(default=300, ge=10)

    # M5에서 사용합니다. 키가 없으면 규칙 기반 피드백으로 동작합니다.
    anthropic_api_key: SecretStr | None = None

    @field_validator("jwt_secret")
    @classmethod
    def _check_jwt_secret_length(cls, value: SecretStr) -> SecretStr:
        if len(value.get_secret_value()) < 32:
            raise ValueError("jwt_secret은 32자 이상이어야 합니다(HS256 권장 키 길이).")
        return value


@lru_cache
def get_settings() -> Settings:
    """설정 객체를 한 번만 만들어 재사용합니다."""
    return Settings()
