"""정확도 측정 (FR-22~24, NFR-05): 케이스 판정, 단계별 처리, 지표 계산, 검토 통계."""

from collections.abc import Callable
from typing import Any

import pytest

from app.domain.entities import EvalCase
from app.domain.enums import ErrorType, ReviewDecision, SubmissionStatus, Verdict
from app.domain.errors import ForbiddenError, NotFoundError
from app.domain.feedback import FeedbackContext, FeedbackGenerationError, GeneratedFeedback
from app.domain.ports import UnitOfWork
from app.infra.ai.rule_based import RuleBasedFeedbackGenerator
from app.services.evaluation_service import EvaluationService, judge_case
from app.services.feedback_service import FeedbackService
from app.services.feedback_verifier import FeedbackVerifier
from app.services.review_service import ReviewService
from tests.factories import make_submission
from tests.fakes import FixedClock
from tests.feedback_fixtures import result
from tests.world import World

COMPILE_LOG = "Main.java:3: error: ';' expected"


def _case(error: ErrorType, evidence: str = "") -> EvalCase:
    return EvalCase(None, 1, error, "레이블 원인", evidence)


# ───────── 케이스 판정 (순수 함수)


def test_judge_case_requires_type_and_expected_evidence() -> None:
    content: dict[str, Any] = {
        "error_type": "COMPILE_ERROR",
        "root_cause": "세미콜론이 없습니다.",
        "evidence": [{"type": "log", "quote": COMPILE_LOG, "ref": "x"}],
    }

    assert judge_case(
        content, _case(ErrorType.COMPILE_ERROR, "';' expected"), True, False
    ).diagnosis_correct
    assert not judge_case(
        content, _case(ErrorType.COMPILE_ERROR, "undeclared"), True, False
    ).diagnosis_correct
    assert not judge_case(
        content, _case(ErrorType.RUNTIME_ERROR, "';' expected"), True, False
    ).diagnosis_correct


def test_judge_case_wrong_answer_needs_type_only() -> None:
    content = {"error_type": "WRONG_ANSWER", "root_cause": "x", "evidence": []}

    assert judge_case(content, _case(ErrorType.WRONG_ANSWER, "anything"), False, True) == (
        judge_case(content, _case(ErrorType.WRONG_ANSWER, "anything"), False, True)
    )
    judgement = judge_case(content, _case(ErrorType.WRONG_ANSWER, "anything"), False, True)
    assert judgement.diagnosis_correct and not judgement.citation_valid and judgement.leaked


# ───────── 측정 실행 (임시 DB)


def _eval_submission(
    uow_factory: Callable[[], UnitOfWork],
    world: World,
    attempt: int,
    verdict: Verdict,
    stderr: str | None,
    label: EvalCase,
    graded: bool = True,
) -> int:
    with uow_factory() as uow:
        submission = make_submission(
            world.assignment_id, world.student1.id or 0, attempt_no=attempt
        )
        if graded:
            submission.status = SubmissionStatus.GRADED
            submission.score = 0.0
        uow.submissions.add(submission)
        uow.submissions.save(submission)
        if graded:
            uow.submissions.replace_results(
                submission.id or 0,
                [
                    result(world.public_case_id, verdict, "", stderr),
                    result(world.hidden_case_id, verdict, "", stderr),
                ],
            )
        label.submission_id = submission.id or 0
        uow.evaluations.add_case(label)
        uow.commit()
        return submission.id or 0


@pytest.fixture
def eval_set(world: World, uow_factory: Callable[[], UnitOfWork]) -> None:
    """컴파일 오류 1건, 오답 1건짜리 평가 세트."""
    _eval_submission(
        uow_factory,
        world,
        1,
        Verdict.CE,
        COMPILE_LOG,
        _case(ErrorType.COMPILE_ERROR, "';' expected"),
    )
    _eval_submission(uow_factory, world, 2, Verdict.WA, None, _case(ErrorType.WRONG_ANSWER, "-"))


def _service(
    uow_factory: Callable[[], UnitOfWork], clock: FixedClock, generator: object | None = None
) -> EvaluationService:
    return EvaluationService(uow_factory, generator or RuleBasedFeedbackGenerator(), clock)  # type: ignore[arg-type]


