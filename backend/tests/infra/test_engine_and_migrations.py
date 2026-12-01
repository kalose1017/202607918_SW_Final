"""엔진 설정과 마이그레이션이 모델 정의와 일치하는지 검증합니다."""

from datetime import UTC, datetime

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import Engine, inspect, text

from app.infra.db.engine import create_db_engine
from app.infra.db.migrate import alembic_config
from app.infra.db.models import Base
from app.infra.db.types import UtcDateTime

EXPECTED_TABLES = {
    "users",
    "courses",
    "enrollments",
    "assignments",
    "test_cases",
    "submissions",
    "test_results",
    "feedbacks",
    "reviews",
    "eval_cases",
    "eval_runs",
    "eval_results",
}


def test_engine_applies_required_pragmas(engine: Engine) -> None:
    with engine.connect() as connection:
        assert connection.execute(text("PRAGMA foreign_keys")).scalar() == 1
        assert connection.execute(text("PRAGMA journal_mode")).scalar() == "wal"
        assert connection.execute(text("PRAGMA busy_timeout")).scalar() == 5000


def test_engine_rejects_non_sqlite_url() -> None:
    with pytest.raises(ValueError):
        create_db_engine("postgresql://user:pw@localhost/db")


def test_migration_creates_all_tables(engine: Engine) -> None:
    tables = set(inspect(engine).get_table_names()) - {"alembic_version"}

    assert tables == EXPECTED_TABLES


def test_migration_matches_models(engine: Engine) -> None:
    """모델을 고치고 마이그레이션을 추가하지 않으면 이 테스트가 실패합니다."""
    with engine.connect() as connection:
        context = MigrationContext.configure(connection, opts={"compare_type": True})
        differences = compare_metadata(context, Base.metadata)

    assert differences == []


def test_migration_downgrade_removes_all_tables(database_url: str, engine: Engine) -> None:
    command.downgrade(alembic_config(database_url), "base")

    tables = set(inspect(engine).get_table_names()) - {"alembic_version"}
    assert tables == set()


def test_check_constraint_blocks_invalid_enum_value(engine: Engine) -> None:
    from sqlalchemy.exc import IntegrityError

    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO users (username, password_hash, name, role, created_at) "
                "VALUES ('x', 'h', 'n', 'SUPERUSER', '2026-12-01T00:00:00.000000+00:00')"
            )
        )


def test_foreign_key_blocks_unknown_reference(engine: Engine) -> None:
    from sqlalchemy.exc import IntegrityError

    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            text("INSERT INTO courses (code, title, instructor_id) VALUES ('C', 'T', 9999)")
        )


def test_utc_datetime_roundtrip_and_naive_rejection() -> None:
    column_type = UtcDateTime()
    value = datetime(2026, 12, 1, 9, 30, tzinfo=UTC)

    stored = column_type.process_bind_param(value, None)  # type: ignore[arg-type]
    assert stored == "2026-12-01T09:30:00.000000+00:00"
    assert column_type.process_result_value(stored, None) == value  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        column_type.process_bind_param(datetime(2026, 12, 1), None)  # type: ignore[arg-type]
