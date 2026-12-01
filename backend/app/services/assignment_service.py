"""과제와 테스트케이스 관리 (FR-04, FR-05, FR-06)."""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from app.domain.entities import Assignment, Course, TestCase, User
from app.domain.enums import Language, ReviewMode, Role
from app.domain.errors import NotFoundError, ValidationError
from app.domain.ports import Clock, UnitOfWork
from app.services.access import (
    can_view_course,
    ensure_can_manage_course,
    get_course_or_404,
    get_visible_assignment,
)


@dataclass(frozen=True, slots=True)
class TestCaseInput:
    __test__ = False  # pytest가 테스트 클래스로 오인하지 않게 합니다.

    name: str
    input_data: str
    expected_output: str
    weight: int
    is_hidden: bool


@dataclass(frozen=True, slots=True)
class AssignmentInput:
    title: str
    description: str
    languages: list[Language]
    time_limit_ms: int
    memory_limit_mb: int
    max_attempts: int
    due_at: datetime | None
    review_mode: ReviewMode
    reference_solution: str | None


@dataclass(frozen=True, slots=True)
class AssignmentView:
    """화면에 필요한 과제 정보. attempts_used는 학생에게만 채웁니다."""

    assignment: Assignment
    course: Course
    is_open: bool
    attempts_used: int | None = None


def _to_test_case(data: TestCaseInput, case_id: int | None = None) -> TestCase:
    return TestCase(
        id=case_id,
        assignment_id=None,
        name=data.name,
        input_data=data.input_data,
        expected_output=data.expected_output,
        weight=data.weight,
        is_hidden=data.is_hidden,
    )


def _check_languages(languages: list[Language]) -> None:
    if not languages:
        raise ValidationError("허용 언어를 하나 이상 선택해 주세요.", code="LANGUAGES_REQUIRED")
    if len(set(languages)) != len(languages):
        raise ValidationError("허용 언어가 중복되었습니다.", code="LANGUAGES_DUPLICATED")


