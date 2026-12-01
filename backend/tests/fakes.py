"""테스트용 Fake 구현 (코딩 규칙 8.3)."""

from collections.abc import Callable
from datetime import datetime, timedelta

from app.domain.entities import Assignment
from app.domain.enums import Language
from app.domain.ports import RunResult
from tests.factories import NOW


class ScriptedRunner:
    """정해 둔 결과를 돌려주거나 예외를 던지는 CodeRunner. 호출 기록을 남깁니다."""

    def __init__(
        self,
        make_result: Callable[[Assignment], RunResult] | None = None,
        error: Exception | None = None,
    ) -> None:
        self._make_result = make_result
        self._error = error
        self.calls: list[tuple[int | None, Language, str]] = []

    def run(self, assignment: Assignment, language: Language, source_code: str) -> RunResult:
        self.calls.append((assignment.id, language, source_code))
        if self._error is not None:
            raise self._error
        assert self._make_result is not None
        return self._make_result(assignment)


class FixedClock:
    """항상 같은 시각을 돌려주는 시계. advance로 시간을 앞당길 수 있습니다."""

    def __init__(self, now: datetime = NOW) -> None:
        self.current = now

    def now(self) -> datetime:
        return self.current

    def advance(self, **kwargs: float) -> None:
        self.current += timedelta(**kwargs)


class FakeHasher:
    """bcrypt 대신 쓰는 빠른 해시. 테스트에서만 사용합니다."""

    def __init__(self) -> None:
        self.verify_calls = 0

    def hash(self, plain: str) -> str:
        return f"fake${plain}"

    def verify(self, plain: str, hashed: str) -> bool:
        self.verify_calls += 1
        return hashed == f"fake${plain}"
