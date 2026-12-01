"""Alembic 마이그레이션을 코드에서 실행합니다. (코딩 규칙 6.7)

실행: python -m app.infra.db.migrate
"""

import logging
from pathlib import Path

from alembic import command
from alembic.config import Config

from app.config import get_settings

logger = logging.getLogger(__name__)


def _find_backend_dir() -> Path:
    """alembic.ini가 있는 폴더. 소스 실행 시에는 backend/, 설치된 컨테이너에서는 작업 폴더입니다."""
    source_dir = Path(__file__).resolve().parents[3]
    return source_dir if (source_dir / "alembic.ini").exists() else Path.cwd()


BACKEND_DIR = _find_backend_dir()


def alembic_config(database_url: str) -> Config:
    config = Config(str(BACKEND_DIR / "alembic.ini"))
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    config.set_main_option("sqlalchemy.url", database_url)
    return config


def upgrade_to_head(database_url: str) -> None:
    """DB를 최신 스키마로 올립니다."""
    command.upgrade(alembic_config(database_url), "head")


def main() -> None:
    database_url = get_settings().database_url
    upgrade_to_head(database_url)
    logger.info("migrated database_url=%s", database_url)


if __name__ == "__main__":
    main()
