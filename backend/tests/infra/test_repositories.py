"""저장소(SQLite) 동작 검증. 서비스가 의존하는 포트의 계약을 확인합니다."""

import threading
from datetime import timedelta

import pytest
from sqlalchemy.orm import Session, sessionmaker

from app.domain.entities import (
    EvalCase,
    EvalResult,
    EvalRun,
    Feedback,
    Review,
    TestResult,
)
from app.domain.enums import (
    ErrorType,
    FeedbackStatus,
    ReviewDecision,
    Role,
    SubmissionStatus,
    Verdict,
)
from app.domain.errors import ConflictError, NotFoundError
from app.infra.db.uow import SqlAlchemyUnitOfWork
from tests.factories import (
    NOW,
    make_assignment,
    make_course,
    make_submission,
    make_test_case,
    make_user,
)

Uow = SqlAlchemyUnitOfWork


def _basics(uow: Uow) -> tuple[int, int, int]:
    """교수, 학생, 과목을 만들고 (교수 id, 학생 id, 과목 id)를 반환합니다."""
    instructor = uow.users.add(make_user("prof01", Role.INSTRUCTOR))
    student = uow.users.add(make_user("student01", Role.STUDENT))
    course = uow.courses.add(make_course(instructor.id or 0))
    return instructor.id or 0, student.id or 0, course.id or 0


def _submission_id(uow: Uow, student_id: int, course_id: int, attempt_no: int = 1) -> int:
    assignment = uow.assignments.add(make_assignment(course_id, title=f"과제{attempt_no}"))
    submission = uow.submissions.add(make_submission(assignment.id or 0, student_id, attempt_no))
    return submission.id or 0


# ───────── 사용자·과목 ─────────


def test_user_add_get_and_list(uow: Uow) -> None:
    user = uow.users.add(make_user("student01"))
    uow.users.add(make_user("prof01", Role.INSTRUCTOR))

    found = uow.users.get(user.id or 0)
    assert found is not None
    assert (found.username, found.role, found.created_at) == ("student01", Role.STUDENT, NOW)
    assert uow.users.get_by_username("prof01") is not None
    assert uow.users.get_by_username("none") is None
    assert [u.username for u in uow.users.list_by_role(Role.STUDENT)] == ["student01"]


def test_duplicate_username_raises_conflict(uow: Uow) -> None:
    uow.users.add(make_user("dup"))

    with pytest.raises(ConflictError) as exc_info:
        uow.users.add(make_user("dup"))

    assert exc_info.value.code == "USERNAME_TAKEN"


def test_course_and_enrollment(uow: Uow) -> None:
    instructor_id, student_id, course_id = _basics(uow)

    assert uow.courses.get_by_code("CS101") is not None
    assert [c.id for c in uow.courses.list_for_instructor(instructor_id)] == [course_id]
    assert not uow.courses.is_enrolled(course_id, student_id)

    uow.courses.enroll(course_id, student_id, NOW)

    assert uow.courses.is_enrolled(course_id, student_id)
    assert [c.id for c in uow.courses.list_for_student(student_id)] == [course_id]
    with pytest.raises(ConflictError):
        uow.courses.enroll(course_id, student_id, NOW)


def test_course_with_unknown_instructor_raises_conflict(uow: Uow) -> None:
    with pytest.raises(ConflictError):
        uow.courses.add(make_course(instructor_id=9999))


# ───────── 과제·테스트케이스 ─────────


def test_assignment_is_saved_with_test_cases(uow: Uow) -> None:
    _, _, course_id = _basics(uow)
    cases = [make_test_case("공개 1", 10, False), make_test_case("히든 1", 20, True)]

    saved = uow.assignments.add(make_assignment(course_id, test_cases=cases))
    loaded = uow.assignments.get(saved.id or 0)

    assert loaded is not None
    assert [(c.name, c.weight, c.is_hidden) for c in loaded.test_cases] == [
        ("공개 1", 10, False),
        ("히든 1", 20, True),
    ]
    assert loaded.total_weight() == 30
    assert loaded.languages == saved.languages
    assert loaded.reference_solution == "print(a + b)"


