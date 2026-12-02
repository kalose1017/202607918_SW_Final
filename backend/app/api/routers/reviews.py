"""교수 검토(FR-19, FR-21)와 과제 통계·성적 내보내기(FR-25, FR-26) 라우터."""

from typing import Annotated, Any
from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Response

from app.api.deps import InstructorUser, get_review_service, get_stats_service
from app.api.schemas.common import AUTH_ERRORS, ErrorResponse, Page, paginate
from app.api.schemas.reviews import (
    AssignmentStatsRead,
    ReviewCreate,
    ReviewDetailRead,
    ReviewQueueItemRead,
)
from app.services.review_service import ReviewService
from app.services.stats_service import StatsService

router = APIRouter(tags=["reviews"])

ReviewDep = Annotated[ReviewService, Depends(get_review_service)]
StatsDep = Annotated[StatsService, Depends(get_stats_service)]
NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorResponse, "description": "대상이 없거나 볼 수 없음"}
}


@router.get(
    "/reviews/queue",
    summary="AI 피드백 검토 대기 목록",
    response_model=Page[ReviewQueueItemRead],
    responses=AUTH_ERRORS,
)
def review_queue(
    user: InstructorUser,
    service: ReviewDep,
    assignment_id: Annotated[int | None, Query(gt=0)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[ReviewQueueItemRead]:
    items = [ReviewQueueItemRead.from_item(i) for i in service.queue(user, assignment_id)]
    return paginate(items, limit, offset)


@router.get(
    "/feedbacks/{feedback_id}",
    summary="검토 상세: 코드·채점 결과·AI 피드백·검증 결과·검토 이력",
    response_model=ReviewDetailRead,
    responses={**AUTH_ERRORS, **NOT_FOUND},
)
def read_feedback(feedback_id: int, user: InstructorUser, service: ReviewDep) -> ReviewDetailRead:
    return ReviewDetailRead.from_item(service.detail(user, feedback_id))


@router.post(
    "/feedbacks/{feedback_id}/review",
    summary="승인·수정 승인·반려",
    response_model=ReviewDetailRead,
    responses={
        **AUTH_ERRORS,
        **NOT_FOUND,
        400: {"model": ErrorResponse, "description": "수정 내용이 검사를 통과하지 못함"},
        409: {"model": ErrorResponse, "description": "이미 처리된 피드백"},
    },
)
def review_feedback(
    feedback_id: int, body: ReviewCreate, user: InstructorUser, service: ReviewDep
) -> ReviewDetailRead:
    edited = body.edited.model_dump(exclude_none=True, mode="json") if body.edited else None
    item = service.review(user, feedback_id, body.decision, edited, body.comment)
    return ReviewDetailRead.from_item(item)


@router.get(
    "/stats/assignments/{assignment_id}",
    summary="과제 통계(수강생 기준, 학생별 최고점)",
    response_model=AssignmentStatsRead,
    responses={**AUTH_ERRORS, **NOT_FOUND},
)
def assignment_stats(
    assignment_id: int, user: InstructorUser, service: StatsDep
) -> AssignmentStatsRead:
    return AssignmentStatsRead.from_stats(service.assignment_stats(user, assignment_id))


@router.get(
    "/stats/assignments/{assignment_id}/grades.csv",
    summary="성적 CSV 내려받기",
    response_class=Response,
    responses={
        **AUTH_ERRORS,
        **NOT_FOUND,
        200: {"content": {"text/csv": {}}, "description": "UTF-8(BOM) CSV"},
    },
)
def grades_csv(assignment_id: int, user: InstructorUser, service: StatsDep) -> Response:
    filename, content = service.grades_csv(user, assignment_id)
    return Response(
        content=content.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}"},
    )
