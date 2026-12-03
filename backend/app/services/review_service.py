"""교수 검토 워크플로 (FR-19 사람 확인, FR-21 처리 이력).

- 검토 큐: 담당 과목의 NEEDS_REVIEW 피드백(관리자는 전체). 재채점으로 새 버전이 생기면
  제출별 최신 버전만 보여 줍니다(이전 버전은 학생에게도 보이지 않으므로 검토할 필요가 없음).
- 검토 상세: 코드·채점 결과·AI 피드백·검증 결과·이전 검토 이력
- 검토 처리: 승인 / 수정 후 승인 / 반려. 처리 결과와 검토자·시각·의견을 이력으로 남깁니다.
  수정 승인한 내용도 형식 검사와 정답 유출 검사를 통과해야 공개됩니다.
  반려하면 학생에게는 '피드백 없음'으로 보입니다.
"""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from app.domain.entities import Assignment, Course, Feedback, Review, Submission, User
from app.domain.enums import FeedbackStatus, ReviewDecision, Role
from app.domain.errors import ForbiddenError, NotFoundError, ValidationError
from app.domain.feedback import build_context
from app.domain.ports import Clock, UnitOfWork
from app.services.access import can_view_course
from app.services.feedback_verifier import FeedbackVerifier, LeakRule, SchemaRule


@dataclass(frozen=True, slots=True)
class ReviewItem:
    feedback: Feedback
    submission: Submission
    assignment: Assignment
    course: Course
    student: User | None
    reviews: list[Review] = field(default_factory=list)


class ReviewService:
    def __init__(self, uow_factory: Callable[[], UnitOfWork], clock: Clock) -> None:
        self._uow_factory = uow_factory
        self._clock = clock
        # 교수가 고친 내용은 형식과 정답 유출만 검사합니다(진단·근거 판단은 교수에게 맡깁니다).
        self._edit_verifier = FeedbackVerifier([SchemaRule(), LeakRule()])

    def queue(self, user: User, assignment_id: int | None = None) -> list[ReviewItem]:
        """검토 대기 피드백을 오래된 순서로 돌려줍니다."""
        _require_reviewer(user)
        items: list[ReviewItem] = []
        with self._uow_factory() as uow:
            for feedback in uow.feedbacks.list_by_status(FeedbackStatus.NEEDS_REVIEW):
                latest = uow.feedbacks.latest_for_submission(feedback.submission_id)
                if latest is not None and latest.id != feedback.id:
                    continue  # 재채점으로 대체된 이전 버전
                item = self._load(uow, user, feedback, with_history=False)
                if item is None:
                    continue
                if assignment_id is not None and item.assignment.id != assignment_id:
                    continue
                items.append(item)
        return items

    def detail(self, user: User, feedback_id: int) -> ReviewItem:
        _require_reviewer(user)
        with self._uow_factory() as uow:
            feedback = uow.feedbacks.get(feedback_id)
            item = self._load(uow, user, feedback, with_history=True) if feedback else None
        if item is None:
            raise NotFoundError("피드백을 찾을 수 없습니다.", code="FEEDBACK_NOT_FOUND")
        return item

    def review(
        self,
        user: User,
        feedback_id: int,
        decision: ReviewDecision,
        edited_content: dict[str, Any] | None = None,
        comment: str | None = None,
    ) -> ReviewItem:
        _require_reviewer(user)
        with self._uow_factory() as uow:
            feedback = uow.feedbacks.get(feedback_id)
            item = self._load(uow, user, feedback, with_history=False) if feedback else None
            if item is None or feedback is None:
                raise NotFoundError("피드백을 찾을 수 없습니다.", code="FEEDBACK_NOT_FOUND")
            if decision == ReviewDecision.EDIT_APPROVE:
                edited_content = self._check_edit(item, edited_content)
            review = Review(
                id=None,
                feedback_id=feedback_id,
                reviewer_id=user.id or 0,
                decision=decision,
                reviewed_at=self._clock.now(),
                edited_content=edited_content if decision == ReviewDecision.EDIT_APPROVE else None,
                comment=(comment or "").strip() or None,
            )
            review.apply_to(feedback)  # 검토 대기 상태가 아니면 ConflictError
            uow.feedbacks.save(feedback)
            uow.reviews.add(review)
            uow.commit()
            history = uow.reviews.list_by_feedback(feedback_id)
        return ReviewItem(
            feedback, item.submission, item.assignment, item.course, item.student, history
        )

    def _check_edit(self, item: ReviewItem, edited: dict[str, Any] | None) -> dict[str, Any]:
        if not edited:
            raise ValidationError("수정 승인에는 수정한 내용이 필요합니다.", code="EDIT_REQUIRED")
        # 교수가 바꾸지 않은 항목(근거·신뢰도 등)은 원래 값을 이어받습니다.
        content = {**item.feedback.content, **edited}
        context = build_context(item.assignment, item.submission)
        report = self._edit_verifier.verify(content, context, item.assignment.reference_solution)
        if not report.passed:
            raise ValidationError(
                "수정한 피드백이 형식 또는 정답 유출 검사를 통과하지 못했습니다.",
                code="EDIT_VERIFICATION_FAILED",
                detail=report.failures(),
            )
        return content

    @staticmethod
    def _load(
        uow: UnitOfWork, user: User, feedback: Feedback | None, *, with_history: bool
    ) -> ReviewItem | None:
        """볼 수 없는 피드백(담당이 아닌 과목)은 None을 돌려줍니다."""
        if feedback is None:
            return None
        submission = uow.submissions.get(feedback.submission_id)
        assignment = uow.assignments.get(submission.assignment_id) if submission else None
        course = uow.courses.get(assignment.course_id) if assignment else None
        if submission is None or assignment is None or course is None:
            return None
        if not can_view_course(uow, user, course):
            return None
        student = uow.users.get(submission.student_id)
        history = uow.reviews.list_by_feedback(feedback.id or 0) if with_history else []
        return ReviewItem(feedback, submission, assignment, course, student, history)


def _require_reviewer(user: User) -> None:
    if user.role not in (Role.INSTRUCTOR, Role.ADMIN):
        raise ForbiddenError("교수·관리자만 검토할 수 있습니다.", code="ROLE_FORBIDDEN")