def test_assignment_update_changes_fields_but_not_test_cases(uow: Uow) -> None:
    _, _, course_id = _basics(uow)
    saved = uow.assignments.add(make_assignment(course_id))
    saved.title = "수정된 제목"
    saved.max_attempts = 9

    uow.assignments.update(saved)
    loaded = uow.assignments.get(saved.id or 0)

    assert loaded is not None
    assert (loaded.title, loaded.max_attempts, len(loaded.test_cases)) == ("수정된 제목", 9, 1)


def test_assignment_list_for_course(uow: Uow) -> None:
    _, _, course_id = _basics(uow)
    uow.assignments.add(make_assignment(course_id, title="A"))
    uow.assignments.add(make_assignment(course_id, title="B"))

    assert [a.title for a in uow.assignments.list_for_course(course_id)] == ["A", "B"]


def test_assignment_delete_removes_its_test_cases(uow: Uow) -> None:
    _, _, course_id = _basics(uow)
    saved = uow.assignments.add(make_assignment(course_id))

    uow.assignments.delete(saved.id or 0)

    assert uow.assignments.get(saved.id or 0) is None


def test_assignment_with_submissions_cannot_be_deleted(uow: Uow) -> None:
    _, student_id, course_id = _basics(uow)
    assignment = uow.assignments.add(make_assignment(course_id))
    uow.submissions.add(make_submission(assignment.id or 0, student_id))

    with pytest.raises(ConflictError) as exc_info:
        uow.assignments.delete(assignment.id or 0)

    assert exc_info.value.code == "ASSIGNMENT_HAS_SUBMISSIONS"


def test_test_case_crud(uow: Uow) -> None:
    _, _, course_id = _basics(uow)
    assignment = uow.assignments.add(make_assignment(course_id, test_cases=[]))
    case = uow.assignments.add_test_case(assignment.id or 0, make_test_case("새 케이스", 5))
    case.name = "이름 변경"
    case.is_hidden = True

    uow.assignments.update_test_case(case)
    loaded = uow.assignments.get(assignment.id or 0)
    assert loaded is not None
    assert [(c.name, c.is_hidden) for c in loaded.test_cases] == [("이름 변경", True)]

    uow.assignments.delete_test_case(case.id or 0)
    reloaded = uow.assignments.get(assignment.id or 0)
    assert reloaded is not None
    assert reloaded.test_cases == []


def test_missing_assignment_operations_raise_not_found(uow: Uow) -> None:
    with pytest.raises(NotFoundError):
        uow.assignments.delete(9999)
    with pytest.raises(NotFoundError):
        uow.assignments.delete_test_case(9999)


# ───────── 제출 ─────────


def test_submission_add_get_and_attempt_numbers(uow: Uow) -> None:
    _, student_id, course_id = _basics(uow)
    assignment = uow.assignments.add(make_assignment(course_id))
    assignment_id = assignment.id or 0

    assert uow.submissions.next_attempt_no(assignment_id, student_id) == 1
    first = uow.submissions.add(make_submission(assignment_id, student_id, attempt_no=1))
    assert uow.submissions.next_attempt_no(assignment_id, student_id) == 2

    loaded = uow.submissions.get(first.id or 0)
    assert loaded is not None
    assert (loaded.status, loaded.attempt_no, loaded.submitted_at) == (
        SubmissionStatus.QUEUED,
        1,
        NOW,
    )
    assert loaded.test_results == []


def test_duplicate_attempt_number_raises_conflict(uow: Uow) -> None:
    _, student_id, course_id = _basics(uow)
    assignment = uow.assignments.add(make_assignment(course_id))
    uow.submissions.add(make_submission(assignment.id or 0, student_id, attempt_no=1))

    with pytest.raises(ConflictError):
        uow.submissions.add(make_submission(assignment.id or 0, student_id, attempt_no=1))


