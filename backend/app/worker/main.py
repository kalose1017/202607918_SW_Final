"""워커 진입점.

실행: python -m app.worker.main
"""

import logging
import time

from app.config import get_settings
from app.logging_config import setup_logging

logger = logging.getLogger(__name__)

IDLE_SLEEP_SECONDS = 60


def main() -> None:
    """워커를 시작합니다. 현재는 컨테이너 구성을 확인하기 위한 뼈대입니다."""
    settings = get_settings()
    setup_logging(settings.log_level)
    logger.info("worker started env=%s", settings.app_env)
    # TODO(M3): 제출 큐를 폴링하고 GradingWorker로 채점을 진행합니다.
    try:
        while True:
            time.sleep(IDLE_SLEEP_SECONDS)
    except KeyboardInterrupt:
        logger.info("worker stopped")


if __name__ == "__main__":
    main()
