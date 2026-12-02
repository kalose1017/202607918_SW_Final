"""테스트 공통 설정.

환경 변수는 앱 모듈을 불러오기 전에 지정합니다. 값은 테스트 전용 더미입니다.
"""

import os
from collections.abc import Callable, Iterator
from pathlib import Path

os.environ["APP_ENV"] = "test"
os.environ["JWT_SECRET"] = "test-secret-key-for-unit-tests-only-1234"  # noqa: S105
# 개발자의 backend/.env(실제 API 키, 채점기 설정)가 테스트에 섞이지 않도록 고정합니다.
# 환경 변수는 .env보다 우선합니다. 테스트는 외부 AI를 호출하지 않고 가짜 채점기를 씁니다.
os.environ["FEEDBACK_GENERATOR"] = "rule"
os.environ["ANTHROPIC_API_KEY"] = ""
os.environ["GEMINI_API_KEY"] = ""
os.environ["GRADER"] = "fake"

import pytest  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine  # noqa: E402
from sqlalchemy.orm import Session, sessionmaker  # noqa: E402

from app.bootstrap import Container  # noqa: E402
from app.config import Settings, get_settings  # noqa: E402
from app.domain.ports import UnitOfWork  # noqa: E402
from app.infra.db.engine import create_db_engine, create_session_factory  # noqa: E402
from app.infra.db.migrate import upgrade_to_head  # noqa: E402
from app.infra.db.uow import SqlAlchemyUnitOfWork  # noqa: E402
from app.main import create_app  # noqa: E402
from tests.fakes import FakeHasher, FixedClock  # noqa: E402
from tests.world import PASSWORD, World, build_world  # noqa: E402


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


# ───────── 서비스·API 테스트 공통: 고정 시계, 빠른 해시, 권한 테스트용 가상 데이터


@pytest.fixture
def clock() -> FixedClock:
    return FixedClock()


@pytest.fixture
def hasher() -> FakeHasher:
    return FakeHasher()


@pytest.fixture
def uow_factory(session_factory: sessionmaker[Session]) -> Callable[[], UnitOfWork]:
    return lambda: SqlAlchemyUnitOfWork(session_factory)


@pytest.fixture
def world(session_factory: sessionmaker[Session], hasher: FakeHasher) -> World:
    return build_world(session_factory, hasher)


@pytest.fixture
def api(
    database_url: str, engine: Engine, clock: FixedClock, hasher: FakeHasher
) -> Iterator[TestClient]:
    """임시 DB를 쓰는 앱. engine fixture가 마이그레이션을 먼저 적용합니다."""
    settings = Settings(database_url=database_url)
    container = Container(settings, clock=clock, hasher=hasher)
    with TestClient(create_app(settings, container), raise_server_exceptions=False) as test_client:
        yield test_client


@pytest.fixture
def login(api: TestClient) -> Callable[[str], dict[str, str]]:
    """사용자 이름으로 로그인하고 Authorization 헤더를 돌려줍니다."""

    def _login(username: str) -> dict[str, str]:
        response = api.post("/api/auth/login", json={"username": username, "password": PASSWORD})
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _login
