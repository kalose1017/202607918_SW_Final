"""도메인 엔티티. 외부 라이브러리에 의존하지 않고 업무 규칙(상태 전이 등)만 담습니다."""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, ClassVar

from app.domain.enums import (
    ErrorType,
    FeedbackStatus,
    Language,
    ReviewDecision,
    ReviewMode,
    Role,
    SubmissionStatus,
    Verdict,
)
from app.domain.errors import ConflictError, ValidationError


def normalize_output(text: str) -> list[str]:
    """출력을 비교하기 위해 줄 끝 공백과 끝쪽 빈 줄을 제거합니다."""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    while lines and lines[-1] == "":
        lines.pop()
    return lines


# ───────────── 사용자·과목 ─────────────


@dataclass(slots=True)
class User:
    """모든 사용자의 공통 속성. 역할별 하위 클래스를 사용합니다."""

    id: int | None
    username: str
    password_hash: str
    name: str
    role: Role
    created_at: datetime


class Student(User):
    __slots__ = ()


class Instructor(User):
    __slots__ = ()


class Admin(User):
    __slots__ = ()


_USER_TYPES: dict[Role, type[User]] = {
    Role.STUDENT: Student,
    Role.INSTRUCTOR: Instructor,
    Role.ADMIN: Admin,
}


def build_user(
    *,
    id: int | None,  # noqa: A002
    username: str,
    password_hash: str,
    name: str,
    role: Role,
    created_at: datetime,
) -> User:
    """역할에 맞는 User 하위 클래스로 만듭니다."""
    return _USER_TYPES[role](
        id=id,
        username=username,
        password_hash=password_hash,
        name=name,
        role=role,
        created_at=created_at,
    )


@dataclass(slots=True)
class Course:
    id: int | None
    code: str
    title: str
    instructor_id: int


@dataclass(slots=True)
class Enrollment:
    course_id: int
    user_id: int
    enrolled_at: datetime


# ───────────── 과제·테스트케이스 ─────────────


@dataclass(slots=True)
class TestCase:
    __test__: ClassVar[bool] = False  # pytest가 테스트 클래스로 오인하지 않게 합니다.

    id: int | None
    assignment_id: int | None
    name: str
    input_data: str
    expected_output: str
    weight: int
    is_hidden: bool

    def matches(self, actual: str) -> bool:
        """실제 출력이 기대 출력과 같은지 확인합니다. 줄 끝 공백과 끝쪽 빈 줄은 무시합니다."""
        return normalize_output(actual) == normalize_output(self.expected_output)


@dataclass(slots=True)
class Assignment:
    id: int | None
    course_id: int
    title: str
    description: str
    languages: list[Language]
    time_limit_ms: int
    memory_limit_mb: int
    max_attempts: int
    due_at: datetime | None
    review_mode: ReviewMode
    reference_solution: str | None = None
    test_cases: list[TestCase] = field(default_factory=list)

    def is_open(self, now: datetime) -> bool:
        """마감 전인지 확인합니다. 마감일이 없으면 항상 열려 있습니다."""
        return self.due_at is None or now <= self.due_at

    def total_weight(self) -> int:
        return sum(case.weight for case in self.test_cases)


# ───────────── 제출·채점 결과 ─────────────


@dataclass(slots=True)
class TestResult:
    __test__: ClassVar[bool] = False

    id: int | None
    submission_id: int | None
    test_case_id: int
    verdict: Verdict
    actual_output: str | None
    stderr: str | None
    time_ms: int | None
    points: float

    def passed(self) -> bool:
        return self.verdict == Verdict.AC


@dataclass(slots=True)
class Submission:
    id: int | None
    assignment_id: int
    student_id: int
    language: Language
    source_code: str
    status: SubmissionStatus
    attempt_no: int
    submitted_at: datetime
    score: float | None = None
    started_at: datetime | None = None
    test_results: list[TestResult] = field(default_factory=list)

    def start(self, now: datetime) -> None:
        """QUEUED → RUNNING"""
        self._require(SubmissionStatus.QUEUED)
        self.status = SubmissionStatus.RUNNING
        self.started_at = now

    def mark_graded(self, score: float) -> None:
        """RUNNING → GRADED"""
        self._require(SubmissionStatus.RUNNING)
        self.status = SubmissionStatus.GRADED
        self.score = score

    def mark_error(self) -> None:
        """RUNNING → ERROR (시스템 오류)"""
        self._require(SubmissionStatus.RUNNING)
        self.status = SubmissionStatus.ERROR

    def requeue(self) -> None:
        """RUNNING 또는 ERROR → QUEUED (재시도)"""
        if self.status not in (SubmissionStatus.RUNNING, SubmissionStatus.ERROR):
            raise ConflictError(f"{self.status} 상태의 제출은 다시 대기열에 넣을 수 없습니다.")
        self.status = SubmissionStatus.QUEUED
        self.started_at = None

    def _require(self, expected: SubmissionStatus) -> None:
        if self.status != expected:
            raise ConflictError(
                f"제출 상태가 {expected}이어야 하지만 {self.status}입니다.",
                code="INVALID_SUBMISSION_STATE",
            )


# ───────────── 피드백·검토 ─────────────


@dataclass(slots=True)
class Feedback:
    id: int | None
    submission_id: int
    version: int
    content: dict[str, Any]
    status: FeedbackStatus
    model: str | None = None
    confidence: float | None = None
    verification: dict[str, Any] | None = None
    published_at: datetime | None = None

    def is_publishable(self) -> bool:
        """학생에게 공개할 수 있는 상태인지 확인합니다."""
        return self.status in (FeedbackStatus.VERIFIED, FeedbackStatus.APPROVED)


@dataclass(slots=True)
class Review:
    id: int | None
    feedback_id: int
    reviewer_id: int
    decision: ReviewDecision
    reviewed_at: datetime
    edited_content: dict[str, Any] | None = None
    comment: str | None = None

    def apply_to(self, feedback: Feedback) -> None:
        """검토 결정을 피드백에 반영합니다. 검토 대기(NEEDS_REVIEW) 상태에서만 가능합니다."""
        if feedback.status != FeedbackStatus.NEEDS_REVIEW:
            raise ConflictError(
                "검토 대기 상태의 피드백만 처리할 수 있습니다.",
                code="FEEDBACK_NOT_REVIEWABLE",
            )
        if self.decision == ReviewDecision.REJECT:
            feedback.status = FeedbackStatus.REJECTED
            return
        if self.decision == ReviewDecision.EDIT_APPROVE:
            if not self.edited_content:
                raise ValidationError("수정 승인에는 수정한 내용이 필요합니다.")
            feedback.content = self.edited_content
        feedback.status = FeedbackStatus.APPROVED
        feedback.published_at = self.reviewed_at


# ───────────── 정확도 측정 ─────────────


@dataclass(slots=True)
class EvalCase:
    id: int | None
    submission_id: int
    expected_error_type: ErrorType
    expected_root_cause: str
    expected_evidence: str


@dataclass(slots=True)
class EvalRun:
    id: int | None
    started_at: datetime
    model: str | None = None
    prompt_version: str | None = None
    diagnosis_accuracy: float | None = None
    citation_accuracy: float | None = None
    leak_rate: float | None = None


@dataclass(slots=True)
class EvalResult:
    id: int | None
    run_id: int
    case_id: int
    diagnosis_correct: bool
    citation_valid: bool
    leaked: bool
