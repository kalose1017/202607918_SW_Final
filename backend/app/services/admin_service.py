"""가상 사용자와 수강 관계 관리 (FR-03). 관리자만 사용합니다."""

from collections.abc import Callable

from app.domain.entities import User, build_user
from app.domain.enums import Role
from app.domain.errors import ValidationError
from app.domain.ports import Clock, PasswordHasher, UnitOfWork
from app.services.access import get_course_or_404


class AdminService:
    def __init__(
        self,
        uow_factory: Callable[[], UnitOfWork],
        hasher: PasswordHasher,
        clock: Clock,
    ) -> None:
        self._uow_factory = uow_factory
        self._hasher = hasher
        self._clock = clock

    def list_users(self, role: Role | None = None) -> list[User]:
        with self._uow_factory() as uow:
            return uow.users.list_by_role(role) if role else uow.users.list_all()

    def create_user(self, username: str, name: str, role: Role, password: str) -> User:
        """아이디가 이미 있으면 저장소가 ConflictError로 거부합니다."""
        user = build_user(
            id=None,
            username=username,
            password_hash=self._hasher.hash(password),
            name=name,
            role=role,
            created_at=self._clock.now(),
        )
        with self._uow_factory() as uow:
            uow.users.add(user)
            uow.commit()
        return user

    def list_enrolled_student_ids(self, course_id: int) -> list[int]:
        with self._uow_factory() as uow:
            get_course_or_404(uow, course_id)
            return uow.courses.list_student_ids(course_id)

    def enroll(self, course_id: int, user_id: int) -> None:
        """학생 계정만 수강 등록할 수 있습니다. 이미 수강 중이면 ConflictError입니다."""
        with self._uow_factory() as uow:
            get_course_or_404(uow, course_id)
            user = uow.users.get(user_id)
            if user is None:
                raise ValidationError("사용자를 찾을 수 없습니다.", code="USER_NOT_FOUND")
            if user.role != Role.STUDENT:
                raise ValidationError(
                    "학생 계정만 수강 등록할 수 있습니다.", code="ENROLL_STUDENT_ONLY"
                )
            uow.courses.enroll(course_id, user_id, self._clock.now())
            uow.commit()
