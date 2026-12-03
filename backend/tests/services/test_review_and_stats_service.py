"""교수 검토(FR-19, FR-21)와 과제 통계·성적 내보내기(FR-25, FR-26)."""

from collections.abc import Callable

import pytest

from app.domain.enums import FeedbackStatus, ReviewDecision, SubmissionStatus, Verdict
from app.domain.errors import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.domain.ports import UnitOfWork
from app.infra.ai.rule_based import RuleBasedFeedbackGenerator
from app.services.feedback_service import FeedbackService
from app.services.feedback_verifier import FeedbackVerifier
from app.services.review_service import ReviewService
from app.services.stats_service import StatsService
from tests.factories import NOW, make_submission
from tests.fakes import FixedClock
from tests.feedback_fixtures import result
from tests.world import REFERENCE, World


def _graded(
    uow_factory: Callable[[], UnitOfWork],
    world: World,
    verdicts: tuple[Verdict, Verdict],
    score: float,
    attempt: int = 1,
    student_id: int | None = None,
) -> int:
    with uow_factory() as uow:
        submission = make_submission(
            world.assignment_id, student_id or world.student1.id or 0, attempt_no=attempt
        )
        submission.status = SubmissionStatus.GRADED
        submission.score = score
        uow.submissions.add(submission)
        uow.submissions.save(submission)
        uow.submissions.replace_results(
            submission.id or 0,
            [result(world.public_case_id, verdicts[0]), result(world.hidden_case_id, verdicts[1])],
        )
        uow.commit()
        return submission.id or 0


@pytest.fixture
def pending_feedback(world: World, uow_factory: Callable[[], UnitOfWork], clock: FixedClock) -> int:
    """오답 제출 → 규칙 기반 피드백(신뢰도 0.5) → 교수 검토 대기."""
    submission_id = _graded(uow_factory, world, (Verdict.WA, Verdict.WA), 0.0)
    feedback = FeedbackService(uow_factory, RuleBasedFeedbackGenerator(), FeedbackVerifier(), clock)
    feedback_id = feedback.request(submission_id)
    feedback.process_next()
    assert feedback_id is not None
    return feedback_id


@pytest.fixture
def reviews(uow_factory: Callable[[], UnitOfWork], clock: FixedClock) -> ReviewService:
    return ReviewService(uow_factory, clock)


# ───────── 검토


def test_queue_shows_pending_feedback_to_course_instructor_only(
    reviews: ReviewService, world: World, pending_feedback: int
) -> None:
    assert [i.feedback.id for i in reviews.queue(world.prof1)] == [pending_feedback]
    assert [i.feedback.id for i in reviews.queue(world.admin)] == [pending_feedback]
    assert reviews.queue(world.prof2) == []
    assert reviews.queue(world.prof1, assignment_id=9999) == []
    with pytest.raises(ForbiddenError):
        reviews.queue(world.student1)


def test_queue_hides_versions_superseded_by_regrade(
    reviews: ReviewService,
    world: World,
    pending_feedback: int,
    uow_factory: Callable[[], UnitOfWork],
    clock: FixedClock,
) -> None:
    """재채점으로 같은 제출에 새 피드백 버전이 생기면 큐에는 최신 버전만 남습니다."""
    with uow_factory() as uow:
        old = uow.feedbacks.get(pending_feedback)
        assert old is not None
        submission_id = old.submission_id
    feedback = FeedbackService(uow_factory, RuleBasedFeedbackGenerator(), FeedbackVerifier(), clock)
    newer = feedback.request(submission_id)
    feedback.process_next()

    assert newer is not None and newer != pending_feedback
    assert [i.feedback.id for i in reviews.queue(world.prof1)] == [newer]


def test_approve_publishes_and_records_history(
    reviews: ReviewService, world: World, pending_feedback: int
) -> None:
    item = reviews.review(world.prof1, pending_feedback, ReviewDecision.APPROVE, comment=" 좋음 ")

    assert item.feedback.status == FeedbackStatus.APPROVED
    assert item.feedback.published_at == NOW
    assert [(r.decision, r.reviewer_id, r.comment) for r in item.reviews] == [
        (ReviewDecision.APPROVE, world.prof1.id, "좋음")
    ]
    assert reviews.queue(world.prof1) == []
    assert len(reviews.detail(world.prof1, pending_feedback).reviews) == 1


def test_edit_approve_merges_edits_and_keeps_untouched_fields(
    reviews: ReviewService, world: World, pending_feedback: int
) -> None:
    original = reviews.detail(world.prof1, pending_feedback).feedback.content
    hints = [
        "입력 범위를 확인하세요.",
        "덧셈 결과를 담는 변수를 보세요.",
        "더 큰 정수형을 써 보세요.",
    ]

    item = reviews.review(
        world.prof1, pending_feedback, ReviewDecision.EDIT_APPROVE, {"hints": hints}
    )

    assert item.feedback.status == FeedbackStatus.APPROVED
    assert item.feedback.content["hints"] == hints
    assert item.feedback.content["evidence"] == original["evidence"]
    assert item.reviews[0].edited_content == item.feedback.content


