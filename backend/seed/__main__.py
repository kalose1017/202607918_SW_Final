"""가상 데이터 시드 실행.

사용법 (backend 폴더에서):
    python -m seed                 # 마이그레이션 후 가상 데이터 추가(이미 있으면 건너뜀)
    python -m seed --reset         # DB를 비우고 처음부터 다시 만듦
"""

import argparse
import sys

from alembic import command

from app.config import get_settings
from app.infra.db.engine import create_db_engine, create_session_factory
from app.infra.db.migrate import alembic_config, upgrade_to_head
from seed.catalog import SAMPLE_PASSWORD
from seed.runner import seed_database


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="가상 샘플 데이터를 만듭니다.")
    parser.add_argument("--reset", action="store_true", help="모든 테이블을 지우고 다시 만듭니다.")
    parser.add_argument("--database-url", help="기본값은 DATABASE_URL 설정입니다.")
    parser.add_argument("--hash-rounds", type=int, default=12, help="bcrypt 비용(기본 12).")
    parser.add_argument("--force", action="store_true", help="APP_ENV=prod에서도 실행합니다.")
    args = parser.parse_args(argv)

    settings = get_settings()
    if settings.app_env == "prod" and not args.force:
        print(
            "APP_ENV=prod에서는 가상 데이터를 만들 수 없습니다. (--force로 무시 가능)",
            file=sys.stderr,
        )
        return 2

    database_url = args.database_url or settings.database_url
    if args.reset:
        upgrade_to_head(database_url)
        command.downgrade(alembic_config(database_url), "base")
        print("기존 데이터를 모두 지웠습니다.")
    upgrade_to_head(database_url)

    engine = create_db_engine(database_url)
    try:
        report = seed_database(create_session_factory(engine), hash_rounds=args.hash_rounds)
    finally:
        engine.dispose()

    print(f"가상 데이터 준비 완료 ({database_url})")
    for kind in sorted(set(report.created) | set(report.existing)):
        print(
            f"  {kind:<18} 새로 만듦 {report.created[kind]:>4}  / 이미 있음 {report.existing[kind]:>4}"
        )
    print(f"모든 가상 계정의 비밀번호: {SAMPLE_PASSWORD} (개발용 샘플)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
