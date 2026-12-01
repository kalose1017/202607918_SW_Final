"""과목 라우터."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import CurrentUser, get_course_service
from app.api.schemas.common import AUTH_ERRORS
from app.api.schemas.users import CourseRead
from app.services.course_service import CourseService

router = APIRouter(prefix="/courses", tags=["courses"])


@router.get(
    "",
    summary="내 과목 목록 (학생: 수강, 교수: 담당, 관리자: 전체)",
    response_model=list[CourseRead],
    responses=AUTH_ERRORS,
)
def list_courses(
    user: CurrentUser, service: Annotated[CourseService, Depends(get_course_service)]
) -> list[CourseRead]:
    return [CourseRead.from_entity(c) for c in service.list_for_user(user)]
