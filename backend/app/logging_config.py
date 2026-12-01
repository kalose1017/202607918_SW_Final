"""로깅 설정. 시간은 UTC로 기록합니다. (코딩 규칙 4.6, 4.7)"""

import logging
import time


def setup_logging(level: str = "INFO") -> None:
    """루트 로거를 표준 출력 핸들러 하나로 설정합니다."""
    formatter = logging.Formatter(
        "%(asctime)s %(levelname)s %(name)s %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%SZ",
    )
    formatter.converter = time.gmtime

    handler = logging.StreamHandler()
    handler.setFormatter(formatter)

    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level)
