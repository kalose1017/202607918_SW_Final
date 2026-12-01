"""테스트 공통 설정.

환경 변수는 앱 모듈을 불러오기 전에 지정합니다. 값은 테스트 전용 더미입니다.
"""

import os
from collections.abc import Iterator

os.environ["APP_ENV"] = "test"
os.environ["JWT_SECRET"] = "test-secret-key-for-unit-tests-only-1234"  # noqa: S105

import pytest  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture(autouse=True)
def _reset_settings_cache() -> Iterator[None]:
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture
def app() -> FastAPI:
    return create_app()


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    # 처리되지 않은 예외도 500 응답으로 확인할 수 있도록 서버 예외를 다시 던지지 않습니다.
    return TestClient(app, raise_server_exceptions=False)
