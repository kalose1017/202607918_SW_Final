"""과제·테스트케이스 관리와 접근 권한 (FR-02, FR-04, FR-05, FR-06)."""

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta

import pytest

from app.domain.enums import Language, ReviewMode
from app.domain.errors import ConflictError, ForbiddenError, NotFoundError, ValidationError
from app.domain.ports import UnitOfWork
from app.services.assignment_service import AssignmentInput, AssignmentService, TestCaseInput
from tests.factories import NOW, make_submission
from tests.fakes import FixedClock
from tests.world import World

NEW_ASSIGNMENT = AssignmentInput(
    title="팩토리얼",
    description="n!을 출력하세요.",
    languages=[Language.JAVA],
    time_limit_ms=1000,
    memory_limit_mb=128,
    max_attempts=3,
    due_at=NOW + timedelta(days=3),
    review_mode=ReviewMode.ALL,
    reference_solution="class Main {}",
)
NEW_CASE = TestCaseInput(
    name="공개 2", input_data="3\n", expected_output="6\n", weight=50, is_hidden=False
)


@pytest.fixture
def service(uow_factory: Callable[[], UnitOfWork], clock: FixedClock) -> AssignmentService:
    return AssignmentService(uow_factory, clock)


# ───────── 조회 범위


def test_list_student_sees_only_enrolled_course_with_attempt_count(
    service: AssignmentService, world: World, uow_factory: Callable[[], UnitOfWork]
) -> None:
    with uow_factory() as uow:
        uow.submissions.add(make_submission(world.assignment_id, world.student1.id or 0))
        uow.commit()

    views = service.list_for_user(world.student1)

    assert [v.assignment.id for v in views] == [world.assignment_id]
    assert views[0].attempts_used == 1
    assert views[0].is_open is True


def test_list_unenrolled_student_sees_nothing(service: AssignmentService, world: World) -> None:
    assert service.list_for_user(world.student2) == []


def test_list_instructor_sees_only_own_courses(service: AssignmentService, world: World) -> None:
    assert len(service.list_for_user(world.prof1)) == 1
    assert service.list_for_user(world.prof2) == []
    assert service.list_for_user(world.prof1)[0].attempts_used is None


def test_list_admin_sees_all_courses(service: AssignmentService, world: World) -> None:
    assert len(service.list_for_user(world.admin)) == 1


def test_list_by_course_not_visible_raises_not_found(
    service: AssignmentService, world: World
) -> None:
    with pytest.raises(NotFoundError):
        service.list_for_user(world.student1, course_id=world.course2_id)


def test_get_unenrolled_student_gets_not_found(service: AssignmentService, world: World) -> None:
    with pytest.raises(NotFoundError):
        service.get_for_user(world.student2, world.assignment_id)


def test_get_after_due_date_is_closed(
    service: AssignmentService, world: World, clock: FixedClock
) -> None:
    clock.advance(days=8)

    assert service.get_for_user(world.student1, world.assignment_id).is_open is False


# ───────── 과제 관리


def test_create_by_course_instructor_saves_assignment_and_cases(
    service: AssignmentService, world: World
) -> None:
    view = service.create(world.prof1, world.course1_id, NEW_ASSIGNMENT, [NEW_CASE])

    saved = service.get_for_user(world.prof1, view.assignment.id or 0).assignment
    assert saved.title == "팩토리얼"
    assert saved.review_mode == ReviewMode.ALL
    assert [c.name for c in saved.test_cases] == ["공개 2"]


def test_create_in_other_instructors_course_is_forbidden(
    service: AssignmentService, world: World
) -> None:
    with pytest.raises(ForbiddenError):
        service.create(world.prof2, world.course1_id, NEW_ASSIGNMENT, [])


def test_create_by_student_is_forbidden(service: AssignmentService, world: World) -> None:
    with pytest.raises(ForbiddenError):
        service.create(world.student1, world.course1_id, NEW_ASSIGNMENT, [])


