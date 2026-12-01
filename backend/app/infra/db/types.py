"""SQLite용 컬럼 타입."""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import String
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator


class UtcDateTime(TypeDecorator[datetime]):
    """timezone이 있는 datetime을 UTC ISO 8601 문자열로 저장합니다. (코딩 규칙 4.7)

    모든 값을 같은 형식(UTC, 마이크로초)으로 저장하므로 문자열 정렬이 곧 시간 정렬입니다.
    """

    impl = String(32)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> str | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("timezone이 있는 datetime만 저장할 수 있습니다.")
        return value.astimezone(UTC).isoformat(timespec="microseconds")

    def process_result_value(self, value: Any, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        return datetime.fromisoformat(value)
