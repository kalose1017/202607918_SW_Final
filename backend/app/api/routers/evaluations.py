"""정확도 측정 라우터 (FR-22~24). 교수·관리자 전용."""

from typing import Annotated, Any

from fastapi import APIRouter, Depends
from pydantic import AwareDatetime, BaseModel

from app.api.deps import InstructorUser, get_evaluation_service
from app.api.schemas.common import AUTH_ERRORS, ErrorResponse
from app.services.evaluation_service import TARGETS, EvaluationService, RunSummary

router = APIRouter(prefix="/eval", tags=["evaluation"])

ServiceDep = Annotated[EvaluationService, Depends(get_evaluation_service)]
NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"model": ErrorResponse}}


class EvalRunRead(BaseModel):
    id: int
    started_at: AwareDatetime
    status: str  # running | finished
    model: str | None
    prompt_version: str | None
    total_cases: int
    done_cases: int
    diagnosis_accuracy: float | None
    citation_accuracy: float | None
    leak_rate: float | None
    meets_targets: bool | None

    @classmethod
    def from_summary(cls, summary: RunSummary) -> "EvalRunRead":
        run = summary.run
        meets = None
        if summary.finished:
            meets = (
                (run.diagnosis_accuracy or 0) >= TARGETS["diagnosis_accuracy"]
                and (run.citation_accuracy or 0) >= TARGETS["citation_accuracy"]
                and (run.leak_rate or 0) <= TARGETS["leak_rate"]
            )
        return cls(
            id=run.id or 0,
            started_at=run.started_at,
            status="finished" if summary.finished else "running",
            model=run.model,
            prompt_version=run.prompt_version,
            total_cases=summary.total_cases,
            done_cases=summary.done_cases,
            diagnosis_accuracy=run.diagnosis_accuracy,
            citation_accuracy=run.citation_accuracy,
            leak_rate=run.leak_rate,
            meets_targets=meets,
        )


class EvalCaseResultRead(BaseModel):
    case_id: int
    submission_id: int
    expected_error_type: str
    expected_root_cause: str
    diagnosis_correct: bool
    citation_valid: bool
    leaked: bool


class EvalRunDetailRead(EvalRunRead):
    by_error_type: dict[str, dict[str, int]]
    results: list[EvalCaseResultRead]


class EvalTargetsRead(BaseModel):
    diagnosis_accuracy: float
    citation_accuracy: float
    leak_rate: float


class ReviewStatsRead(BaseModel):
    reviewed: int
    approved: int
    edited: int
    rejected: int
    pending: int
    approval_rate: float | None
    edit_rate: float | None


class EvalOverviewRead(BaseModel):
    targets: EvalTargetsRead
    runs: list[EvalRunRead]
    review: ReviewStatsRead


@router.get(
    "/runs",
    summary="측정 실행 이력과 목표, 평가 세트 검토 통계",
    response_model=EvalOverviewRead,
    responses=AUTH_ERRORS,
)
def list_runs(user: InstructorUser, service: ServiceDep) -> EvalOverviewRead:
    stats = service.review_stats(user)
    reviewed = stats.reviewed or None
    return EvalOverviewRead(
        targets=EvalTargetsRead(**TARGETS),
        runs=[EvalRunRead.from_summary(s) for s in service.list_runs(user)],
        review=ReviewStatsRead(
            reviewed=stats.reviewed,
            approved=stats.approved,
            edited=stats.edited,
            rejected=stats.rejected,
            pending=stats.pending,
            approval_rate=round((stats.approved + stats.edited) / reviewed, 4)
            if reviewed
            else None,
            edit_rate=round(stats.edited / reviewed, 4) if reviewed else None,
        ),
    )


@router.post(
    "/runs",
    summary="정확도 측정 시작(워커가 비동기로 처리)",
    response_model=EvalRunRead,
    status_code=202,
    responses=AUTH_ERRORS,
)
def start_run(user: InstructorUser, service: ServiceDep) -> EvalRunRead:
    run = service.start(user)
    return EvalRunRead.from_summary(service.summary(user, run.id or 0))


@router.get(
    "/runs/{run_id}",
    summary="측정 실행 상세: 오류 유형별 결과와 케이스별 판정",
    response_model=EvalRunDetailRead,
    responses={**AUTH_ERRORS, **NOT_FOUND},
)
def read_run(run_id: int, user: InstructorUser, service: ServiceDep) -> EvalRunDetailRead:
    summary = service.summary(user, run_id)
    base = EvalRunRead.from_summary(summary).model_dump()
    return EvalRunDetailRead(
        **base,
        by_error_type=summary.by_error_type,
        results=[
            EvalCaseResultRead(
                case_id=case.id or 0,
                submission_id=case.submission_id,
                expected_error_type=case.expected_error_type.value,
                expected_root_cause=case.expected_root_cause,
                diagnosis_correct=result.diagnosis_correct,
                citation_valid=result.citation_valid,
                leaked=result.leaked,
            )
            for result, case in summary.results
        ],
    )