def test_submission_lists(uow: Uow) -> None:
    _, student_id, course_id = _basics(uow)
    a1 = uow.assignments.add(make_assignment(course_id, title="A1")).id or 0
    a2 = uow.assignments.add(make_assignment(course_id, title="A2")).id or 0
    uow.submissions.add(make_submission(a1, student_id, 1))
    uow.submissions.add(make_submission(a1, student_id, 2))
    uow.submissions.add(make_submission(a2, student_id, 1))

    assert len(uow.submissions.list_by_student(student_id)) == 3
    by_assignment = uow.submissions.list_by_student(student_id, a1)
    assert [s.attempt_no for s in by_assignment] == [2, 1]  # 최신순
    assert len(uow.submissions.list_for_assignment(a1)) == 2


def test_claim_returns_oldest_queued_first_and_marks_running(uow: Uow) -> None:
    _, student_id, course_id = _basics(uow)
    assignment_id = uow.assignments.add(make_assignment(course_id)).id or 0
    newer = uow.submissions.add(
        make_submission(assignment_id, student_id, 1, submitted_at=NOW + timedelta(minutes=5))
    )
    older = uow.submissions.add(make_submission(assignment_id, student_id, 2, submitted_at=NOW))

    claimed = uow.submissions.claim_next_queued(NOW + timedelta(hours=1))

    assert claimed is not None
    assert claimed.id == older.id
    assert claimed.status == SubmissionStatus.RUNNING
    assert claimed.started_at == NOW + timedelta(hours=1)
    second = uow.submissions.claim_next_queued(NOW)
    assert second is not None
    assert second.id == newer.id
    assert uow.submissions.claim_next_queued(NOW) is None


def test_claim_ignores_non_queued_submissions(uow: Uow) -> None:
    _, student_id, course_id = _basics(uow)
    assignment_id = uow.assignments.add(make_assignment(course_id)).id or 0
    uow.submissions.add(
        make_submission(assignment_id, student_id, 1, status=SubmissionStatus.GRADED)
    )

    assert uow.submissions.claim_next_queued(NOW) is None


def test_concurrent_claims_never_return_the_same_submission(
    uow: Uow, session_factory: sessionmaker[Session]
) -> None:
    """여러 워커가 동시에 가져가도 제출 하나는 한 번만 선점됩니다. (QA-04, NFR-11)"""
    _, student_id, course_id = _basics(uow)
    assignment_id = uow.assignments.add(make_assignment(course_id)).id or 0
    expected_ids = {
        uow.submissions.add(make_submission(assignment_id, student_id, attempt_no=n)).id or 0
        for n in range(1, 9)
    }
    uow.commit()

    claimed: list[int] = []
    errors: list[BaseException] = []
    lock = threading.Lock()

    def worker() -> None:
        try:
            while True:
                with SqlAlchemyUnitOfWork(session_factory) as worker_uow:
                    submission = worker_uow.submissions.claim_next_queued(NOW)
                    worker_uow.commit()
                if submission is None:
                    return
                with lock:
                    claimed.append(submission.id or 0)
        except BaseException as exc:
            errors.append(exc)

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert errors == []
    assert sorted(claimed) == sorted(expected_ids)  # 중복 없이 전부 한 번씩


def test_requeue_stale_only_returns_old_running_submissions(uow: Uow) -> None:
    _, student_id, course_id = _basics(uow)
    assignment_id = uow.assignments.add(make_assignment(course_id)).id or 0
    old = uow.submissions.add(make_submission(assignment_id, student_id, 1))
    recent = uow.submissions.add(make_submission(assignment_id, student_id, 2))
    for submission, started_at in ((old, NOW), (recent, NOW + timedelta(minutes=9))):
        submission.start(started_at)
        uow.submissions.save(submission)

    count = uow.submissions.requeue_stale(started_before=NOW + timedelta(minutes=5))

    assert count == 1
    reloaded_old = uow.submissions.get(old.id or 0)
    reloaded_recent = uow.submissions.get(recent.id or 0)
    assert reloaded_old is not None
    assert reloaded_recent is not None
    assert (reloaded_old.status, reloaded_old.started_at) == (SubmissionStatus.QUEUED, None)
    assert reloaded_recent.status == SubmissionStatus.RUNNING


