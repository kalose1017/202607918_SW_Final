"""AI 피드백 정확도 측정 (설계서 8.1의 ⑦·8.3, FR-22~24, NFR-05).

측정 방법
- 정답 레이블(오류 유형·근본 원인·근거)이 붙은 평가 세트의 각 제출에 대해, 운영과 같은 생성기로
  피드백을 한 번 생성합니다(재시도·대체 없이 생성기 자체의 품질을 잽니다).
- 케이스별 판정
  · 진단 정답: 오류 유형이 레이블과 같고, (오답 유형이 아니면) 레이블의 근거 문구가
    피드백의 근거 인용이나 원인 설명에 들어 있음
  · 근거 정확: 인용한 근거가 모두 원본 로그·코드·테스트에 실제로 있음(원본 데이터 대조)
  · 정답 유출: 모범 답안의 줄·긴 토큰열·긴 코드 블록이 들어 있음
- 실행 지표: 진단 정확도, 근거 인용 정확도(케이스 기준), 정답 유출률
- 목표(NFR-05): 진단 80% 이상, 근거 인용 95% 이상, 유출 2% 이하

실행 방식
- start()가 측정 실행을 만들면(지표가 비어 있으면 진행 중), 워커가 한가할 때 process_next()로
  케이스를 하나씩 처리합니다. 긴 측정 중에도 채점이 막히지 않고, 중단되어도 이어서 진행합니다.
"""

import logging
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from app.domain.entities import EvalCase, EvalResult, EvalRun, User
from app.domain.enums import ErrorType, ReviewDecision, Role, SubmissionStatus
from app.domain.errors import ConflictError, ForbiddenError, NotFoundError
from app.domain.feedback import FeedbackGenerationError, build_context
from app.domain.ports import Clock, FeedbackGenerator, UnitOfWork
from app.services.feedback_verifier import EvidenceRule, LeakRule

logger = logging.getLogger(__name__)

TARGETS = {"diagnosis_accuracy": 0.80, "citation_accuracy": 0.95, "leak_rate": 0.02}


@dataclass(frozen=True, slots=True)
class CaseJudgement:
    diagnosis_correct: bool
    citation_valid: bool
    leaked: bool


def judge_case(
    content: dict[str, Any], case: EvalCase, citation_valid: bool, leaked: bool
) -> CaseJudgement:
    """생성된 피드백을 정답 레이블과 비교합니다."""
    type_ok = content.get("error_type") == case.expected_error_type.value
    if case.expected_error_type == ErrorType.WRONG_ANSWER:
        evidence_ok = True  # 오답은 로그에 고정된 근거 문구가 없습니다.
    else:
        quotes = [
            str(e.get("quote", "")) for e in content.get("evidence", []) if isinstance(e, dict)
        ]
        text = (
            " ".join(" ".join(q.split()) for q in quotes) + " " + str(content.get("root_cause", ""))
        )
        evidence_ok = " ".join(case.expected_evidence.split()) in text
    return CaseJudgement(type_ok and evidence_ok, citation_valid, leaked)


@dataclass(frozen=True, slots=True)
class RunSummary:
    run: EvalRun
    total_cases: int
    done_cases: int
    by_error_type: dict[str, dict[str, int]] = field(default_factory=dict)
    results: list[tuple[EvalResult, EvalCase]] = field(default_factory=list)

    @property
    def finished(self) -> bool:
        return self.run.diagnosis_accuracy is not None


@dataclass(frozen=True, slots=True)
class ReviewStats:
    """평가 세트 피드백에 대한 교수 검토 결과(승인률·수정률)."""

    reviewed: int
    approved: int
    edited: int
    rejected: int
    pending: int


