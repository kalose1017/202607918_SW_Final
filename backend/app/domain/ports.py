"""도메인 포트(인터페이스). 서비스는 이 인터페이스에만 의존하고, 구현은 infra 계층이 맡습니다."""

from datetime import datetime
from types import TracebackType
from typing import Protocol, Self

from app.domain.entities import (
    Assignment,
    Course,
    EvalCase,
    EvalResult,
    EvalRun,
    Feedback,
    Review,
    Submission,
    TestCase,
    TestResult,
    User,
)
from app.domain.enums import FeedbackStatus, Role


class UserRepository(Protocol):
    def add(self, user: User) -> User: ...

    def get(self, user_id: int) -> User | None: ...

    def get_by_username(self, username: str) -> User | None: ...

    def list_by_role(self, role: Role) -> list[User]: ...


class CourseRepository(Protocol):
    def add(self, course: Course) -> Course: ...

    def get(self, course_id: int) -> Course | None: ...

    def get_by_code(self, code: str) -> Course | None: ...

    def list_for_instructor(self, instructor_id: int) -> list[Course]: ...

    def enroll(self, course_id: int, user_id: int, enrolled_at: datetime) -> None: ...

    def is_enrolled(self, course_id: int, user_id: int) -> bool: ...

    def list_for_student(self, user_id: int) -> list[Course]: ...


class AssignmentRepository(Protocol):
    def add(self, assignment: Assignment) -> Assignment:
        """과제와 포함된 테스트케이스를 함께 저장합니다."""
        ...

    def get(self, assignment_id: int) -> Assignment | None:
        """테스트케이스를 포함해 조회합니다."""
        ...

    def list_for_course(self, course_id: int) -> list[Assignment]: ...

    def update(self, assignment: Assignment) -> None:
        """과제 자체의 속성을 수정합니다. 테스트케이스는 별도 메서드로 다룹니다."""
        ...

    def delete(self, assignment_id: int) -> None: ...

    def add_test_case(self, assignment_id: int, case: TestCase) -> TestCase: ...

    def update_test_case(self, case: TestCase) -> None: ...

    def delete_test_case(self, case_id: int) -> None: ...


class SubmissionRepository(Protocol):
    def add(self, submission: Submission) -> Submission: ...

    def get(self, submission_id: int) -> Submission | None:
        """채점 결과(test_results)를 포함해 조회합니다."""
        ...

    def list_by_student(
        self, student_id: int, assignment_id: int | None = None
    ) -> list[Submission]: ...

    def list_for_assignment(self, assignment_id: int) -> list[Submission]: ...

    def next_attempt_no(self, assignment_id: int, student_id: int) -> int:
        """해당 학생의 다음 제출 회차(1부터)를 반환합니다."""
        ...

    def claim_next_queued(self, now: datetime) -> Submission | None:
        """대기 중인 가장 오래된 제출 하나를 원자적으로 RUNNING으로 바꿔 반환합니다."""
        ...

    def requeue_stale(self, started_before: datetime) -> int:
        """오래 RUNNING인 제출을 QUEUED로 되돌리고 건수를 반환합니다."""
        ...

    def save(self, submission: Submission) -> None:
        """상태, 점수, 시작 시각을 저장합니다."""
        ...

    def replace_results(self, submission_id: int, results: list[TestResult]) -> None: ...


class FeedbackRepository(Protocol):
    def add(self, feedback: Feedback) -> Feedback: ...

    def get(self, feedback_id: int) -> Feedback | None: ...

    def list_by_submission(self, submission_id: int) -> list[Feedback]: ...

    def latest_for_submission(self, submission_id: int) -> Feedback | None: ...

    def list_by_status(self, status: FeedbackStatus) -> list[Feedback]: ...

    def save(self, feedback: Feedback) -> None: ...


class ReviewRepository(Protocol):
    def add(self, review: Review) -> Review: ...

    def list_by_feedback(self, feedback_id: int) -> list[Review]: ...


class EvaluationRepository(Protocol):
    def add_case(self, case: EvalCase) -> EvalCase: ...

    def list_cases(self) -> list[EvalCase]: ...

    def get_case_by_submission(self, submission_id: int) -> EvalCase | None: ...

    def add_run(self, run: EvalRun) -> EvalRun: ...

    def save_run(self, run: EvalRun) -> None: ...

    def get_run(self, run_id: int) -> EvalRun | None: ...

    def list_runs(self) -> list[EvalRun]: ...

    def add_result(self, result: EvalResult) -> EvalResult: ...

    def list_results(self, run_id: int) -> list[EvalResult]: ...


class UnitOfWork(Protocol):
    """트랜잭션 경계. 서비스의 유스케이스 하나가 UnitOfWork 하나를 사용합니다. (코딩 규칙 6.5)"""

    users: UserRepository
    courses: CourseRepository
    assignments: AssignmentRepository
    submissions: SubmissionRepository
    feedbacks: FeedbackRepository
    reviews: ReviewRepository
    evaluations: EvaluationRepository

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...
