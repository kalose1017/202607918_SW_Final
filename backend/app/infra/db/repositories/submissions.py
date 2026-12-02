from datetime import datetime
from typing import Any, cast

from sqlalchemy import delete, func, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.entities import Submission, TestResult
from app.domain.enums import SubmissionStatus
from app.domain.errors import ConflictError, NotFoundError
from app.infra.db import mappers
from app.infra.db.models import SubmissionModel, TestResultModel


class SqlSubmissionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, submission: Submission) -> Submission:
        row = mappers.submission_to_model(submission)
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError(
                "제출 정보가 올바르지 않거나 이미 같은 회차의 제출이 있습니다.",
                code="SUBMISSION_CONFLICT",
            ) from exc
        submission.id = row.id
        return submission

    def get(self, submission_id: int) -> Submission | None:
        row = self._session.get(SubmissionModel, submission_id)
        if row is None:
            return None
        return mappers.submission_to_entity(row, self._load_results(submission_id))

    def list_by_student(
        self, student_id: int, assignment_id: int | None = None
    ) -> list[Submission]:
        stmt = select(SubmissionModel).where(SubmissionModel.student_id == student_id)
        if assignment_id is not None:
            stmt = stmt.where(SubmissionModel.assignment_id == assignment_id)
        rows = self._session.scalars(stmt.order_by(SubmissionModel.id.desc()))
        return [mappers.submission_to_entity(row) for row in rows]

    def list_for_assignment(self, assignment_id: int) -> list[Submission]:
        rows = self._session.scalars(
            select(SubmissionModel)
            .where(SubmissionModel.assignment_id == assignment_id)
            .order_by(SubmissionModel.id)
        )
        return [mappers.submission_to_entity(row) for row in rows]

    def next_attempt_no(self, assignment_id: int, student_id: int) -> int:
        current = self._session.scalar(
            select(func.max(SubmissionModel.attempt_no)).where(
                SubmissionModel.assignment_id == assignment_id,
                SubmissionModel.student_id == student_id,
            )
        )
        return (current or 0) + 1

    def claim_next_queued(self, now: datetime) -> Submission | None:
        """가장 오래된 QUEUED 제출을 한 문장으로 선점합니다(여러 워커가 동시에 호출해도 안전)."""
        oldest_queued = (
            select(SubmissionModel.id)
            .where(SubmissionModel.status == SubmissionStatus.QUEUED.value)
            .order_by(SubmissionModel.submitted_at, SubmissionModel.id)
            .limit(1)
            .scalar_subquery()
        )
        stmt = (
            update(SubmissionModel)
            .where(
                SubmissionModel.id == oldest_queued,
                SubmissionModel.status == SubmissionStatus.QUEUED.value,
            )
            .values(status=SubmissionStatus.RUNNING.value, started_at=now)
            .returning(SubmissionModel)
            .execution_options(synchronize_session=False)
        )
        row = self._session.execute(stmt).scalars().first()
        return mappers.submission_to_entity(row) if row else None

    def requeue_stale(self, started_before: datetime) -> int:
        stmt = (
            update(SubmissionModel)
            .where(
                SubmissionModel.status == SubmissionStatus.RUNNING.value,
                SubmissionModel.started_at < started_before,
            )
            .values(status=SubmissionStatus.QUEUED.value, started_at=None)
            .execution_options(synchronize_session=False)
        )
        result = cast(CursorResult[Any], self._session.execute(stmt))
        return result.rowcount

    def requeue_by_status(self, statuses: list[SubmissionStatus]) -> int:
        values = [status.value for status in statuses]
        target_ids = select(SubmissionModel.id).where(SubmissionModel.status.in_(values))
        self._session.execute(
            delete(TestResultModel).where(TestResultModel.submission_id.in_(target_ids))
        )
        stmt = (
            update(SubmissionModel)
            .where(SubmissionModel.status.in_(values))
            .values(status=SubmissionStatus.QUEUED.value, score=None, started_at=None)
            .execution_options(synchronize_session=False)
        )
        result = cast(CursorResult[Any], self._session.execute(stmt))
        return result.rowcount

    def save(self, submission: Submission) -> None:
        if submission.id is None:
            raise NotFoundError("저장되지 않은 제출입니다.")
        row = self._session.get(SubmissionModel, submission.id)
        if row is None:
            raise NotFoundError("제출을 찾을 수 없습니다.", code="SUBMISSION_NOT_FOUND")
        row.status = submission.status.value
        row.score = submission.score
        row.started_at = submission.started_at
        self._session.flush()

    def replace_results(self, submission_id: int, results: list[TestResult]) -> None:
        self._session.execute(
            delete(TestResultModel).where(TestResultModel.submission_id == submission_id)
        )
        for result in results:
            self._session.add(mappers.test_result_to_model(result, submission_id))
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError(
                "채점 결과 정보가 올바르지 않습니다.", code="TEST_RESULT_CONFLICT"
            ) from exc

    def results_for(self, submission_ids: list[int]) -> dict[int, list[TestResult]]:
        grouped: dict[int, list[TestResult]] = {sid: [] for sid in submission_ids}
        if not submission_ids:
            return grouped
        rows = self._session.scalars(
            select(TestResultModel)
            .where(TestResultModel.submission_id.in_(submission_ids))
            .order_by(TestResultModel.submission_id, TestResultModel.id)
        )
        for row in rows:
            grouped[row.submission_id].append(mappers.test_result_to_entity(row))
        return grouped

    def _load_results(self, submission_id: int) -> list[TestResult]:
        rows = self._session.scalars(
            select(TestResultModel)
            .where(TestResultModel.submission_id == submission_id)
            .order_by(TestResultModel.id)
        )
        return [mappers.test_result_to_entity(row) for row in rows]
