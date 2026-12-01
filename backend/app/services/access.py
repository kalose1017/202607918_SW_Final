"""자원 접근 규칙. 역할 확인은 API 의존성에서, 본인 자원 확인은 여기서 합니다. (코딩 규칙 5.3)"""

from app.domain.entities import Assignment, Course, User
from app.domain.enums import Role
from app.domain.errors import ForbiddenError, NotFoundError
from app.domain.ports import UnitOfWork


def can_view_course(uow: UnitOfWork, user: User, course: Course) -> bool:
    """관리자는 모든 과목, 교수는 담당 과목, 학생은 수강 과목을 볼 수 있습니다."""
    if user.role == Role.ADMIN:
        return True
    if user.role == Role.INSTRUCTOR:
        return course.instructor_id == user.id
    return (
        user.id is not None
        and course.id is not None
        and uow.courses.is_enrolled(course.id, user.id)
    )


def ensure_can_manage_course(user: User, course: Course) -> None:
    """과제를 만들고 고칠 수 있는지 확인합니다. 관리자와 담당 교수만 가능합니다."""
    if user.role == Role.ADMIN:
        return
    if user.role == Role.INSTRUCTOR and course.instructor_id == user.id:
        return
    raise ForbiddenError("이 과목의 과제를 관리할 권한이 없습니다.", code="COURSE_FORBIDDEN")


def get_course_or_404(uow: UnitOfWork, course_id: int) -> Course:
    course = uow.courses.get(course_id)
    if course is None:
        raise NotFoundError("과목을 찾을 수 없습니다.", code="COURSE_NOT_FOUND")
    return course


def get_visible_assignment(
    uow: UnitOfWork, user: User, assignment_id: int
) -> tuple[Assignment, Course]:
    """볼 수 없는 과제는 존재 여부도 드러내지 않도록 404로 응답합니다."""
    assignment = uow.assignments.get(assignment_id)
    if assignment is not None:
        course = uow.courses.get(assignment.course_id)
        if course is not None and can_view_course(uow, user, course):
            return assignment, course
    raise NotFoundError("과제를 찾을 수 없습니다.", code="ASSIGNMENT_NOT_FOUND")
