"""테스트 공통 설정.

환경 변수는 앱 모듈을 불러오기 전에 지정합니다. 값은 테스트 전용 더미입니다.
"""

import os
from collections.abc import Iterator
from pathlib import Path

os.environ["APP_ENV"] = "test"
os.environ["JWT_SECRET"] = "test-secret-key-for-unit-tests-only-1234"  # noqa: S105

import pytest  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.infra.db.engine import create_db_engine, create_session_factory  # noqa: E402
from app.infra.db.migrate import upgrade_to_head  # noqa: E402
from app.infra.db.uow import SqlAlchemyUnitOfWork  # noqa: E402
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


# ───────── DB fixture: 테스트마다 새 SQLite 파일을 만들고 마이그레이션을 적용합니다 (코딩 규칙 8.4)


@pytest.fixture
def database_url(tmp_path: Path) -> str:
    return f"sqlite:///{(tmp_path / 'test.db').as_posix()}"


@pytest.fixture
def engine(database_url: str) -> Iterator[Engine]:
    upgrade_to_head(database_url)
    db_engine = create_db_engine(database_url)
    yield db_engine
    db_engine.dispose()


@pytest.fixture
def session_factory(engine: Engine) -> sessionmaker[Session]:
    return create_session_factory(engine)


@pytest.fixture
def uow(session_factory: sessionmaker[Session]) -> Iterator[SqlAlchemyUnitOfWork]:
    with SqlAlchemyUnitOfWork(session_factory) as unit_of_work:
        yield unit_of_work
