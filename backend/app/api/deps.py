"""FastAPI 의존성: 서비스 조립, 현재 사용자, 역할 확인. (코딩 규칙 5.3)"""

from collections.abc import Callable
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.bootstrap import Container
from app.domain.entities import User
from app.domain.enums import Role
from app.domain.errors import ForbiddenError, UnauthorizedError
from app.services.admin_service import AdminService
from app.services.assignment_service import AssignmentService
from app.services.auth_service import AuthService
from app.services.course_service import CourseService
from app.services.evaluation_service import EvaluationService
from app.services.review_service import ReviewService
from app.services.stats_service import StatsService
from app.services.submission_service import SubmissionService

_bearer = HTTPBearer(auto_error=False, description="로그인으로 받은 JWT")


def get_container(request: Request) -> Container:
    container: Container = request.app.state.container
    return container


ContainerDep = Annotated[Container, Depends(get_container)]


def get_auth_service(container: ContainerDep) -> AuthService:
    return container.auth_service()


def get_course_service(container: ContainerDep) -> CourseService:
    return container.course_service()


def get_assignment_service(container: ContainerDep) -> AssignmentService:
    return container.assignment_service()


def get_admin_service(container: ContainerDep) -> AdminService:
    return container.admin_service()


def get_submission_service(container: ContainerDep) -> SubmissionService:
    return container.submission_service()


def get_review_service(container: ContainerDep) -> ReviewService:
    return container.review_service()


def get_stats_service(container: ContainerDep) -> StatsService:
    return container.stats_service()


def get_evaluation_service(container: ContainerDep) -> EvaluationService:
    return container.evaluation_service()


def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
    auth: Annotated[AuthService, Depends(get_auth_service)],
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("로그인이 필요합니다.", code="NOT_AUTHENTICATED")
    return auth.authenticate(credentials.credentials)


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*roles: Role) -> Callable[[User], User]:
    """지정한 역할만 통과시키는 의존성을 만듭니다."""

    def checker(user: CurrentUser) -> User:
        if user.role not in roles:
            raise ForbiddenError("이 기능을 사용할 권한이 없습니다.", code="ROLE_FORBIDDEN")
        return user

    return checker


InstructorUser = Annotated[User, Depends(require_role(Role.INSTRUCTOR, Role.ADMIN))]
AdminUser = Annotated[User, Depends(require_role(Role.ADMIN))]
