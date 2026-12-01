from datetime import timedelta

import pytest

from app.domain.entities import (
    Admin,
    Feedback,
    Instructor,
    Review,
    Student,
    TestCase,
    TestResult,
    build_user,
    normalize_output,
)
from app.domain.enums import (
    FeedbackStatus,
    ReviewDecision,
    Role,
    SubmissionStatus,
    Verdict,
)
from app.domain.errors import ConflictError, ValidationError
from tests.factories import NOW, make_assignment, make_submission, make_test_case


def _feedback(status: FeedbackStatus) -> Feedback:
    return Feedback(id=1, submission_id=1, version=1, content={"hints": ["a"]}, status=status)


def _review(decision: ReviewDecision, edited: dict[str, object] | None = None) -> Review:
    return Review(
        id=None,
        feedback_id=1,
        reviewer_id=2,
        decision=decision,
        reviewed_at=NOW,
        edited_content=edited,
    )


# ───────── 사용자 ─────────


@pytest.mark.parametrize(
    ("role", "user_type"),
    [(Role.STUDENT, Student), (Role.INSTRUCTOR, Instructor), (Role.ADMIN, Admin)],
)
def test_build_user_returns_subclass_for_role(role: Role, user_type: type) -> None:
    user = build_user(id=None, username="u", password_hash="h", name="n", role=role, created_at=NOW)

    assert type(user) is user_type
    assert user.role == role


# ───────── 테스트케이스 출력 비교 ─────────


def test_normalize_output_ignores_trailing_whitespace_and_blank_lines() -> None:
    assert normalize_output("a  \r\nb\n\n\n") == ["a", "b"]


def test_normalize_output_keeps_inner_blank_lines() -> None:
    assert normalize_output("a\n\nb") == ["a", "", "b"]


@pytest.mark.parametrize(
    ("actual", "expected_match"),
    [
        ("3\n", True),
        ("3", True),
        ("3  \n\n", True),
        ("4\n", False),
        (" 3\n", False),  # 앞쪽 공백은 의미 있는 차이로 봅니다.
        ("3 4\n", False),
    ],
)
def test_test_case_matches(actual: str, expected_match: bool) -> None:
    case: TestCase = make_test_case()

    assert case.matches(actual) is expected_match


def test_test_result_passed_only_for_ac() -> None:
    def result(verdict: Verdict) -> TestResult:
        return TestResult(
            id=None,
            submission_id=1,
            test_case_id=1,
            verdict=verdict,
            actual_output=None,
            stderr=None,
            time_ms=None,
            points=0,
        )

    assert result(Verdict.AC).passed()
    assert not result(Verdict.WA).passed()


# ───────── 과제 ─────────


def test_assignment_is_open_before_and_at_due_date() -> None:
    assignment = make_assignment(course_id=1, due_at=NOW + timedelta(hours=1))

    assert assignment.is_open(NOW)
    assert assignment.is_open(NOW + timedelta(hours=1))
    assert not assignment.is_open(NOW + timedelta(hours=1, seconds=1))


def test_assignment_without_due_date_is_always_open() -> None:
    assignment = make_assignment(course_id=1, due_at=None)

    assert assignment.is_open(NOW + timedelta(days=3650))


def test_assignment_total_weight_sums_test_cases() -> None:
    assignment = make_assignment(
        course_id=1,
        test_cases=[make_test_case(weight=10), make_test_case(weight=30)],
    )

    assert assignment.total_weight() == 40


# ───────── 제출 상태 전이 ─────────


def test_submission_normal_lifecycle() -> None:
    submission = make_submission(assignment_id=1, student_id=1)

    submission.start(NOW)
    assert submission.status == SubmissionStatus.RUNNING
    assert submission.started_at == NOW

    submission.mark_graded(85.0)
    assert submission.status == SubmissionStatus.GRADED
    assert submission.score == 85.0


def test_submission_cannot_be_graded_before_start() -> None:
    submission = make_submission(assignment_id=1, student_id=1)

    with pytest.raises(ConflictError) as exc_info:
        submission.mark_graded(10)

    assert exc_info.value.code == "INVALID_SUBMISSION_STATE"


def test_submission_error_and_requeue() -> None:
    submission = make_submission(assignment_id=1, student_id=1)
    submission.start(NOW)

    submission.mark_error()
    submission.requeue()

    assert submission.status == SubmissionStatus.QUEUED
    assert submission.started_at is None


def test_graded_submission_cannot_be_requeued() -> None:
    submission = make_submission(assignment_id=1, student_id=1, status=SubmissionStatus.GRADED)

    with pytest.raises(ConflictError):
        submission.requeue()


# ───────── 피드백·검토 ─────────


@pytest.mark.parametrize(
    ("status", "publishable"),
    [
        (FeedbackStatus.VERIFIED, True),
        (FeedbackStatus.APPROVED, True),
        (FeedbackStatus.PENDING, False),
        (FeedbackStatus.NEEDS_REVIEW, False),
        (FeedbackStatus.REJECTED, False),
        (FeedbackStatus.FALLBACK, False),
        (FeedbackStatus.UNAVAILABLE, False),
    ],
)
def test_feedback_is_publishable(status: FeedbackStatus, publishable: bool) -> None:
    assert _feedback(status).is_publishable() is publishable


def test_review_approve_publishes_feedback() -> None:
    feedback = _feedback(FeedbackStatus.NEEDS_REVIEW)

    _review(ReviewDecision.APPROVE).apply_to(feedback)

    assert feedback.status == FeedbackStatus.APPROVED
    assert feedback.published_at == NOW
    assert feedback.content == {"hints": ["a"]}


def test_review_edit_approve_replaces_content() -> None:
    feedback = _feedback(FeedbackStatus.NEEDS_REVIEW)

    _review(ReviewDecision.EDIT_APPROVE, {"hints": ["수정됨"]}).apply_to(feedback)

    assert feedback.status == FeedbackStatus.APPROVED
    assert feedback.content == {"hints": ["수정됨"]}


def test_review_edit_approve_requires_edited_content() -> None:
    feedback = _feedback(FeedbackStatus.NEEDS_REVIEW)

    with pytest.raises(ValidationError):
        _review(ReviewDecision.EDIT_APPROVE).apply_to(feedback)

    assert feedback.status == FeedbackStatus.NEEDS_REVIEW


def test_review_reject_does_not_publish() -> None:
    feedback = _feedback(FeedbackStatus.NEEDS_REVIEW)

    _review(ReviewDecision.REJECT).apply_to(feedback)

    assert feedback.status == FeedbackStatus.REJECTED
    assert feedback.published_at is None


@pytest.mark.parametrize("status", [FeedbackStatus.APPROVED, FeedbackStatus.VERIFIED])
def test_review_only_applies_to_needs_review_feedback(status: FeedbackStatus) -> None:
    feedback = _feedback(status)

    with pytest.raises(ConflictError) as exc_info:
        _review(ReviewDecision.APPROVE).apply_to(feedback)

    assert exc_info.value.code == "FEEDBACK_NOT_REVIEWABLE"
