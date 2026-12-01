"""사용자·수강 관리(FR-03)와 과목 조회."""

from collections.abc import Callable

import pytest

from app.domain.entities import Instructor
from app.domain.enums import Role
from app.domain.errors import ConflictError, NotFoundError, ValidationError
from app.domain.ports import UnitOfWork
from app.services.admin_service import AdminService
from app.services.course_service import CourseService
from tests.fakes import FakeHasher, FixedClock
from tests.world import World


@pytest.fixture
def admin(
    uow_factory: Callable[[], UnitOfWork], hasher: FakeHasher, clock: FixedClock
) -> AdminService:
    return AdminService(uow_factory, hasher, clock)


@pytest.fixture
def courses(uow_factory: Callable[[], UnitOfWork]) -> CourseService:
    return CourseService(uow_factory)


def test_create_user_stores_hash_not_plain_password(admin: AdminService, world: World) -> None:
    user = admin.create_user("prof03", "가상 교수 03", Role.INSTRUCTOR, "new-password-1")

    assert isinstance(user, Instructor)
    assert user.password_hash != "new-password-1"
    assert [u.username for u in admin.list_users(Role.INSTRUCTOR)][-1] == "prof03"


def test_create_user_duplicated_username_raises_conflict(admin: AdminService, world: World) -> None:
    with pytest.raises(ConflictError):
        admin.create_user("student01", "중복", Role.STUDENT, "new-password-1")


def test_list_users_without_role_returns_everyone(admin: AdminService, world: World) -> None:
    assert len(admin.list_users()) == 5


def test_enroll_student_then_listed(admin: AdminService, world: World) -> None:
    admin.enroll(world.course2_id, world.student2.id or 0)

    assert admin.list_enrolled_student_ids(world.course2_id) == [world.student2.id]


def test_enroll_twice_raises_conflict(admin: AdminService, world: World) -> None:
    with pytest.raises(ConflictError):
        admin.enroll(world.course1_id, world.student1.id or 0)


def test_enroll_instructor_raises_validation_error(admin: AdminService, world: World) -> None:
    with pytest.raises(ValidationError):
        admin.enroll(world.course1_id, world.prof2.id or 0)


def test_enroll_unknown_user_or_course(admin: AdminService, world: World) -> None:
    with pytest.raises(ValidationError):
        admin.enroll(world.course1_id, 9999)
    with pytest.raises(NotFoundError):
        admin.enroll(9999, world.student2.id or 0)


def test_courses_listed_by_role(courses: CourseService, world: World) -> None:
    assert [c.code for c in courses.list_for_user(world.admin)] == ["CS101", "CS102"]
    assert [c.code for c in courses.list_for_user(world.prof2)] == ["CS102"]
    assert [c.code for c in courses.list_for_user(world.student1)] == ["CS101"]
    assert courses.list_for_user(world.student2) == []
