"""SQLite 엔진과 세션 설정. 연결마다 PRAGMA를 적용합니다. (코딩 규칙 6.1)"""

from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker


def create_db_engine(database_url: str) -> Engine:
    """SQLite 엔진을 만듭니다. 파일 DB는 상위 폴더가 없으면 만듭니다."""
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite":
        raise ValueError("SQLite만 지원합니다.")
    if url.database and url.database != ":memory:":
        Path(url.database).parent.mkdir(parents=True, exist_ok=True)

    # 요청마다 다른 스레드(FastAPI 스레드 풀)에서 연결을 쓸 수 있도록 허용합니다.
    engine = create_engine(url, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _set_pragmas(dbapi_connection: Any, _connection_record: Any) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys = ON")
        cursor.execute("PRAGMA journal_mode = WAL")
        cursor.execute("PRAGMA busy_timeout = 5000")
        cursor.execute("PRAGMA synchronous = NORMAL")
        cursor.close()

    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)