def test_save_updates_status_and_score(uow: Uow) -> None:
    _, student_id, course_id = _basics(uow)
    assignment_id = uow.assignments.add(make_assignment(course_id)).id or 0
    submission = uow.submissions.add(make_submission(assignment_id, student_id))
    submission.start(NOW)
    submission.mark_graded(70.5)

    uow.submissions.save(submission)
    loaded = uow.submissions.get(submission.id or 0)

    assert loaded is not None
    assert (loaded.status, loaded.score) == (SubmissionStatus.GRADED, 70.5)


def test_replace_results_overwrites_previous_results(uow: Uow) -> None:
    _, student_id, course_id = _basics(uow)
    assignment = uow.assignments.add(
        make_assignment(course_id, test_cases=[make_test_case("a"), make_test_case("b")])
    )
    case_ids = [c.id or 0 for c in assignment.test_cases]
    submission_id = uow.submissions.add(make_submission(assignment.id or 0, student_id)).id or 0

    def results(verdict: Verdict) -> list[TestResult]:
        return [
            TestResult(
                None, None, case_id, verdict, "out", None, 12, 10.0 if verdict is Verdict.AC else 0
            )
            for case_id in case_ids
        ]

    uow.submissions.replace_results(submission_id, results(Verdict.WA))
    uow.submissions.replace_results(submission_id, results(Verdict.AC))
    loaded = uow.submissions.get(submission_id)

    assert loaded is not None
    assert [r.verdict for r in loaded.test_results] == [Verdict.AC, Verdict.AC]
    assert all(r.passed() for r in loaded.test_results)


# ───────── 피드백·검토 ─────────


def _feedback(
    submission_id: int, version: int = 1, status: FeedbackStatus = FeedbackStatus.PENDING
) -> Feedback:
    return Feedback(
        id=None,
        submission_id=submission_id,
        version=version,
        content={"root_cause": "원인", "hints": ["h1", "h2", "h3"]},
        status=status,
        model="fake-model",
        confidence=0.8,
        verification={"evidence_match": True},
    )


def test_feedback_versions_and_latest(uow: Uow) -> None:
    _, student_id, course_id = _basics(uow)
    submission_id = _submission_id(uow, student_id, course_id)
    uow.feedbacks.add(_feedback(submission_id, 1))
    second = uow.feedbacks.add(_feedback(submission_id, 2))

    latest = uow.feedbacks.latest_for_submission(submission_id)

    assert latest is not None
    assert latest.id == second.id
    assert [f.version for f in uow.feedbacks.list_by_submission(submission_id)] == [1, 2]
    assert latest.content["hints"] == ["h1", "h2", "h3"]
    assert latest.verification == {"evidence_match": True}


def test_feedback_duplicate_version_raises_conflict(uow: Uow) -> None:
    _, student_id, course_id = _basics(uow)
    submission_id = _submission_id(uow, student_id, course_id)
    uow.feedbacks.add(_feedback(submission_id, 1))

    with pytest.raises(ConflictError):
        uow.feedbacks.add(_feedback(submission_id, 1))


def test_feedback_save_and_list_by_status(uow: Uow) -> None:
    _, student_id, course_id = _basics(uow)
    submission_id = _submission_id(uow, student_id, course_id)
    feedback = uow.feedbacks.add(_feedback(submission_id))
    feedback.status = FeedbackStatus.NEEDS_REVIEW
    feedback.published_at = NOW

    uow.feedbacks.save(feedback)

    queue = uow.feedbacks.list_by_status(FeedbackStatus.NEEDS_REVIEW)
    assert [f.id for f in queue] == [feedback.id]
    assert queue[0].published_at == NOW
    assert uow.feedbacks.list_by_status(FeedbackStatus.PENDING) == []


