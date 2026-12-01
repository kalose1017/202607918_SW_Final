"""코드 제출 규칙과 제출 조회 권한 (FR-02, FR-07, FR-08, FR-09)."""

from collections.abc import Callable

import pytest

from app.domain.enums import Language, SubmissionStatus
from app.domain.errors import ForbiddenError, NotFoundError, ValidationError
from app.domain.ports import UnitOfWork
from app.services.submission_service import MAX_SOURCE_LENGTH, SubmissionService
from tests.fakes import FixedClock
from tests.world import World

CODE = "public class Main { }"


@pytest.fixture
def service(uow_factory: Callable[[], UnitOfWork], clock: FixedClock) -> SubmissionService:
    return SubmissionService(uow_factory, clock)


def test_submit_queues_submission_with_increasing_attempt_no(
    service: SubmissionService, world: World
) -> None:
    first = service.submit(world.student1, world.assignment_id, Language.JAVA, CODE)
    second = service.submit(world.student1, world.assignment_id, Language.C, CODE)

    assert first.submission.status == SubmissionStatus.QUEUED
    assert [first.submission.attempt_no, second.submission.attempt_no] == [1, 2]


def test_submit_after_max_attempts_is_rejected(service: SubmissionService, world: World) -> None:
    for _ in range(5):
        service.submit(world.student1, world.assignment_id, Language.JAVA, CODE)

    with pytest.raises(ValidationError) as error:
        service.submit(world.student1, world.assignment_id, Language.JAVA, CODE)

    assert error.value.code == "ATTEMPTS_EXCEEDED"


def test_submit_after_due_date_is_rejected(
    service: SubmissionService, world: World, clock: FixedClock
) -> None:
    clock.advance(days=8)

    with pytest.raises(ValidationError) as error:
        service.submit(world.student1, world.assignment_id, Language.JAVA, CODE)

    assert error.value.code == "ASSIGNMENT_CLOSED"


def test_submit_disallowed_language_is_rejected(service: SubmissionService, world: World) -> None:
    with pytest.raises(ValidationError) as error:
        service.submit(world.student1, world.assignment_id, Language.CPP, CODE)

    assert error.value.code == "LANGUAGE_NOT_ALLOWED"


@pytest.mark.parametrize(
    ("source", "code"),
    [("   \n", "EMPTY_SOURCE"), ("x" * (MAX_SOURCE_LENGTH + 1), "SOURCE_TOO_LONG")],
)
def test_submit_invalid_source_is_rejected(
    service: SubmissionService, world: World, source: str, code: str
) -> None:
    with pytest.raises(ValidationError) as error:
        service.submit(world.student1, world.assignment_id, Language.JAVA, source)

    assert error.value.code == code


def test_submit_by_unenrolled_student_reveals_nothing(
    service: SubmissionService, world: World
) -> None:
    with pytest.raises(NotFoundError):
        service.submit(world.student2, world.assignment_id, Language.JAVA, CODE)


def test_submit_by_instructor_is_forbidden(service: SubmissionService, world: World) -> None:
    with pytest.raises(ForbiddenError):
        service.submit(world.prof1, world.assignment_id, Language.JAVA, CODE)


def test_student_lists_only_own_submissions_newest_first(
    service: SubmissionService, world: World, clock: FixedClock
) -> None:
    first = service.submit(world.student1, world.assignment_id, Language.JAVA, CODE)
    clock.advance(minutes=1)
    second = service.submit(world.student1, world.assignment_id, Language.JAVA, CODE)

    listed = service.list_for_user(world.student1)

    assert [v.submission.id for v in listed] == [second.submission.id, first.submission.id]
    assert service.list_for_user(world.student2) == []


def test_instructor_lists_course_submissions_with_student(
    service: SubmissionService, world: World
) -> None:
    service.submit(world.student1, world.assignment_id, Language.JAVA, CODE)

    own = service.list_for_user(world.prof1)
    by_assignment = service.list_for_user(world.prof1, world.assignment_id)

    assert len(own) == len(by_assignment) == 1
    assert own[0].student is not None and own[0].student.username == "student01"
    assert service.list_for_user(world.prof2) == []
    assert len(service.list_for_user(world.admin)) == 1


def test_other_instructor_cannot_list_by_assignment(
    service: SubmissionService, world: World
) -> None:
    with pytest.raises(NotFoundError):
        service.list_for_user(world.prof2, world.assignment_id)


def test_get_own_submission_and_others_are_hidden(
    service: SubmissionService, world: World, uow_factory: Callable[[], UnitOfWork]
) -> None:
    view = service.submit(world.student1, world.assignment_id, Language.JAVA, CODE)
    submission_id = view.submission.id or 0

    assert service.get_for_user(world.student1, submission_id).submission.id == submission_id
    assert service.get_for_user(world.prof1, submission_id).student is not None
    for outsider in (world.student2, world.prof2):
        with pytest.raises(NotFoundError):
            service.get_for_user(outsider, submission_id)
    with pytest.raises(NotFoundError):
        service.get_for_user(world.student1, 9999)
