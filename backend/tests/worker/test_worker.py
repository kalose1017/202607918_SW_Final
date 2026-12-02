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


class _Feedback:
    def __init__(self, pending: list[int]) -> None:
        self.requested: list[int] = []
        self._pending = pending

    def request(self, submission_id: int) -> int:
        self.requested.append(submission_id)
        return submission_id

    def process_next(self) -> int | None:
        return self._pending.pop(0) if self._pending else None


def test_grading_comes_first_and_feedback_runs_when_idle() -> None:
    feedback = _Feedback(pending=[11])
    worker = GradingWorker(_Grading([5, None, None]), poll_seconds=0.01, feedback=feedback)  # type: ignore[arg-type]

    assert worker.run_once() is True  # 채점 5번 → 피드백 요청
    assert feedback.requested == [5]
    assert worker.run_once() is True  # 채점할 것이 없으니 피드백 11번 처리
    assert worker.run_once() is False  # 둘 다 없음


def test_feedback_errors_do_not_stop_the_worker() -> None:
    class Broken(_Feedback):
        def process_next(self) -> int | None:
            raise RuntimeError("AI down")

    worker = GradingWorker(_Grading([None]), poll_seconds=0.01, feedback=Broken([]))  # type: ignore[arg-type]

    assert worker.run_once() is False


def test_evaluation_runs_only_when_grading_and_feedback_are_idle() -> None:
    feedback = _Feedback(pending=[11])
    evaluation = _Feedback(pending=[21])  # process_next만 쓰므로 같은 대역을 씁니다.
    worker = GradingWorker(
        _Grading([None, None, None]),  # type: ignore[arg-type]
        poll_seconds=0.01,
        feedback=feedback,  # type: ignore[arg-type]
        evaluation=evaluation,  # type: ignore[arg-type]
    )

    assert worker.run_once() is True  # 피드백 11
    assert evaluation._pending == [21]
    assert worker.run_once() is True  # 측정 21
    assert worker.run_once() is False
