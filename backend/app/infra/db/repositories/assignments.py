from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.entities import Assignment, TestCase
from app.domain.errors import ConflictError, NotFoundError
from app.infra.db import mappers
from app.infra.db.models import AssignmentModel, TestCaseModel


class SqlAssignmentRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, assignment: Assignment) -> Assignment:
        row = mappers.assignment_to_model(assignment)
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError(
                "과제 정보가 올바르지 않습니다.", code="ASSIGNMENT_CONFLICT"
            ) from exc
        assignment.id = row.id
        for case in assignment.test_cases:
            self.add_test_case(row.id, case)
        return assignment

    def get(self, assignment_id: int) -> Assignment | None:
        row = self._session.get(AssignmentModel, assignment_id)
        if row is None:
            return None
        return mappers.assignment_to_entity(row, self._load_test_cases(assignment_id))

    def list_for_course(self, course_id: int) -> list[Assignment]:
        rows = self._session.scalars(
            select(AssignmentModel)
            .where(AssignmentModel.course_id == course_id)
            .order_by(AssignmentModel.id)
        )
        return [mappers.assignment_to_entity(row, self._load_test_cases(row.id)) for row in rows]

    def update(self, assignment: Assignment) -> None:
        if assignment.id is None:
            raise NotFoundError("저장되지 않은 과제는 수정할 수 없습니다.")
        row = self._session.get(AssignmentModel, assignment.id)
        if row is None:
            raise NotFoundError("과제를 찾을 수 없습니다.", code="ASSIGNMENT_NOT_FOUND")
        mappers.apply_assignment_fields(row, assignment)
        self._session.flush()

    def delete(self, assignment_id: int) -> None:
        row = self._session.get(AssignmentModel, assignment_id)
        if row is None:
            raise NotFoundError("과제를 찾을 수 없습니다.", code="ASSIGNMENT_NOT_FOUND")
        try:
            self._session.delete(row)
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError(
                "제출이 있는 과제는 삭제할 수 없습니다.", code="ASSIGNMENT_HAS_SUBMISSIONS"
            ) from exc

    def add_test_case(self, assignment_id: int, case: TestCase) -> TestCase:
        row = mappers.test_case_to_model(case, assignment_id)
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError(
                "테스트케이스 정보가 올바르지 않습니다.", code="TEST_CASE_CONFLICT"
            ) from exc
        case.id = row.id
        case.assignment_id = assignment_id
        return case

    def update_test_case(self, case: TestCase) -> None:
        if case.id is None:
            raise NotFoundError("저장되지 않은 테스트케이스는 수정할 수 없습니다.")
        row = self._session.get(TestCaseModel, case.id)
        if row is None:
            raise NotFoundError("테스트케이스를 찾을 수 없습니다.", code="TEST_CASE_NOT_FOUND")
        row.name = case.name
        row.input_data = case.input_data
        row.expected_output = case.expected_output
        row.weight = case.weight
        row.is_hidden = case.is_hidden
        self._session.flush()

    def delete_test_case(self, case_id: int) -> None:
        row = self._session.get(TestCaseModel, case_id)
        if row is None:
            raise NotFoundError("테스트케이스를 찾을 수 없습니다.", code="TEST_CASE_NOT_FOUND")
        try:
            self._session.delete(row)
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError(
                "채점 결과가 있는 테스트케이스는 삭제할 수 없습니다.", code="TEST_CASE_IN_USE"
            ) from exc

    def _load_test_cases(self, assignment_id: int) -> list[TestCase]:
        rows = self._session.scalars(
            select(TestCaseModel)
            .where(TestCaseModel.assignment_id == assignment_id)
            .order_by(TestCaseModel.id)
        )
        return [mappers.test_case_to_entity(row) for row in rows]
