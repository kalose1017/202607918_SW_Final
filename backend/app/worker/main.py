"""채점 워커 진입점. 제출 큐(submissions 테이블)를 폴링해 하나씩 채점합니다.

실행: python -m app.worker.main
"""

import logging
import signal
import threading
import time
from types import FrameType

from app.bootstrap import Container
from app.config import get_settings
from app.logging_config import setup_logging
from app.services.evaluation_service import EvaluationService
from app.services.feedback_service import FeedbackService
from app.services.grading_service import GradingService

logger = logging.getLogger(__name__)

RECOVER_EVERY_SECONDS = 60.0  # 멈춘 채점을 복구하는 주기


class GradingWorker:
    """채점을 먼저 처리하고, 채점할 제출이 없을 때 AI 피드백과 정확도 측정을 하나씩 처리합니다.

    둘 다 없으면 poll_seconds만큼 기다립니다. 피드백 생성이 느리거나 실패해도
    채점(점수)에는 영향을 주지 않습니다.
    """

    def __init__(
        self,
        grading: GradingService,
        poll_seconds: float,
        feedback: FeedbackService | None = None,
        evaluation: EvaluationService | None = None,
    ) -> None:
        self._grading = grading
        self._feedback = feedback
        self._evaluation = evaluation
        self._poll_seconds = poll_seconds
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()

    def run_once(self) -> bool:
        """제출 하나를 처리했으면 True. 오류가 나도 워커는 멈추지 않습니다."""
        try:
            graded = self._grading.grade_next()
        except Exception:
            logger.exception("grading loop error")
            return False
        if graded is not None:
            self._request_feedback(graded)
            return True
        # 우선순위: 채점 → 피드백 → 정확도 측정
        for name, step in (("feedback", self._feedback), ("evaluation", self._evaluation)):
            if step is None:
                continue
            try:
                if step.process_next() is not None:
                    return True
            except Exception:
                logger.exception("%s loop error", name)
        return False

    def _request_feedback(self, submission_id: int) -> None:
        if self._feedback is None:
            return
        try:
            self._feedback.request(submission_id)
        except Exception:
            logger.exception("feedback request error submission_id=%d", submission_id)

    def run_forever(self) -> None:
        last_recover = float("-inf")  # 시작하자마자 한 번 복구합니다.
        while not self._stop.is_set():
            if time.monotonic() - last_recover >= RECOVER_EVERY_SECONDS:
                try:
                    self._grading.recover_stale()
                except Exception:
                    logger.exception("recover stale error")
                last_recover = time.monotonic()
            if not self.run_once():
                self._stop.wait(self._poll_seconds)


def main() -> None:
    settings = get_settings()
    setup_logging(settings.log_level)
    container = Container(settings)
    worker = GradingWorker(
        container.grading_service(),
        settings.worker_poll_seconds,
        feedback=container.feedback_service(),
        evaluation=container.evaluation_service(),
    )

    def _handle_stop(signum: int, _frame: FrameType | None) -> None:
        logger.info("worker stopping signal=%d", signum)
        worker.stop()

    signal.signal(signal.SIGTERM, _handle_stop)
    signal.signal(signal.SIGINT, _handle_stop)
    logger.info(
        "worker started env=%s grader=%s feedback=%s",
        settings.app_env,
        settings.grader,
        type(container.feedback_generators()[0]).__name__,
    )
    try:
        worker.run_forever()
    finally:
        container.close()
        logger.info("worker stopped")


if __name__ == "__main__":
    main()
