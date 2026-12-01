from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.entities import EvalCase, EvalResult, EvalRun
from app.domain.errors import ConflictError, NotFoundError
from app.infra.db import mappers
from app.infra.db.models import EvalCaseModel, EvalResultModel, EvalRunModel


class SqlEvaluationRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add_case(self, case: EvalCase) -> EvalCase:
        row = mappers.eval_case_to_model(case)
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError(
                "이미 평가 케이스로 등록된 제출이거나 제출 정보가 올바르지 않습니다.",
                code="EVAL_CASE_CONFLICT",
            ) from exc
        case.id = row.id
        return case

    def list_cases(self) -> list[EvalCase]:
        rows = self._session.scalars(select(EvalCaseModel).order_by(EvalCaseModel.id))
        return [mappers.eval_case_to_entity(row) for row in rows]

    def get_case_by_submission(self, submission_id: int) -> EvalCase | None:
        row = self._session.scalars(
            select(EvalCaseModel).where(EvalCaseModel.submission_id == submission_id)
        ).first()
        return mappers.eval_case_to_entity(row) if row else None

    def add_run(self, run: EvalRun) -> EvalRun:
        row = mappers.eval_run_to_model(run)
        self._session.add(row)
        self._session.flush()
        run.id = row.id
        return run

    def save_run(self, run: EvalRun) -> None:
        if run.id is None:
            raise NotFoundError("저장되지 않은 측정 실행입니다.")
        row = self._session.get(EvalRunModel, run.id)
        if row is None:
            raise NotFoundError("측정 실행을 찾을 수 없습니다.", code="EVAL_RUN_NOT_FOUND")
        row.model = run.model
        row.prompt_version = run.prompt_version
        row.diagnosis_accuracy = run.diagnosis_accuracy
        row.citation_accuracy = run.citation_accuracy
        row.leak_rate = run.leak_rate
        self._session.flush()

    def get_run(self, run_id: int) -> EvalRun | None:
        row = self._session.get(EvalRunModel, run_id)
        return mappers.eval_run_to_entity(row) if row else None

    def list_runs(self) -> list[EvalRun]:
        rows = self._session.scalars(select(EvalRunModel).order_by(EvalRunModel.id.desc()))
        return [mappers.eval_run_to_entity(row) for row in rows]

    def add_result(self, result: EvalResult) -> EvalResult:
        row = mappers.eval_result_to_model(result)
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError(
                "같은 측정 실행에 이미 등록된 케이스이거나 정보가 올바르지 않습니다.",
                code="EVAL_RESULT_CONFLICT",
            ) from exc
        result.id = row.id
        return result

    def list_results(self, run_id: int) -> list[EvalResult]:
        rows = self._session.scalars(
            select(EvalResultModel)
            .where(EvalResultModel.run_id == run_id)
            .order_by(EvalResultModel.id)
        )
        return [mappers.eval_result_to_entity(row) for row in rows]
