"""워커 루프: 예외가 나도 멈추지 않고, stop으로 끝납니다."""

import threading

from app.worker.main import GradingWorker


class _Grading:
    def __init__(self, results: list[object]) -> None:
        self._results = results
        self.recovered = 0

    def grade_next(self) -> int | None:
        value = self._results.pop(0) if self._results else None
        if isinstance(value, Exception):
            raise value
        return value  # type: ignore[return-value]

    def recover_stale(self) -> int:
        self.recovered += 1
        return 0


def test_run_once_reports_whether_work_was_done() -> None:
    worker = GradingWorker(_Grading([7, None]), poll_seconds=0.01)  # type: ignore[arg-type]

    assert worker.run_once() is True
    assert worker.run_once() is False


def test_run_once_swallows_errors_so_loop_continues() -> None:
    worker = GradingWorker(_Grading([RuntimeError("boom"), 3]), poll_seconds=0.01)  # type: ignore[arg-type]

    assert worker.run_once() is False
    assert worker.run_once() is True


def test_run_forever_recovers_first_and_stops_on_request() -> None:
    grading = _Grading([1, 2])
    worker = GradingWorker(grading, poll_seconds=0.01)  # type: ignore[arg-type]
    thread = threading.Thread(target=worker.run_forever)

    thread.start()
    worker.stop()
    thread.join(timeout=2)

    assert not thread.is_alive()
    assert grading.recovered >= 1
