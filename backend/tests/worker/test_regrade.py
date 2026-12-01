"""재채점 명령."""

import pytest

from app.config import get_settings
from app.worker.regrade import main


def test_regrade_command_reports_count(
    database_url: str,
    engine: object,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv("DATABASE_URL", database_url)
    get_settings.cache_clear()

    assert main(["--all"]) == 0
    assert "0건" in capsys.readouterr().out
