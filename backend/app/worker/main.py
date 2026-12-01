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
from app.services.grading_service import GradingService

logger = logging.getLogger(__name__)

RECOVER_EVERY_SECONDS = 60.0  # 멈춘 채점을 복구하는 주기


class GradingWorker:
    """대기 중인 제출이 있으면 쉬지 않고 채점하고, 없으면 poll_seconds만큼 기다립니다."""

    def __init__(self, grading: GradingService, poll_seconds: float) -> None:
        self._grading = grading
        self._poll_seconds = poll_seconds
        self._stop = threading.Event()

    def stop(self) -> None:
        self._stop.set()

    def run_once(self) -> bool:
        """제출 하나를 처리했으면 True. 오류가 나도 워커는 멈추지 않습니다."""
        try:
            return self._grading.grade_next() is not None
        except Exception:
            logger.exception("grading loop error")
            return False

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
    worker = GradingWorker(container.grading_service(), settings.worker_poll_seconds)

    def _handle_stop(signum: int, _frame: FrameType | None) -> None:
        logger.info("worker stopping signal=%d", signum)
        worker.stop()

    signal.signal(signal.SIGTERM, _handle_stop)
    signal.signal(signal.SIGINT, _handle_stop)
    logger.info("worker started env=%s grader=%s", settings.app_env, settings.grader)
    try:
        worker.run_forever()
    finally:
        container.close()
        logger.info("worker stopped")


if __name__ == "__main__":
    main()