def test_run_processes_one_case_per_step_then_finalizes(
    eval_set: None, world: World, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    service = _service(uow_factory, clock)
    run = service.start(world.prof1)

    assert service.summary(world.prof1, run.id or 0).done_cases == 0
    assert service.process_next() == run.id
    assert service.summary(world.prof1, run.id or 0).done_cases == 1
    assert service.process_next() == run.id
    assert not service.summary(world.prof1, run.id or 0).finished
    assert service.process_next() == run.id  # 마지막 단계: 지표 계산
    assert service.process_next() is None

    summary = service.summary(world.prof1, run.id or 0)
    assert summary.finished
    assert summary.run.model == "rule-based"
    assert summary.run.prompt_version == "v1"
    assert summary.run.diagnosis_accuracy == 1.0
    assert summary.run.citation_accuracy == 1.0
    assert summary.run.leak_rate == 0.0
    assert summary.by_error_type == {
        "COMPILE_ERROR": {"cases": 1, "diagnosis_correct": 1, "citation_valid": 1, "leaked": 0},
        "WRONG_ANSWER": {"cases": 1, "diagnosis_correct": 1, "citation_valid": 1, "leaked": 0},
    }


class _Fabricating:
    """근거를 지어내고 정답을 흘리는 생성기(측정이 잡아내는지 확인용)."""

    def generate(self, context: FeedbackContext, retry_notes: list[str]) -> GeneratedFeedback:
        return GeneratedFeedback(
            content={
                "error_type": "RUNTIME_ERROR",
                "root_cause": "x",
                "evidence": [{"type": "log", "quote": "NullPointerException", "ref": "x"}],
                "hints": ["a", "b", "```\nline1\nline2\nline3\n```"],
                "concepts": [],
                "confidence": 0.9,
            },
            model="fake-model/p2",
        )


def test_run_measures_wrong_diagnosis_hallucination_and_leaks(
    eval_set: None, world: World, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    service = _service(uow_factory, clock, _Fabricating())

    summary = service.run_to_completion(world.admin)

    assert summary.finished
    assert (summary.run.model, summary.run.prompt_version) == ("fake-model", "p2")
    assert summary.run.diagnosis_accuracy == 0.0
    assert summary.run.citation_accuracy == 0.0
    assert summary.run.leak_rate == 1.0


def test_generation_failure_counts_as_wrong(
    eval_set: None, world: World, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    class Failing:
        def generate(self, context: FeedbackContext, retry_notes: list[str]) -> GeneratedFeedback:
            raise FeedbackGenerationError("API down")

    summary = _service(uow_factory, clock, Failing()).run_to_completion(world.prof1)

    assert summary.run.diagnosis_accuracy == 0.0
    assert summary.run.leak_rate == 0.0


def test_run_waits_until_eval_submissions_are_graded(
    world: World, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    _eval_submission(
        uow_factory, world, 1, Verdict.CE, COMPILE_LOG, _case(ErrorType.COMPILE_ERROR), graded=False
    )
    service = _service(uow_factory, clock)
    run = service.start(world.prof1)

    assert service.process_next() is None
    assert service.summary(world.prof1, run.id or 0).done_cases == 0


def test_runs_are_listed_newest_first_and_restricted_to_staff(
    eval_set: None, world: World, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    service = _service(uow_factory, clock)
    first = service.start(world.prof1)
    second = service.start(world.prof1)

    assert [s.run.id for s in service.list_runs(world.admin)] == [second.id, first.id]
    assert service.process_next() == first.id  # 오래된 실행부터 처리
    with pytest.raises(ForbiddenError):
        service.start(world.student1)
    with pytest.raises(NotFoundError):
        service.summary(world.prof1, 9999)


def test_review_stats_count_professor_decisions_on_eval_feedback(
    eval_set: None, world: World, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    feedback = FeedbackService(uow_factory, RuleBasedFeedbackGenerator(), FeedbackVerifier(), clock)
    with uow_factory() as uow:
        submission_ids = [c.submission_id for c in uow.evaluations.list_cases()]
    for submission_id in submission_ids:
        feedback.request(submission_id)
        feedback.process_next()
    reviews = ReviewService(uow_factory, clock)
    queue = reviews.queue(world.prof1)  # 오답(신뢰도 0.5)만 검토 대기
    assert len(queue) == 1

    before = _service(uow_factory, clock).review_stats(world.prof1)
    reviews.review(world.prof1, queue[0].feedback.id or 0, ReviewDecision.APPROVE)
    after = _service(uow_factory, clock).review_stats(world.prof1)

    assert (before.reviewed, before.pending) == (0, 1)
    assert (after.reviewed, after.approved, after.pending) == (1, 1, 0)


def test_case_recorded_by_another_process_is_skipped(
    eval_set: None, world: World, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    """워커와 명령줄 도구가 같은 실행을 동시에 처리해도 중복 기록으로 멈추지 않습니다."""
    first = _service(uow_factory, clock)
    second = _service(uow_factory, clock)
    run = first.start(world.prof1)
    with uow_factory() as uow:
        case = uow.evaluations.list_cases()[0]
    judgement = judge_case({"error_type": "COMPILE_ERROR"}, case, True, False)

    first._record(run, case, judgement, "rule-based/v1")
    second._record(run, case, judgement, "rule-based/v1")  # 예외 없이 건너뜀

    summary = second.run_to_completion(world.prof1)
    assert first.summary(world.prof1, run.id or 0).done_cases == 2
    assert summary.finished
