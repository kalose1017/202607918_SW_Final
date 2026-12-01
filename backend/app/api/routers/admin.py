"""관리자 라우터 (FR-03): 가상 사용자와 수강 관계 관리."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import AdminUser, get_admin_service
from app.api.schemas.common import AUTH_ERRORS, ErrorResponse, Page, paginate
from app.api.schemas.users import AdminUserRead, EnrollmentCreate, EnrollmentListRead, UserCreate
from app.domain.enums import Role
from app.services.admin_service import AdminService

router = APIRouter(prefix="/admin", tags=["admin"])

ServiceDep = Annotated[AdminService, Depends(get_admin_service)]


@router.get(
    "/users",
    summary="사용자 목록",
    response_model=Page[AdminUserRead],
    responses=AUTH_ERRORS,
)
def list_users(
    _: AdminUser,
    service: ServiceDep,
    role: Role | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[AdminUserRead]:
    users = [AdminUserRead.from_entity(u) for u in service.list_users(role)]
    return paginate(users, limit, offset)


@router.post(
    "/users",
    summary="가상 사용자 추가",
    response_model=AdminUserRead,
    status_code=201,
    responses={**AUTH_ERRORS, 409: {"model": ErrorResponse, "description": "아이디 중복"}},
)
def create_user(body: UserCreate, _: AdminUser, service: ServiceDep) -> AdminUserRead:
    user = service.create_user(body.username, body.name, body.role, body.password)
    return AdminUserRead.from_entity(user)


@router.get(
    "/courses/{course_id}/enrollments",
    summary="수강생 ID 목록",
    response_model=EnrollmentListRead,
    responses={**AUTH_ERRORS, 404: {"model": ErrorResponse}},
)
def list_enrollments(course_id: int, _: AdminUser, service: ServiceDep) -> EnrollmentListRead:
    return EnrollmentListRead(
        course_id=course_id, student_ids=service.list_enrolled_student_ids(course_id)
    )


@router.post(
    "/courses/{course_id}/enrollments",
    summary="수강 등록",
    status_code=204,
    response_class=Response,
    responses={
        **AUTH_ERRORS,
        400: {"model": ErrorResponse},
        404: {"model": ErrorResponse},
        409: {"model": ErrorResponse, "description": "이미 수강 중"},
    },
)
def enroll(course_id: int, body: EnrollmentCreate, _: AdminUser, service: ServiceDep) -> Response:
    service.enroll(course_id, body.user_id)
    return Response(status_code=204)
