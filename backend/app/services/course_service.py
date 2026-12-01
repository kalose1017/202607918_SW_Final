"""과목 조회."""

from collections.abc import Callable

from app.domain.entities import Course, User
from app.domain.enums import Role
from app.domain.ports import UnitOfWork


class CourseService:
    def __init__(self, uow_factory: Callable[[], UnitOfWork]) -> None:
        self._uow_factory = uow_factory

    def list_for_user(self, user: User) -> list[Course]:
        """관리자는 전체, 교수는 담당 과목, 학생은 수강 과목을 돌려줍니다."""
        with self._uow_factory() as uow:
            if user.role == Role.ADMIN:
                return uow.courses.list_all()
            if user.id is None:
                return []
            if user.role == Role.INSTRUCTOR:
                return uow.courses.list_for_instructor(user.id)
            return uow.courses.list_for_student(user.id)
