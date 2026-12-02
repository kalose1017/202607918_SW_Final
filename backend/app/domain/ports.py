"""도메인 포트(인터페이스). 서비스는 이 인터페이스에만 의존하고, 구현은 infra 계층이 맡습니다."""

from dataclasses import dataclass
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
from app.domain.enums import FeedbackStatus, Language, Role, SubmissionStatus, Verdict
from app.domain.feedback import FeedbackContext, GeneratedFeedback


class UserRepository(Protocol):
    def add(self, user: User) -> User: ...

    def get(self, user_id: int) -> User | None: ...

    def get_by_username(self, username: str) -> User | None: ...

    def list_by_role(self, role: Role) -> list[User]: ...

    def list_all(self) -> list[User]: ...


class CourseRepository(Protocol):
    def add(self, course: Course) -> Course: ...

    def get(self, course_id: int) -> Course | None: ...

    def get_by_code(self, code: str) -> Course | None: ...

    def list_for_instructor(self, instructor_id: int) -> list[Course]: ...

    def enroll(self, course_id: int, user_id: int, enrolled_at: datetime) -> None: ...

    def is_enrolled(self, course_id: int, user_id: int) -> bool: ...

    def list_for_student(self, user_id: int) -> list[Course]: ...

    def list_all(self) -> list[Course]: ...

    def list_student_ids(self, course_id: int) -> list[int]: ...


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

    def requeue_by_status(self, statuses: list[SubmissionStatus]) -> int:
        """주어진 상태의 제출을 결과를 지우고 QUEUED로 되돌립니다(재채점). 건수를 반환합니다."""
        ...

    def save(self, submission: Submission) -> None:
        """상태, 점수, 시작 시각을 저장합니다."""
        ...

    def replace_results(self, submission_id: int, results: list[TestResult]) -> None: ...

    def results_for(self, submission_ids: list[int]) -> dict[int, list[TestResult]]:
        """여러 제출의 채점 결과를 한 번에 읽습니다(통계용)."""
        ...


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


# ───────────── 코드 실행(채점 샌드박스) ─────────────


@dataclass(frozen=True, slots=True)
class CaseOutcome:
    """테스트케이스 하나를 실행한 결과. 정답 비교(AC/WA)는 채점 서비스가 합니다.

    failure가 None이면 정상 종료이고, 아니면 RE·TLE·MLE·OLE 중 하나입니다.
    """

    test_case_id: int
    stdout: str
    stderr: str
    time_ms: int | None
    failure: Verdict | None = None


@dataclass(frozen=True, slots=True)
class RunResult:
    compiled: bool
    compile_output: str
    outcomes: list[CaseOutcome]


class CodeRunner(Protocol):
    """학생 코드를 컴파일하고 과제의 테스트케이스 입력으로 실행합니다.

    M3는 가짜 구현(FakeCodeRunner), M4는 Docker 샌드박스 구현을 사용합니다.
    실행 환경 자체의 문제(예: Docker 연결 실패)는 예외로 알립니다.
    """

    def run(self, assignment: Assignment, language: Language, source_code: str) -> RunResult: ...


# ───────────── AI 피드백 생성 ─────────────


class FeedbackGenerator(Protocol):
    """컨텍스트로 설계서 8.2 형식의 피드백 JSON을 만듭니다.

    retry_notes에는 직전 시도가 검증에서 떨어진 이유가 들어 있습니다(재생성 시 반영).
    실패하면 FeedbackGenerationError를 던집니다.
    """

    def generate(self, context: FeedbackContext, retry_notes: list[str]) -> GeneratedFeedback: ...


# ───────────── 시간·보안 ─────────────


class Clock(Protocol):
    """현재 시각(UTC). 테스트에서는 고정 시각을 돌려주는 Fake로 바꿉니다. (코딩 규칙 8.3)"""

    def now(self) -> datetime: ...


class PasswordHasher(Protocol):
    def hash(self, plain: str) -> str: ...

    def verify(self, plain: str, hashed: str) -> bool: ...


@dataclass(frozen=True, slots=True)
class IssuedToken:
    access_token: str
    expires_in: int  # 초 단위


@dataclass(frozen=True, slots=True)
class TokenClaims:
    user_id: int
    role: Role


class TokenService(Protocol):
    def issue(self, user_id: int, role: Role) -> IssuedToken: ...

    def decode(self, token: str) -> TokenClaims:
        """서명과 만료를 확인합니다. 실패하면 UnauthorizedError를 던집니다."""
        ...


class UnitOfWork(Protocol):
    """트랜잭션 경계. 서비스의 유스케이스 하나가 UnitOfWork 하나를 사용합니다. (코딩 규칙 6.5)"""

    # 읽기 전용 속성으로 선언해 구현체가 각 저장소의 구체 타입을 가질 수 있게 합니다.
    @property
    def users(self) -> UserRepository: ...

    @property
    def courses(self) -> CourseRepository: ...

    @property
    def assignments(self) -> AssignmentRepository: ...

    @property
    def submissions(self) -> SubmissionRepository: ...

    @property
    def feedbacks(self) -> FeedbackRepository: ...

    @property
    def reviews(self) -> ReviewRepository: ...

    @property
    def evaluations(self) -> EvaluationRepository: ...

    def __enter__(self) -> Self: ...

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None: ...

    def commit(self) -> None: ...

    def rollback(self) -> None: ...
