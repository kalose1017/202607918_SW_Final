"""Alembic 실행 환경. 대상 메타데이터는 app.infra.db.models.Base 입니다."""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import Engine, engine_from_config, pool

from app.infra.db.engine import create_db_engine
from app.infra.db.models import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name, disable_existing_loggers=False)

target_metadata = Base.metadata


def _database_url() -> str:
    url = config.get_main_option("sqlalchemy.url")
    if url:
        return url
    from app.config import get_settings

    return get_settings().database_url


def run_migrations_offline() -> None:
    context.configure(
        url=_database_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        render_as_batch=True,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    # 앱과 같은 연결 설정(PRAGMA 포함)을 사용합니다.
    connectable = create_db_engine(_database_url())
    try:
        _run_with_connection(connectable)
    finally:
        connectable.dispose()


def _run_with_connection(connectable: Engine) -> None:
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()


# engine_from_config와 pool은 사용하지 않지만, 필요 시 설정 기반 엔진으로 바꿀 수 있도록 남깁니다.
_ = (engine_from_config, pool)
