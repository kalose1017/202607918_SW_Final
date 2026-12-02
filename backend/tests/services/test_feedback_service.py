"""피드백 생성·검증·라우팅 흐름 (FR-15~19): 재시도, 대체, 공개 판단."""

from collections.abc import Callable
from typing import Any

import pytest

from app.domain.entities import Feedback
from app.domain.enums import FeedbackStatus, ReviewMode, SubmissionStatus, Verdict
from app.domain.feedback import FeedbackContext, FeedbackGenerationError, GeneratedFeedback
from app.domain.ports import UnitOfWork
from app.infra.ai.rule_based import RuleBasedFeedbackGenerator
from app.services.feedback_service import FeedbackService
from app.services.feedback_verifier import FeedbackVerifier
from tests.factories import NOW, make_submission
from tests.fakes import FixedClock
from tests.feedback_fixtures import good_feedback, result
from tests.world import World


class ScriptedGenerator:
    """정해 둔 결과(피드백 dict 또는 예외)를 차례로 돌려주는 생성기."""

    def __init__(self, *outputs: dict[str, Any] | Exception, model: str = "fake/v1") -> None:
        self._outputs = list(outputs)
        self.calls: list[list[str]] = []
        self._model = model

    def generate(self, context: FeedbackContext, retry_notes: list[str]) -> GeneratedFeedback:
        self.calls.append(list(retry_notes))
        output = self._outputs.pop(0)
        if isinstance(output, Exception):
            raise output
        return GeneratedFeedback(content=output, model=self._model)


def _ok(**overrides: Any) -> dict[str, Any]:
    # world의 과제: 공개 1(입력 "1 2", 기대 "3"), 히든 1. 학생 코드는 아래 graded fixture 참고.
    content = good_feedback(
        evidence=[{"type": "test", "quote": "공개 1", "ref": "공개 1"}],
        hints=["출력값을 확인하세요.", "계산식을 확인하세요.", "연산자를 문제에 맞게 바꿔 보세요."],
    )
    content.update(overrides)
    return content


@pytest.fixture
def graded(world: World, uow_factory: Callable[[], UnitOfWork]) -> int:
    """공개·히든 테스트 모두 오답인 채점 완료 제출."""
    with uow_factory() as uow:
        submission = make_submission(world.assignment_id, world.student1.id or 0)
        submission.status = SubmissionStatus.GRADED
        submission.score = 0.0
        uow.submissions.add(submission)
        uow.submissions.save(submission)
        uow.submissions.replace_results(
            submission.id or 0,
            [
                result(world.public_case_id, Verdict.WA, "-1\n"),
                result(world.hidden_case_id, Verdict.WA, "0\n"),
            ],
        )
        uow.commit()
        return submission.id or 0


def _service(
    uow_factory: Callable[[], UnitOfWork],
    clock: FixedClock,
    generator: object,
    fallback: object | None = None,
) -> FeedbackService:
    return FeedbackService(
        uow_factory,
        generator,  # type: ignore[arg-type]
        FeedbackVerifier(),
        clock,
        fallback=fallback,  # type: ignore[arg-type]
        max_attempts=2,
        confidence_threshold=0.7,
    )


def _latest(uow_factory: Callable[[], UnitOfWork], submission_id: int) -> Feedback:
    with uow_factory() as uow:
        feedback = uow.feedbacks.latest_for_submission(submission_id)
    assert feedback is not None
    return feedback