def test_edit_that_leaks_the_reference_solution_is_refused(
    reviews: ReviewService, world: World, pending_feedback: int
) -> None:
    leak = next(line.strip() for line in REFERENCE.splitlines() if len(line.strip()) > 15)
    hints = ["방향", "위치", f"{leak} 처럼 고치세요"]

    with pytest.raises(ValidationError) as error:
        reviews.review(world.prof1, pending_feedback, ReviewDecision.EDIT_APPROVE, {"hints": hints})

    assert error.value.code == "EDIT_VERIFICATION_FAILED"
    assert (
        reviews.detail(world.prof1, pending_feedback).feedback.status == FeedbackStatus.NEEDS_REVIEW
    )


def test_edit_approve_without_content_is_refused(
    reviews: ReviewService, world: World, pending_feedback: int
) -> None:
    with pytest.raises(ValidationError):
        reviews.review(world.prof1, pending_feedback, ReviewDecision.EDIT_APPROVE, None)


def test_reject_hides_feedback_and_second_review_conflicts(
    reviews: ReviewService, world: World, pending_feedback: int
) -> None:
    item = reviews.review(world.prof1, pending_feedback, ReviewDecision.REJECT, comment="근거 부족")

    assert item.feedback.status == FeedbackStatus.REJECTED
    assert item.feedback.published_at is None
    with pytest.raises(ConflictError):
        reviews.review(world.admin, pending_feedback, ReviewDecision.APPROVE)


def test_other_instructor_cannot_see_or_review(
    reviews: ReviewService, world: World, pending_feedback: int
) -> None:
    with pytest.raises(NotFoundError):
        reviews.detail(world.prof2, pending_feedback)
    with pytest.raises(NotFoundError):
        reviews.review(world.prof2, pending_feedback, ReviewDecision.APPROVE)


# ───────── 통계와 성적


@pytest.fixture
def stats(uow_factory: Callable[[], UnitOfWork]) -> StatsService:
    return StatsService(uow_factory)


def test_assignment_stats_counts_enrolled_students_only(
    stats: StatsService, world: World, uow_factory: Callable[[], UnitOfWork], pending_feedback: int
) -> None:
    _graded(uow_factory, world, (Verdict.AC, Verdict.AC), 100.0, attempt=2)
    # 수강하지 않은 학생의 제출은 집계하지 않습니다.
    _graded(uow_factory, world, (Verdict.CE, Verdict.CE), 0.0, student_id=world.student2.id)

    result = stats.assignment_stats(world.prof1, world.assignment_id)

    assert result.enrolled_students == 1
    assert result.submitted_students == 1
    assert result.submission_count == result.graded_count == 2
    assert result.average_best_score == 100.0
    assert result.full_score_students == 1
    assert result.score_distribution == {"0~59": 0, "60~79": 0, "80~99": 0, "100": 1}
    assert result.error_types == {"WRONG_ANSWER": 1}
    assert [(r.name, r.passed, r.total) for r in result.test_pass_rates] == [
        ("공개 1", 1, 2),
        ("히든 1", 1, 2),
    ]
    assert result.review_pending == 1
    assert result.feedback_status == {"NEEDS_REVIEW": 1}


def test_stats_are_for_course_staff_only(stats: StatsService, world: World) -> None:
    with pytest.raises(ForbiddenError):
        stats.assignment_stats(world.student1, world.assignment_id)
    with pytest.raises(NotFoundError):
        stats.assignment_stats(world.prof2, world.assignment_id)


def test_grades_csv_lists_every_enrolled_student_with_best_score(
    stats: StatsService, world: World, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    _graded(uow_factory, world, (Verdict.AC, Verdict.WA), 40.0, attempt=1)
    _graded(uow_factory, world, (Verdict.WA, Verdict.WA), 0.0, attempt=2)

    filename, content = stats.grades_csv(world.prof1, world.assignment_id)

    assert filename == f"assignment-{world.assignment_id}-grades.csv"
    assert content.startswith("﻿아이디,이름,제출 횟수,최고 점수,최근 점수")
    assert content.splitlines()[1].startswith("student01,가상 student01,2,40.0,0.0,")


def test_grades_csv_includes_students_without_submissions(
    stats: StatsService, world: World
) -> None:
    _, content = stats.grades_csv(world.admin, world.assignment_id)

    assert content.splitlines()[1] == "student01,가상 student01,0,,,"
