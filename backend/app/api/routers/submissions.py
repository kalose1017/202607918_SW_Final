"""제출 라우터 (FR-07, FR-08). 제출은 202로 접수만 하고 채점은 워커가 합니다."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from app.api.deps import CurrentUser, get_submission_service
from app.api.schemas.common import AUTH_ERRORS, ErrorResponse, Page, paginate
from app.api.schemas.submissions import (
    SubmissionCreate,
    SubmissionDetailRead,
    SubmissionInstructorRead,
    SubmissionStudentRead,
    SubmissionSummaryRead,
)
from app.domain.enums import Role
from app.services.submission_service import SubmissionService

router = APIRouter(tags=["submissions"])

ServiceDep = Annotated[SubmissionService, Depends(get_submission_service)]
NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "대상이 없거나 볼 수 없음"}
}


@router.post(
    "/assignments/{assignment_id}/submissions",
    summary="코드 제출 (202 접수 후 비동기 채점)",
    response_model=SubmissionSummaryRead,
    status_code=202,
    responses={
        **AUTH_ERRORS,
        **NOT_FOUND,
        400: {"model": ErrorResponse, "description": "마감, 횟수 초과, 허용하지 않는 언어"},
        409: {"model": ErrorResponse, "description": "같은 회차 동시 제출"},
    },
)
def submit(
    assignment_id: int, body: SubmissionCreate, user: CurrentUser, service: ServiceDep
) -> SubmissionSummaryRead:
    view = service.submit(user, assignment_id, body.language, body.source_code)
    return SubmissionSummaryRead.from_view(view, show_student=False)


@router.get(
    "/submissions",
    summary="제출 이력 (학생: 본인, 교수: 담당 과목, 관리자: 전체)",
    response_model=Page[SubmissionSummaryRead],
    responses={**AUTH_ERRORS, **NOT_FOUND},
)
def list_submissions(
    user: CurrentUser,
    service: ServiceDep,
    assignment_id: Annotated[int | None, Query(gt=0)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[SubmissionSummaryRead]:
    show_student = user.role != Role.STUDENT
    views = service.list_for_user(user, assignment_id)
    items = [SubmissionSummaryRead.from_view(v, show_student) for v in views]
    return paginate(items, limit, offset)


@router.get(
    "/submissions/{submission_id}",
    summary="채점 상태와 결과 (학생에게 히든 테스트는 통과 여부만)",
    response_model=SubmissionDetailRead,
    responses={**AUTH_ERRORS, **NOT_FOUND},
)
def read_submission(
    submission_id: int, user: CurrentUser, service: ServiceDep
) -> SubmissionStudentRead | SubmissionInstructorRead:
    view = service.get_for_user(user, submission_id)
    if user.role == Role.STUDENT:
        return SubmissionStudentRead.from_view(view)
    return SubmissionInstructorRead.from_view(view)