def test_review_is_saved_and_applied_to_feedback(uow: Uow) -> None:
    instructor_id, student_id, course_id = _basics(uow)
    submission_id = _submission_id(uow, student_id, course_id)
    feedback = uow.feedbacks.add(_feedback(submission_id, status=FeedbackStatus.NEEDS_REVIEW))
    review = Review(
        id=None,
        feedback_id=feedback.id or 0,
        reviewer_id=instructor_id,
        decision=ReviewDecision.EDIT_APPROVE,
        reviewed_at=NOW,
        edited_content={"root_cause": "수정된 원인", "hints": ["x"]},
        comment="표현을 다듬었습니다.",
    )

    review.apply_to(feedback)
    uow.reviews.add(review)
    uow.feedbacks.save(feedback)

    saved_reviews = uow.reviews.list_by_feedback(feedback.id or 0)
    assert [(r.decision, r.comment) for r in saved_reviews] == [
        (ReviewDecision.EDIT_APPROVE, "표현을 다듬었습니다.")
    ]
    reloaded = uow.feedbacks.get(feedback.id or 0)
    assert reloaded is not None
    assert reloaded.status == FeedbackStatus.APPROVED
    assert reloaded.content["root_cause"] == "수정된 원인"


# ───────── 정확도 측정 ─────────


def test_evaluation_cases_runs_and_results(uow: Uow) -> None:
    _, student_id, course_id = _basics(uow)
    submission_id = _submission_id(uow, student_id, course_id)
    case = uow.evaluations.add_case(
        EvalCase(None, submission_id, ErrorType.WRONG_ANSWER, "덧셈 대신 뺄셈 사용", "a - b")
    )

    assert [c.id for c in uow.evaluations.list_cases()] == [case.id]
    found = uow.evaluations.get_case_by_submission(submission_id)
    assert found is not None
    assert found.expected_error_type == ErrorType.WRONG_ANSWER

    run = uow.evaluations.add_run(EvalRun(None, NOW, model="fake", prompt_version="v1"))
    run.diagnosis_accuracy = 0.85
    run.citation_accuracy = 0.97
    run.leak_rate = 0.01
    uow.evaluations.save_run(run)
    uow.evaluations.add_result(EvalResult(None, run.id or 0, case.id or 0, True, True, False))

    loaded = uow.evaluations.get_run(run.id or 0)
    assert loaded is not None
    assert (loaded.diagnosis_accuracy, loaded.citation_accuracy, loaded.leak_rate) == (
        0.85,
        0.97,
        0.01,
    )
    results = uow.evaluations.list_results(run.id or 0)
    assert [(r.diagnosis_correct, r.leaked) for r in results] == [(True, False)]
    assert [r.id for r in uow.evaluations.list_runs()] == [run.id]


def test_submission_can_be_an_eval_case_only_once(uow: Uow) -> None:
    _, student_id, course_id = _basics(uow)
    submission_id = _submission_id(uow, student_id, course_id)
    uow.evaluations.add_case(EvalCase(None, submission_id, ErrorType.COMPILE_ERROR, "a", "b"))

    with pytest.raises(ConflictError):
        uow.evaluations.add_case(EvalCase(None, submission_id, ErrorType.WRONG_ANSWER, "c", "d"))


# ───────── UnitOfWork ─────────


def test_uncommitted_changes_are_rolled_back(session_factory: sessionmaker[Session]) -> None:
    with SqlAlchemyUnitOfWork(session_factory) as first:
        first.users.add(make_user("ghost"))
        # commit 하지 않고 종료

    with SqlAlchemyUnitOfWork(session_factory) as second:
        assert second.users.get_by_username("ghost") is None


def test_committed_changes_are_visible_to_other_units(
    session_factory: sessionmaker[Session],
) -> None:
    with SqlAlchemyUnitOfWork(session_factory) as first:
        first.users.add(make_user("kept"))
        first.commit()

    with SqlAlchemyUnitOfWork(session_factory) as second:
        assert second.users.get_by_username("kept") is not None


def test_exception_inside_block_rolls_back(session_factory: sessionmaker[Session]) -> None:
    with pytest.raises(RuntimeError), SqlAlchemyUnitOfWork(session_factory) as first:
        first.users.add(make_user("failed"))
        raise RuntimeError("처리 중 오류")

    with SqlAlchemyUnitOfWork(session_factory) as second:
        assert second.users.get_by_username("failed") is None


def test_unit_of_work_cannot_be_used_outside_with_block(
    session_factory: sessionmaker[Session],
) -> None:
    unit_of_work = SqlAlchemyUnitOfWork(session_factory)

    with pytest.raises(RuntimeError):
        unit_of_work.commit()
