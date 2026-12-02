"""AI 피드백 생성·검증·라우팅 (설계서 8.1의 ①~⑤, FR-15~19).

흐름
1. 채점이 끝나면 request()가 PENDING 피드백을 만듭니다(통과하지 못한 테스트가 있을 때만).
2. 워커가 한가할 때 process_next()가 PENDING 피드백 하나를 처리합니다.
   생성 → 검증을 최대 max_attempts번 시도하고, 실패 이유를 다음 생성에 알려 줍니다.
3. 검증을 통과하면 신뢰도와 과제의 검토 모드로 공개 여부를 정합니다.
   - 검토 모드 ALL이거나 신뢰도가 기준 미만 → NEEDS_REVIEW (교수 확인 후 공개, M6)
   - 그 밖 → VERIFIED (바로 공개)
4. 끝내 통과하지 못하면 규칙 기반 피드백으로 대체(FALLBACK)하고, 그것도 안 되면 UNAVAILABLE.

점수는 이미 채점으로 확정되어 있으며 이 과정은 점수에 영향을 주지 않습니다(설계 원칙 1).
"""

import logging
from collections.abc import Callable
from typing import Any

from app.domain.entities import Assignment, Feedback, Submission
from app.domain.enums import FeedbackStatus, ReviewMode, SubmissionStatus, Verdict
from app.domain.feedback import FeedbackContext, FeedbackGenerationError, build_context
from app.domain.ports import Clock, FeedbackGenerator, UnitOfWork
from app.services.feedback_verifier import FeedbackVerifier

logger = logging.getLogger(__name__)


class FeedbackService:
    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork],
        generator: FeedbackGenerator,
        verifier: FeedbackVerifier,
        clock: Clock,
        fallback: FeedbackGenerator | None = None,
        max_attempts: int = 2,
        confidence_threshold: float = 0.7,
    ) -> None:
        self._uow_factory = uow_factory
        self._generator = generator
        self._fallback = fallback
        self._verifier = verifier
        self._clock = clock
        self._max_attempts = max_attempts
        self._threshold = confidence_threshold

    def request(self, submission_id: int) -> int | None:
        """채점된 제출에 실패한 테스트가 있으면 PENDING 피드백을 만들고 ID를 돌려줍니다."""
        with self._uow_factory() as uow:
            submission = uow.submissions.get(submission_id)
            if submission is None or submission.status != SubmissionStatus.GRADED:
                return None
            if all(r.verdict == Verdict.AC for r in submission.test_results):
                return None
            version = len(uow.feedbacks.list_by_submission(submission_id)) + 1
            feedback = uow.feedbacks.add(
                Feedback(
                    id=None,
                    submission_id=submission_id,
                    version=version,
                    content={},
                    status=FeedbackStatus.PENDING,
                )
            )
            uow.commit()
            return feedback.id

    def process_next(self) -> int | None:
        """가장 오래된 PENDING 피드백 하나를 처리하고 ID를 돌려줍니다. 없으면 None."""
        with self._uow_factory() as uow:
            pending = uow.feedbacks.list_by_status(FeedbackStatus.PENDING)
            if not pending:
                return None
            feedback = pending[0]
            submission = uow.submissions.get(feedback.submission_id)
            assignment = uow.assignments.get(submission.assignment_id) if submission else None
        if submission is None or assignment is None:
            self._save(feedback, FeedbackStatus.UNAVAILABLE, {}, None, {"reason": "대상 없음"})
            return feedback.id
        self._process(feedback, submission, assignment)
        return feedback.id

    def _process(self, feedback: Feedback, submission: Submission, assignment: Assignment) -> None:
        context = build_context(assignment, submission)
        reference = assignment.reference_solution
        attempts: list[dict[str, Any]] = []
        notes: list[str] = []
        for _ in range(self._max_attempts):
            outcome = self._attempt(self._generator, context, reference, notes)
            attempts.append(outcome["log"])
            if outcome["passed"]:
                status, reason = self._route(outcome["content"], assignment)
                verification = {**outcome["report"], "attempts": attempts, "route": reason}
                self._save(feedback, status, outcome["content"], outcome["model"], verification)
                return
            notes = outcome["log"]["failures"]

        if self._fallback is not None:
            outcome = self._attempt(self._fallback, context, reference, [])
            attempts.append(outcome["log"])
            if outcome["passed"]:
                verification = {**outcome["report"], "attempts": attempts, "route": "fallback"}
                self._save(
                    feedback,
                    FeedbackStatus.FALLBACK,
                    outcome["content"],
                    outcome["model"],
                    verification,
                )
                return
        self._save(feedback, FeedbackStatus.UNAVAILABLE, {}, None, {"attempts": attempts})

    def _attempt(
        self,
        generator: FeedbackGenerator,
        context: FeedbackContext,
        reference: str | None,
        notes: list[str],
    ) -> dict[str, Any]:
        try:
            generated = generator.generate(context, notes)
        except FeedbackGenerationError as exc:
            logger.warning("feedback generation failed: %s", exc)
            return {"passed": False, "log": {"model": None, "failures": [f"생성 실패: {exc}"]}}
        report = self._verifier.verify(generated.content, context, reference)
        return {
            "passed": report.passed,
            "content": generated.content,
            "model": generated.model,
            "report": report.to_dict(),
            "log": {"model": generated.model, "failures": report.failures()},
        }

    def _route(self, content: dict[str, Any], assignment: Assignment) -> tuple[FeedbackStatus, str]:
        confidence = float(content.get("confidence", 0))
        if assignment.review_mode == ReviewMode.ALL:
            return FeedbackStatus.NEEDS_REVIEW, "과제 검토 모드가 전수 검토(ALL)"
        if confidence < self._threshold:
            return FeedbackStatus.NEEDS_REVIEW, f"신뢰도 {confidence:.2f} < 기준 {self._threshold}"
        return FeedbackStatus.VERIFIED, "검증 통과, 신뢰도 기준 이상"

    def _save(
        self,
        feedback: Feedback,
        status: FeedbackStatus,
        content: dict[str, Any],
        model: str | None,
        verification: dict[str, Any],
    ) -> None:
        feedback.status = status
        feedback.content = content
        feedback.model = model
        confidence = content.get("confidence")
        feedback.confidence = float(confidence) if isinstance(confidence, int | float) else None
        feedback.verification = verification
        if status in (FeedbackStatus.VERIFIED, FeedbackStatus.FALLBACK):
            feedback.published_at = self._clock.now()
        with self._uow_factory() as uow:
            uow.feedbacks.save(feedback)
            uow.commit()
        logger.info("feedback processed id=%s status=%s model=%s", feedback.id, status.value, model)