def test_request_creates_pending_feedback_only_for_failed_graded_submissions(
    graded: int, world: World, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    service = _service(uow_factory, clock, ScriptedGenerator())
    with uow_factory() as uow:
        queued = uow.submissions.add(
            make_submission(world.assignment_id, world.student1.id or 0, attempt_no=2)
        )
        uow.commit()

    first = service.request(graded)
    second = service.request(graded)

    assert service.request(queued.id or 0) is None  # 아직 채점 전
    assert first is not None and second is not None
    assert _latest(uow_factory, graded).version == 2
    assert _latest(uow_factory, graded).status == FeedbackStatus.PENDING


def test_verified_feedback_is_published(
    graded: int, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    service = _service(uow_factory, clock, ScriptedGenerator(_ok()))
    service.request(graded)

    assert service.process_next() is not None

    feedback = _latest(uow_factory, graded)
    assert feedback.status == FeedbackStatus.VERIFIED
    assert feedback.published_at == NOW
    assert feedback.confidence == 0.9
    assert feedback.model == "fake/v1"
    assert feedback.verification is not None and feedback.verification["passed"] is True
    assert service.process_next() is None  # 대기 중인 피드백 없음


def test_low_confidence_goes_to_human_review(
    graded: int, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    service = _service(uow_factory, clock, ScriptedGenerator(_ok(confidence=0.4)))
    service.request(graded)

    service.process_next()

    feedback = _latest(uow_factory, graded)
    assert feedback.status == FeedbackStatus.NEEDS_REVIEW
    assert feedback.published_at is None
    assert "신뢰도" in feedback.verification["route"]  # type: ignore[index]


def test_review_mode_all_always_goes_to_human_review(
    graded: int, world: World, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    with uow_factory() as uow:
        assignment = uow.assignments.get(world.assignment_id)
        assert assignment is not None
        assignment.review_mode = ReviewMode.ALL
        uow.assignments.update(assignment)
        uow.commit()
    service = _service(uow_factory, clock, ScriptedGenerator(_ok(confidence=0.99)))
    service.request(graded)

    service.process_next()

    assert _latest(uow_factory, graded).status == FeedbackStatus.NEEDS_REVIEW


def test_failed_verification_is_retried_with_reasons(
    graded: int, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    fabricated = _ok(evidence=[{"type": "log", "quote": "NullPointerException", "ref": "x"}])
    generator = ScriptedGenerator(fabricated, _ok())
    service = _service(uow_factory, clock, generator)
    service.request(graded)

    service.process_next()

    assert generator.calls[0] == []
    assert any("evidence_grounded" in note for note in generator.calls[1])
    feedback = _latest(uow_factory, graded)
    assert feedback.status == FeedbackStatus.VERIFIED
    assert len(feedback.verification["attempts"]) == 2  # type: ignore[index]


def test_repeated_failure_falls_back_to_rule_based_feedback(
    graded: int, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    generator = ScriptedGenerator(
        FeedbackGenerationError("API down"), _ok(error_type="COMPILE_ERROR")
    )
    service = _service(uow_factory, clock, generator, fallback=RuleBasedFeedbackGenerator())
    service.request(graded)

    service.process_next()

    feedback = _latest(uow_factory, graded)
    assert feedback.status == FeedbackStatus.FALLBACK
    assert feedback.model == "rule-based/v1"
    assert feedback.published_at == NOW
    assert feedback.verification["route"] == "fallback"  # type: ignore[index]


def test_everything_failing_marks_unavailable(
    graded: int, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    error = FeedbackGenerationError("down")
    service = _service(
        uow_factory, clock, ScriptedGenerator(error, error), fallback=ScriptedGenerator(error)
    )
    service.request(graded)

    service.process_next()

    feedback = _latest(uow_factory, graded)
    assert feedback.status == FeedbackStatus.UNAVAILABLE
    assert feedback.content == {}
    assert feedback.published_at is None


def test_rule_based_generator_end_to_end_on_wrong_answer(
    graded: int, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    """API 키 없이 쓰는 기본 구성: 오답은 원인을 확정할 수 없어 교수 검토로 갑니다."""
    service = _service(uow_factory, clock, RuleBasedFeedbackGenerator())
    service.request(graded)

    service.process_next()

    feedback = _latest(uow_factory, graded)
    assert feedback.status == FeedbackStatus.NEEDS_REVIEW
    assert feedback.verification["passed"] is True  # type: ignore[index]
