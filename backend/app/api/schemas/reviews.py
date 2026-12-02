"""검토·통계 스키마 (교수·관리자 전용)."""

from typing import Literal

from pydantic import AwareDatetime, BaseModel, Field

from app.api.schemas.submissions import (
    EvidenceRead,
    FeedbackInstructorRead,
    SubmissionInstructorRead,
)
from app.domain.entities import Review
from app.domain.enums import ReviewDecision
from app.domain.feedback import HINT_COUNT
from app.services.review_service import ReviewItem
from app.services.stats_service import AssignmentStats
from app.services.submission_service import SubmissionView


class ReviewQueueItemRead(BaseModel):
    feedback_id: int
    submission_id: int
    assignment_id: int
    assignment_title: str
    course_code: str
    student_username: str | None
    attempt_no: int
    score: float | None
    submitted_at: AwareDatetime
    error_type: str | None
    confidence: float | None
    model: str | None
    route: str | None = Field(description="검토로 온 이유")

    @classmethod
    def from_item(cls, item: ReviewItem) -> "ReviewQueueItemRead":
        f, s = item.feedback, item.submission
        return cls(
            feedback_id=f.id or 0,
            submission_id=s.id or 0,
            assignment_id=item.assignment.id or 0,
            assignment_title=item.assignment.title,
            course_code=item.course.code,
            student_username=item.student.username if item.student else None,
            attempt_no=s.attempt_no,
            score=s.score,
            submitted_at=s.submitted_at,
            error_type=f.content.get("error_type"),
            confidence=f.confidence,
            model=f.model,
            route=(f.verification or {}).get("route"),
        )


class ReviewRead(BaseModel):
    id: int
    reviewer_id: int
    decision: ReviewDecision
    comment: str | None
    reviewed_at: AwareDatetime

    @classmethod
    def from_entity(cls, review: Review) -> "ReviewRead":
        return cls(
            id=review.id or 0,
            reviewer_id=review.reviewer_id,
            decision=review.decision,
            comment=review.comment,
            reviewed_at=review.reviewed_at,
        )


class ReviewDetailRead(BaseModel):
    feedback: FeedbackInstructorRead
    submission: SubmissionInstructorRead
    reviews: list[ReviewRead]

    @classmethod
    def from_item(cls, item: ReviewItem) -> "ReviewDetailRead":
        view = SubmissionView(
            item.submission, item.assignment, item.course, item.student, item.feedback
        )
        return cls(
            feedback=FeedbackInstructorRead.from_feedback(item.feedback),
            submission=SubmissionInstructorRead.from_view(view),
            reviews=[ReviewRead.from_entity(r) for r in item.reviews],
        )


class FeedbackEdit(BaseModel):
    """교수가 고칠 수 있는 항목. 보내지 않은 항목은 원래 값을 유지합니다."""

    root_cause: str | None = Field(default=None, min_length=1, max_length=1000)
    hints: list[str] | None = Field(default=None, min_length=HINT_COUNT, max_length=HINT_COUNT)
    concepts: list[str] | None = Field(default=None, max_length=10)
    evidence: list[EvidenceRead] | None = Field(default=None, min_length=1, max_length=5)


class ReviewCreate(BaseModel):
    decision: ReviewDecision
    edited: FeedbackEdit | None = Field(default=None, description="수정 승인일 때만")
    comment: str | None = Field(default=None, max_length=1000)


# ───────── 통계


class TestPassRateRead(BaseModel):
    __test__ = False

    test_case_id: int
    name: str
    is_hidden: bool
    passed: int
    total: int


class ScoreBucketRead(BaseModel):
    label: str
    count: int


class AssignmentStatsRead(BaseModel):
    assignment_id: int
    assignment_title: str
    course_code: str
    enrolled_students: int
    submitted_students: int
    submission_count: int
    graded_count: int
    average_best_score: float | None
    full_score_students: int
    score_distribution: list[ScoreBucketRead] = Field(description="낮은 점수 구간부터 순서대로")
    error_types: dict[str, int]
    test_pass_rates: list[TestPassRateRead]
    feedback_status: dict[str, int]
    review_pending: int
    score_policy: Literal["best"] = "best"

    @classmethod
    def from_stats(cls, stats: AssignmentStats) -> "AssignmentStatsRead":
        return cls(
            assignment_id=stats.assignment.id or 0,
            assignment_title=stats.assignment.title,
            course_code=stats.course.code,
            enrolled_students=stats.enrolled_students,
            submitted_students=stats.submitted_students,
            submission_count=stats.submission_count,
            graded_count=stats.graded_count,
            average_best_score=stats.average_best_score,
            full_score_students=stats.full_score_students,
            score_distribution=[
                ScoreBucketRead(label=label, count=count)
                for label, count in stats.score_distribution.items()
            ],
            error_types=stats.error_types,
            test_pass_rates=[
                TestPassRateRead(
                    test_case_id=r.test_case_id,
                    name=r.name,
                    is_hidden=r.is_hidden,
                    passed=r.passed,
                    total=r.total,
                )
                for r in stats.test_pass_rates
            ],
            feedback_status=stats.feedback_status,
            review_pending=stats.review_pending,
        )