def test_create_in_missing_course_raises_not_found(
    service: AssignmentService, world: World
) -> None:
    with pytest.raises(NotFoundError):
        service.create(world.admin, 9999, NEW_ASSIGNMENT, [])


def test_create_with_duplicated_languages_raises_validation_error(
    service: AssignmentService, world: World
) -> None:
    bad = replace(NEW_ASSIGNMENT, languages=[Language.C, Language.C])

    with pytest.raises(ValidationError):
        service.create(world.prof1, world.course1_id, bad, [])


def test_create_without_languages_raises_validation_error(
    service: AssignmentService, world: World
) -> None:
    with pytest.raises(ValidationError):
        service.create(world.prof1, world.course1_id, replace(NEW_ASSIGNMENT, languages=[]), [])


def test_update_changes_fields_and_keeps_test_cases(
    service: AssignmentService, world: World
) -> None:
    view = service.update(world.prof1, world.assignment_id, NEW_ASSIGNMENT)

    saved = service.get_for_user(world.prof1, world.assignment_id).assignment
    assert view.assignment.title == saved.title == "팩토리얼"
    assert saved.max_attempts == 3
    assert len(saved.test_cases) == 2


def test_update_by_other_instructor_reveals_nothing(
    service: AssignmentService, world: World
) -> None:
    # 담당이 아닌 교수에게는 과제가 보이지 않으므로 404입니다.
    with pytest.raises(NotFoundError):
        service.update(world.prof2, world.assignment_id, NEW_ASSIGNMENT)


def test_update_by_enrolled_student_is_forbidden(service: AssignmentService, world: World) -> None:
    with pytest.raises(ForbiddenError):
        service.update(world.student1, world.assignment_id, NEW_ASSIGNMENT)


def test_delete_without_submissions_removes_assignment(
    service: AssignmentService, world: World
) -> None:
    service.delete(world.prof1, world.assignment_id)

    with pytest.raises(NotFoundError):
        service.get_for_user(world.prof1, world.assignment_id)


def test_delete_with_submissions_raises_conflict(
    service: AssignmentService, world: World, uow_factory: Callable[[], UnitOfWork]
) -> None:
    with uow_factory() as uow:
        uow.submissions.add(make_submission(world.assignment_id, world.student1.id or 0))
        uow.commit()

    with pytest.raises(ConflictError):
        service.delete(world.prof1, world.assignment_id)


# ───────── 테스트케이스 관리


def test_add_update_delete_test_case(service: AssignmentService, world: World) -> None:
    added = service.add_test_case(world.prof1, world.assignment_id, NEW_CASE)
    service.update_test_case(
        world.prof1, world.assignment_id, added.id or 0, replace(NEW_CASE, weight=70)
    )
    cases = service.get_for_user(world.prof1, world.assignment_id).assignment.test_cases
    assert [c.weight for c in cases if c.id == added.id] == [70]

    service.delete_test_case(world.prof1, world.assignment_id, added.id or 0)

    cases = service.get_for_user(world.prof1, world.assignment_id).assignment.test_cases
    assert all(c.id != added.id for c in cases)


def test_update_test_case_of_other_assignment_raises_not_found(
    service: AssignmentService, world: World
) -> None:
    other = service.create(world.prof1, world.course1_id, NEW_ASSIGNMENT, [NEW_CASE])
    other_case_id = other.assignment.test_cases[0].id or 0

    with pytest.raises(NotFoundError):
        service.update_test_case(world.prof1, world.assignment_id, other_case_id, NEW_CASE)
    with pytest.raises(NotFoundError):
        service.delete_test_case(world.prof1, world.assignment_id, other_case_id)


def test_add_test_case_by_student_is_forbidden(service: AssignmentService, world: World) -> None:
    with pytest.raises(ForbiddenError):
        service.add_test_case(world.student1, world.assignment_id, NEW_CASE)
