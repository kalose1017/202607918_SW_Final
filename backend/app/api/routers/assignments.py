"""과제·테스트케이스 라우터 (FR-04, FR-05, FR-06).

권한: 조회는 로그인한 모든 사용자(볼 수 있는 과목만), 관리는 교수·관리자(담당 과목만).
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import CurrentUser, InstructorUser, get_assignment_service
from app.api.schemas.assignments import (
    AssignmentCreate,
    AssignmentDetailRead,
    AssignmentInstructorRead,
    AssignmentStudentRead,
    AssignmentSummaryRead,
    AssignmentUpdate,
    TestCaseCreate,
    TestCaseRead,
    TestCaseUpdate,
)
from app.api.schemas.common import AUTH_ERRORS, ErrorResponse, Page, paginate
from app.domain.enums import Role
from app.services.assignment_service import AssignmentService, AssignmentView

router = APIRouter(prefix="/assignments", tags=["assignments"])

ServiceDep = Annotated[AssignmentService, Depends(get_assignment_service)]
NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "대상이 없거나 볼 수 없음"}
}
WRITE_ERRORS = {**AUTH_ERRORS, **NOT_FOUND, 400: {"model": ErrorResponse}}


def _detail(view: AssignmentView, role: Role) -> AssignmentStudentRead | AssignmentInstructorRead:
    """학생에게는 학생용 스키마만 돌려줍니다."""
    if role == Role.STUDENT:
        return AssignmentStudentRead.from_view(view)
    return AssignmentInstructorRead.from_view(view)


@router.get(
    "",
    summary="과제 목록",
    response_model=Page[AssignmentSummaryRead],
    responses={**AUTH_ERRORS, **NOT_FOUND},
)
def list_assignments(
    user: CurrentUser,
    service: ServiceDep,
    course_id: Annotated[int | None, Query(gt=0, description="과목으로 거르기")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[AssignmentSummaryRead]:
    views = service.list_for_user(user, course_id)
    return paginate([AssignmentSummaryRead.from_view(v) for v in views], limit, offset)


@router.get(
    "/{assignment_id}",
    summary="과제 상세 (학생은 공개 테스트케이스만)",
    response_model=AssignmentDetailRead,
    responses={**AUTH_ERRORS, **NOT_FOUND},
)
def read_assignment(
    assignment_id: int, user: CurrentUser, service: ServiceDep
) -> AssignmentStudentRead | AssignmentInstructorRead:
    return _detail(service.get_for_user(user, assignment_id), user.role)


@router.post(
    "",
    summary="과제 생성",
    response_model=AssignmentInstructorRead,
    status_code=201,
    responses=WRITE_ERRORS,
)
def create_assignment(
    body: AssignmentCreate, user: InstructorUser, service: ServiceDep
) -> AssignmentInstructorRead:
    view = service.create(
        user, body.course_id, body.to_input(), [case.to_input() for case in body.test_cases]
    )
    return AssignmentInstructorRead.from_view(view)


@router.put(
    "/{assignment_id}",
    summary="과제 수정",
    response_model=AssignmentInstructorRead,
    responses=WRITE_ERRORS,
)
def update_assignment(
    assignment_id: int, body: AssignmentUpdate, user: InstructorUser, service: ServiceDep
) -> AssignmentInstructorRead:
    return AssignmentInstructorRead.from_view(service.update(user, assignment_id, body.to_input()))


@router.delete(
    "/{assignment_id}",
    summary="과제 삭제 (제출이 있으면 409)",
    status_code=204,
    response_class=Response,
    responses={**WRITE_ERRORS, 409: {"model": ErrorResponse}},
)
def delete_assignment(assignment_id: int, user: InstructorUser, service: ServiceDep) -> Response:
    service.delete(user, assignment_id)
    return Response(status_code=204)


@router.post(
    "/{assignment_id}/testcases",
    summary="테스트케이스 추가",
    response_model=TestCaseRead,
    status_code=201,
    responses=WRITE_ERRORS,
)
def create_test_case(
    assignment_id: int, body: TestCaseCreate, user: InstructorUser, service: ServiceDep
) -> TestCaseRead:
    return TestCaseRead.from_entity(service.add_test_case(user, assignment_id, body.to_input()))


@router.put(
    "/{assignment_id}/testcases/{case_id}",
    summary="테스트케이스 수정",
    response_model=TestCaseRead,
    responses=WRITE_ERRORS,
)
def update_test_case(
    assignment_id: int,
    case_id: int,
    body: TestCaseUpdate,
    user: InstructorUser,
    service: ServiceDep,
) -> TestCaseRead:
    case = service.update_test_case(user, assignment_id, case_id, body.to_input())
    return TestCaseRead.from_entity(case)


@router.delete(
    "/{assignment_id}/testcases/{case_id}",
    summary="테스트케이스 삭제 (채점 결과가 있으면 409)",
    status_code=204,
    response_class=Response,
    responses={**WRITE_ERRORS, 409: {"model": ErrorResponse}},
)
def delete_test_case(
    assignment_id: int, case_id: int, user: InstructorUser, service: ServiceDep
) -> Response:
    service.delete_test_case(user, assignment_id, case_id)
    return Response(status_code=204)