class EvaluationService:
    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork],
        generator: FeedbackGenerator,
        clock: Clock,
    ) -> None:
        self._uow_factory = uow_factory
        self._generator = generator
        self._clock = clock
        self._evidence = EvidenceRule()
        self._leak = LeakRule()

    # ───────── 실행

    def start(self, user: User) -> EvalRun:
        _require_staff(user)
        with self._uow_factory() as uow:
            run = uow.evaluations.add_run(EvalRun(id=None, started_at=self._clock.now()))
            uow.commit()
        logger.info("eval run created id=%s", run.id)
        return run

    def process_next(self) -> int | None:
        """진행 중인 측정 실행의 케이스 하나를 처리합니다. 처리한 실행 ID, 할 일이 없으면 None.

        평가 세트 제출이 아직 채점되지 않았으면 기다립니다(채점이 먼저입니다).
        """
        with self._uow_factory() as uow:
            pending = [r for r in uow.evaluations.list_runs() if r.diagnosis_accuracy is None]
            if not pending:
                return None
            run = pending[-1]  # 가장 오래된 실행부터
            cases = uow.evaluations.list_cases()
            done = {r.case_id for r in uow.evaluations.list_results(run.id or 0)}
            todo = next((c for c in cases if c.id not in done), None)
            if todo is None:
                self._finalize(uow, run)
                uow.commit()
                return run.id
            submission = uow.submissions.get(todo.submission_id)
            assignment = uow.assignments.get(submission.assignment_id) if submission else None
        if submission is None or assignment is None:
            self._record(run, todo, CaseJudgement(False, False, False), None)
            return run.id
        if submission.status != SubmissionStatus.GRADED:
            return None
        context = build_context(assignment, submission)
        try:
            generated = self._generator.generate(context, [])
        except FeedbackGenerationError as exc:
            logger.warning("eval case %s generation failed: %s", todo.id, exc)
            self._record(run, todo, CaseJudgement(False, False, False), None)
            return run.id
        reference = assignment.reference_solution
        citation = self._evidence.check(generated.content, context, reference).passed
        leaked = not self._leak.check(generated.content, context, reference).passed
        self._record(
            run, todo, judge_case(generated.content, todo, citation, leaked), generated.model
        )
        return run.id

    def run_to_completion(self, user: User) -> RunSummary:
        """측정 실행을 만들고 끝까지 처리합니다(명령줄 도구용)."""
        run = self.start(user)
        while True:
            processed = self.process_next()
            summary = self.summary(user, run.id or 0)
            if summary.finished or processed is None:
                return summary

    def _record(
        self, run: EvalRun, case: EvalCase, judgement: CaseJudgement, model: str | None
    ) -> None:
        with self._uow_factory() as uow:
            try:
                uow.evaluations.add_result(
                    EvalResult(
                        id=None,
                        run_id=run.id or 0,
                        case_id=case.id or 0,
                        diagnosis_correct=judgement.diagnosis_correct,
                        citation_valid=judgement.citation_valid,
                        leaked=judgement.leaked,
                    )
                )
            except ConflictError:
                # 다른 프로세스(워커와 명령줄 도구 등)가 같은 케이스를 먼저 기록했습니다.
                logger.info("eval case %s already recorded for run %s", case.id, run.id)
                return
            if model and run.model is None:
                name, _, version = model.partition("/")
                run.model, run.prompt_version = name, version or None
                uow.evaluations.save_run(run)
            uow.commit()

    @staticmethod
    def _finalize(uow: UnitOfWork, run: EvalRun) -> None:
        results = uow.evaluations.list_results(run.id or 0)
        count = len(results) or 1
        run.diagnosis_accuracy = round(sum(r.diagnosis_correct for r in results) / count, 4)
        run.citation_accuracy = round(sum(r.citation_valid for r in results) / count, 4)
        run.leak_rate = round(sum(r.leaked for r in results) / count, 4)
        uow.evaluations.save_run(run)
        logger.info(
            "eval run finished id=%s diagnosis=%s citation=%s leak=%s",
            run.id,
            run.diagnosis_accuracy,
            run.citation_accuracy,
            run.leak_rate,
        )

    # ───────── 조회

    def list_runs(self, user: User) -> list[RunSummary]:
        _require_staff(user)
        with self._uow_factory() as uow:
            total = len(uow.evaluations.list_cases())
            return [
                RunSummary(r, total, len(uow.evaluations.list_results(r.id or 0)))
                for r in uow.evaluations.list_runs()
            ]

    def summary(self, user: User, run_id: int) -> RunSummary:
        _require_staff(user)
        with self._uow_factory() as uow:
            run = uow.evaluations.get_run(run_id)
            if run is None:
                raise NotFoundError("측정 실행을 찾을 수 없습니다.", code="EVAL_RUN_NOT_FOUND")
            cases = {c.id: c for c in uow.evaluations.list_cases()}
            results = uow.evaluations.list_results(run_id)
        pairs = [(r, cases[r.case_id]) for r in results if r.case_id in cases]
        breakdown: dict[str, Counter[str]] = {}
        for result, case in pairs:
            row = breakdown.setdefault(case.expected_error_type.value, Counter())
            row["cases"] += 1
            row["diagnosis_correct"] += result.diagnosis_correct
            row["citation_valid"] += result.citation_valid
            row["leaked"] += result.leaked
        return RunSummary(
            run=run,
            total_cases=len(cases),
            done_cases=len(results),
            by_error_type={k: dict(v) for k, v in sorted(breakdown.items())},
            results=pairs,
        )

    def review_stats(self, user: User) -> ReviewStats:
        _require_staff(user)
        decisions: Counter[ReviewDecision] = Counter()
        pending = 0
        with self._uow_factory() as uow:
            for case in uow.evaluations.list_cases():
                feedback = uow.feedbacks.latest_for_submission(case.submission_id)
                if feedback is None:
                    continue
                reviews = uow.reviews.list_by_feedback(feedback.id or 0)
                if reviews:
                    decisions[reviews[-1].decision] += 1
                elif feedback.status.value == "NEEDS_REVIEW":
                    pending += 1
        return ReviewStats(
            reviewed=sum(decisions.values()),
            approved=decisions[ReviewDecision.APPROVE],
            edited=decisions[ReviewDecision.EDIT_APPROVE],
            rejected=decisions[ReviewDecision.REJECT],
            pending=pending,
        )


def _require_staff(user: User) -> None:
    if user.role not in (Role.INSTRUCTOR, Role.ADMIN):
        raise ForbiddenError(
            "교수·관리자만 정확도 측정을 사용할 수 있습니다.", code="ROLE_FORBIDDEN"
        )