class AssignmentService:
    def __init__(self, uow_factory: Callable[[], UnitOfWork], clock: Clock) -> None:
        self._uow_factory = uow_factory
        self._clock = clock

    # ───────── 조회 ─────────

    def list_for_user(self, user: User, course_id: int | None = None) -> list[AssignmentView]:
        """볼 수 있는 과목의 과제를 과목·ID 순으로 돌려줍니다."""
        now = self._clock.now()
        with self._uow_factory() as uow:
            if course_id is not None:
                course = get_course_or_404(uow, course_id)
                if not can_view_course(uow, user, course):
                    raise NotFoundError("과목을 찾을 수 없습니다.", code="COURSE_NOT_FOUND")
                courses = [course]
            else:
                courses = self._visible_courses(uow, user)
            views: list[AssignmentView] = []
            for course in courses:
                for assignment in uow.assignments.list_for_course(course.id or 0):
                    views.append(self._view(uow, user, assignment, course, now))
            return views

    def get_for_user(self, user: User, assignment_id: int) -> AssignmentView:
        now = self._clock.now()
        with self._uow_factory() as uow:
            assignment, course = get_visible_assignment(uow, user, assignment_id)
            return self._view(uow, user, assignment, course, now)

    # ───────── 과제 관리 (교수·관리자) ─────────

    def create(
        self,
        user: User,
        course_id: int,
        data: AssignmentInput,
        test_cases: list[TestCaseInput],
    ) -> AssignmentView:
        _check_languages(data.languages)
        with self._uow_factory() as uow:
            course = get_course_or_404(uow, course_id)
            ensure_can_manage_course(user, course)
            assignment = Assignment(
                id=None,
                course_id=course_id,
                title=data.title,
                description=data.description,
                languages=list(data.languages),
                time_limit_ms=data.time_limit_ms,
                memory_limit_mb=data.memory_limit_mb,
                max_attempts=data.max_attempts,
                due_at=data.due_at,
                review_mode=data.review_mode,
                reference_solution=data.reference_solution,
                test_cases=[_to_test_case(case) for case in test_cases],
            )
            uow.assignments.add(assignment)
            uow.commit()
            return self._view(uow, user, assignment, course, self._clock.now())

    def update(self, user: User, assignment_id: int, data: AssignmentInput) -> AssignmentView:
        _check_languages(data.languages)
        with self._uow_factory() as uow:
            assignment, course = self._managed(uow, user, assignment_id)
            self._apply(assignment, data)
            uow.assignments.update(assignment)
            uow.commit()
            return self._view(uow, user, assignment, course, self._clock.now())

    def delete(self, user: User, assignment_id: int) -> None:
        """제출이 있는 과제는 저장소가 ConflictError로 거부합니다."""
        with self._uow_factory() as uow:
            self._managed(uow, user, assignment_id)
            uow.assignments.delete(assignment_id)
            uow.commit()

    # ───────── 테스트케이스 관리 ─────────

    def add_test_case(self, user: User, assignment_id: int, data: TestCaseInput) -> TestCase:
        with self._uow_factory() as uow:
            self._managed(uow, user, assignment_id)
            case = uow.assignments.add_test_case(assignment_id, _to_test_case(data))
            uow.commit()
            return case

    def update_test_case(
        self, user: User, assignment_id: int, case_id: int, data: TestCaseInput
    ) -> TestCase:
        with self._uow_factory() as uow:
            assignment, _ = self._managed(uow, user, assignment_id)
            self._require_case(assignment, case_id)
            case = _to_test_case(data, case_id)
            case.assignment_id = assignment_id
            uow.assignments.update_test_case(case)
            uow.commit()
            return case

    def delete_test_case(self, user: User, assignment_id: int, case_id: int) -> None:
        with self._uow_factory() as uow:
            assignment, _ = self._managed(uow, user, assignment_id)
            self._require_case(assignment, case_id)
            uow.assignments.delete_test_case(case_id)
            uow.commit()

    # ───────── 내부 도우미 ─────────

    @staticmethod
    def _apply(assignment: Assignment, data: AssignmentInput) -> None:
        assignment.title = data.title
        assignment.description = data.description
        assignment.languages = list(data.languages)
        assignment.time_limit_ms = data.time_limit_ms
        assignment.memory_limit_mb = data.memory_limit_mb
        assignment.max_attempts = data.max_attempts
        assignment.due_at = data.due_at
        assignment.review_mode = data.review_mode
        assignment.reference_solution = data.reference_solution

    @staticmethod
    def _visible_courses(uow: UnitOfWork, user: User) -> list[Course]:
        if user.role == Role.ADMIN:
            return uow.courses.list_all()
        if user.id is None:
            return []
        if user.role == Role.INSTRUCTOR:
            return uow.courses.list_for_instructor(user.id)
        return uow.courses.list_for_student(user.id)

    @staticmethod
    def _view(
        uow: UnitOfWork, user: User, assignment: Assignment, course: Course, now: datetime
    ) -> AssignmentView:
        attempts_used = None
        if user.role == Role.STUDENT and user.id is not None and assignment.id is not None:
            attempts_used = uow.submissions.next_attempt_no(assignment.id, user.id) - 1
        return AssignmentView(
            assignment=assignment,
            course=course,
            is_open=assignment.is_open(now),
            attempts_used=attempts_used,
        )

    @staticmethod
    def _managed(uow: UnitOfWork, user: User, assignment_id: int) -> tuple[Assignment, Course]:
        assignment, course = get_visible_assignment(uow, user, assignment_id)
        ensure_can_manage_course(user, course)
        return assignment, course

    @staticmethod
    def _require_case(assignment: Assignment, case_id: int) -> None:
        if all(case.id != case_id for case in assignment.test_cases):
            raise NotFoundError("테스트케이스를 찾을 수 없습니다.", code="TEST_CASE_NOT_FOUND")
