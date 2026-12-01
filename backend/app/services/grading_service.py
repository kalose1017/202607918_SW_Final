"""채점 (FR-10~12의 결정론적 판정 부분). 워커가 큐에서 제출을 하나씩 꺼내 사용합니다.

점수는 테스트 판정만으로 정합니다. AI는 점수에 관여하지 않습니다. (설계 원칙 1)
"""

import logging
from collections.abc import Callable
from datetime import timedelta

from app.domain.entities import Assignment, Submission, TestResult
from app.domain.enums import SubmissionStatus, Verdict
from app.domain.ports import CaseOutcome, Clock, CodeRunner, RunResult, UnitOfWork

logger = logging.getLogger(__name__)

MAX_STORED_OUTPUT = 10_000  # 저장하는 출력·오류 문자열의 최대 길이


def _clip(text: str) -> str:
    return text if len(text) <= MAX_STORED_OUTPUT else text[:MAX_STORED_OUTPUT] + "\n…(생략)"


def judge(assignment: Assignment, run: RunResult) -> list[TestResult]:
    """실행 결과를 테스트별 판정으로 바꿉니다. 결과가 없는 테스트는 런타임 오류로 봅니다."""
    by_case: dict[int, CaseOutcome] = {o.test_case_id: o for o in run.outcomes}
    results: list[TestResult] = []
    for case in assignment.test_cases:
        case_id = case.id or 0
        if not run.compiled:
            verdict, stdout, stderr, time_ms = Verdict.CE, None, run.compile_output, None
        elif (outcome := by_case.get(case_id)) is None:
            verdict, stdout, stderr, time_ms = Verdict.RE, None, "실행 결과가 없습니다.", None
        else:
            verdict = outcome.failure or (
                Verdict.AC if case.matches(outcome.stdout) else Verdict.WA
            )
            stdout, stderr, time_ms = outcome.stdout, outcome.stderr, outcome.time_ms
        results.append(
            TestResult(
                id=None,
                submission_id=None,
                test_case_id=case_id,
                verdict=verdict,
                actual_output=_clip(stdout) if stdout is not None else None,
                stderr=_clip(stderr) if stderr else None,
                time_ms=time_ms,
                points=float(case.weight) if verdict == Verdict.AC else 0.0,
            )
        )
    return results


def compute_score(assignment: Assignment, results: list[TestResult]) -> float:
    """100점 만점으로 환산합니다. 배점 합이 0이면 0점입니다."""
    total = assignment.total_weight()
    if total == 0:
        return 0.0
    return round(sum(r.points for r in results) / total * 100, 2)


class GradingService:
    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork],
        runner: CodeRunner,
        clock: Clock,
        timeout_seconds: int = 300,
    ) -> None:
        self._uow_factory = uow_factory
        self._runner = runner
        self._clock = clock
        self._timeout = timedelta(seconds=timeout_seconds)

    def recover_stale(self) -> int:
        """채점 중(RUNNING)으로 너무 오래 남은 제출을 다시 대기열에 넣습니다. (NFR-11)"""
        with self._uow_factory() as uow:
            count = uow.submissions.requeue_stale(self._clock.now() - self._timeout)
            uow.commit()
        if count:
            logger.warning("requeued stale submissions count=%d", count)
        return count

    def requeue(self, include_graded: bool = False) -> int:
        """시스템 오류(ERROR) 제출을, include_graded면 채점 완료 제출까지 다시 대기열에 넣습니다.

        채점기를 바꾼 뒤(가짜 → Docker) 전체를 다시 채점할 때 사용합니다.
        """
        statuses = [SubmissionStatus.ERROR]
        if include_graded:
            statuses.append(SubmissionStatus.GRADED)
        with self._uow_factory() as uow:
            count = uow.submissions.requeue_by_status(statuses)
            uow.commit()
        logger.info("requeued submissions count=%d include_graded=%s", count, include_graded)
        return count

    def grade_next(self) -> int | None:
        """대기 중인 제출 하나를 채점하고 그 ID를 돌려줍니다. 대기 중인 제출이 없으면 None."""
        with self._uow_factory() as uow:
            claimed = uow.submissions.claim_next_queued(self._clock.now())
            uow.commit()
        if claimed is None or claimed.id is None:
            return None
        self._grade(claimed.id)
        return claimed.id

    def _grade(self, submission_id: int) -> None:
        with self._uow_factory() as uow:
            submission = uow.submissions.get(submission_id)
            assignment = uow.assignments.get(submission.assignment_id) if submission else None
        if submission is None or assignment is None:
            logger.error("grading target missing submission_id=%d", submission_id)
            return
        try:
            run = self._runner.run(assignment, submission.language, submission.source_code)
        except Exception:
            # 실행 환경 문제는 학생 코드의 잘못이 아니므로 ERROR로 남기고 재채점할 수 있게 합니다.
            logger.exception("runner failed submission_id=%d", submission_id)
            self._finish(submission, None, None)
            return
        results = judge(assignment, run)
        self._finish(submission, results, compute_score(assignment, results))

    def _finish(
        self, submission: Submission, results: list[TestResult] | None, score: float | None
    ) -> None:
        with self._uow_factory() as uow:
            if results is None or score is None:
                submission.mark_error()
            else:
                uow.submissions.replace_results(submission.id or 0, results)
                submission.mark_graded(score)
            uow.submissions.save(submission)
            uow.commit()
        logger.info(
            "graded submission_id=%s status=%s score=%s",
            submission.id,
            submission.status,
            submission.score,
        )
