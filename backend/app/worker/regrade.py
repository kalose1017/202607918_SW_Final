"""재채점 명령. 제출을 다시 대기열에 넣으면 실행 중인 워커가 채점합니다.

사용법 (backend 폴더 또는 worker 컨테이너에서):
    python -m app.worker.regrade          # 시스템 오류(ERROR) 제출만
    python -m app.worker.regrade --all    # 채점 완료(GRADED) 제출까지 모두
"""

import argparse

from app.bootstrap import Container
from app.config import get_settings


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="제출을 다시 채점 대기열에 넣습니다.")
    parser.add_argument("--all", action="store_true", help="채점 완료된 제출도 다시 채점합니다.")
    args = parser.parse_args(argv)

    container = Container(get_settings())
    try:
        count = container.grading_service().requeue(include_graded=args.all)
    finally:
        container.close()
    print(f"다시 대기열에 넣은 제출: {count}건")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
