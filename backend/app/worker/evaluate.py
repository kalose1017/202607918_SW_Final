"""정확도 측정 명령. 평가 세트 전체를 지금 측정하고 결과를 출력합니다.

사용법 (backend 폴더 또는 worker 컨테이너에서):
    python -m app.worker.evaluate
평가 세트 제출이 모두 채점된 뒤에 실행해야 합니다(워커가 먼저 채점합니다).
"""

import sys

from app.bootstrap import Container
from app.config import get_settings
from app.domain.enums import Role


def main() -> int:
    container = Container(get_settings())
    try:
        with container.uow() as uow:
            admins = uow.users.list_by_role(Role.ADMIN)
        if not admins:
            print("관리자 계정이 없습니다. 시드를 먼저 실행해 주세요.", file=sys.stderr)
            return 2
        service = container.evaluation_service()
        summary = service.run_to_completion(admins[0])
    finally:
        container.close()
    run = summary.run
    if not summary.finished:
        progress = f"{summary.done_cases}/{summary.total_cases}"
        print(f"측정을 끝내지 못했습니다({progress}). 채점이 끝났는지 확인해 주세요.")
        return 1
    print(f"측정 실행 #{run.id}  모델: {run.model}  프롬프트: {run.prompt_version}")
    print(f"  케이스            {summary.done_cases}건")
    print(f"  진단 정확도       {run.diagnosis_accuracy:.1%}  (목표 80% 이상)")
    print(f"  근거 인용 정확도  {run.citation_accuracy:.1%}  (목표 95% 이상)")
    print(f"  정답 유출률       {run.leak_rate:.1%}  (목표 2% 이하)")
    for error_type, row in summary.by_error_type.items():
        print(f"  - {error_type:<14} 진단 {row['diagnosis_correct']}/{row['cases']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
