"""제출·채점 결과 스키마.

학생용 결과에서 히든 테스트는 HiddenResultRead만 사용합니다. 이 스키마에는 입력·기대 출력·
실제 출력·오류 메시지 필드가 아예 없습니다. (코딩 규칙 5.2)
"""

from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, Field

from app.domain.entities import Feedback, TestCase, TestResult
from app.domain.enums import FeedbackStatus, Language, SubmissionStatus, Verdict
from app.services.submission_service import MAX_SOURCE_LENGTH, SubmissionView


class SubmissionCreate(BaseModel):
    language: Language
    source_code: str = Field(min_length=1, max_length=MAX_SOURCE_LENGTH)


class SubmissionSummaryRead(BaseModel):
    id: int
    assignment_id: int
    assignment_title: str
    course_code: str
    student_id: int
    student_username: str | None = Field(description="교수·관리자에게만 채웁니다")
    language: Language
    status: SubmissionStatus
    score: float | None
    attempt_no: int
    max_attempts: int
    submitted_at: AwareDatetime

    @classmethod
    def from_view(cls, view: SubmissionView, show_student: bool) -> "SubmissionSummaryRead":
        s, a = view.submission, view.assignment
        return cls(
            id=s.id or 0,
            assignment_id=s.assignment_id,
            assignment_title=a.title,
            course_code=view.course.code,
            student_id=s.student_id,
            student_username=view.student.username if show_student and view.student else None,
            language=s.language,
            status=s.status,
            score=s.score,
            attempt_no=s.attempt_no,
            max_attempts=a.max_attempts,
            submitted_at=s.submitted_at,
        )


# ───────── 테스트별 결과


class PublicResultRead(BaseModel):
    is_hidden: Literal[False] = False
    test_case_id: int
    name: str
    weight: int
    verdict: Verdict
    points: float
    time_ms: int | None
    input_data: str
    expected_output: str
    actual_output: str | None
    stderr: str | None


class HiddenResultRead(BaseModel):
    """학생에게 보이는 히든 테스트 결과: 통과 여부와 점수만."""

    is_hidden: Literal[True] = True
    test_case_id: int
    name: str
    weight: int
    verdict: Verdict
    points: float


StudentResultRead = Annotated[PublicResultRead | HiddenResultRead, Field(discriminator="is_hidden")]


class FullResultRead(BaseModel):
    """교수·관리자용. 히든 테스트도 모든 내용을 보여 줍니다."""

    test_case_id: int
    name: str
    is_hidden: bool
    weight: int
    verdict: Verdict
    points: float
    time_ms: int | None
    input_data: str
    expected_output: str
    actual_output: str | None
    stderr: str | None


def _pairs(view: SubmissionView) -> list[tuple[TestResult, TestCase | None]]:
    cases = {c.id: c for c in view.assignment.test_cases}
    return [(r, cases.get(r.test_case_id)) for r in view.submission.test_results]


def _student_result(
    result: TestResult, case: TestCase | None
) -> PublicResultRead | HiddenResultRead:
    name = case.name if case else "(삭제된 테스트)"
    weight = case.weight if case else 0
    if case is None or case.is_hidden:
        return HiddenResultRead(
            test_case_id=result.test_case_id,
            name=name,
            weight=weight,
            verdict=result.verdict,
            points=result.points,
        )
    return PublicResultRead(
        test_case_id=result.test_case_id,
        name=name,
        weight=weight,
        verdict=result.verdict,
        points=result.points,
        time_ms=result.time_ms,
        input_data=case.input_data,
        expected_output=case.expected_output,
        actual_output=result.actual_output,
        stderr=result.stderr,
    )


def _full_result(result: TestResult, case: TestCase | None) -> FullResultRead:
    return FullResultRead(
        test_case_id=result.test_case_id,
        name=case.name if case else "(삭제된 테스트)",
        is_hidden=case.is_hidden if case else True,
        weight=case.weight if case else 0,
        verdict=result.verdict,
        points=result.points,
        time_ms=result.time_ms,
        input_data=case.input_data if case else "",
        expected_output=case.expected_output if case else "",
        actual_output=result.actual_output,
        stderr=result.stderr,
    )


def _compile_output(view: SubmissionView) -> str | None:
    """컴파일 오류 메시지는 학생 코드에서만 나오므로 학생에게도 보여 줍니다."""
    for result in view.submission.test_results:
        if result.verdict == Verdict.CE:
            return result.stderr
    return None


class _DetailBase(SubmissionSummaryRead):
    source_code: str
    compile_output: str | None
    total_weight: int
    passed_count: int
    test_count: int


def _detail_fields(view: SubmissionView, show_student: bool) -> dict[str, object]:
    results = view.submission.test_results
    return {
        **SubmissionSummaryRead.from_view(view, show_student).model_dump(),
        "source_code": view.submission.source_code,
        "compile_output": _compile_output(view),
        "total_weight": view.assignment.total_weight(),
        "passed_count": sum(1 for r in results if r.verdict == Verdict.AC),
        "test_count": len(results),
    }


class SubmissionStudentRead(_DetailBase):
    view: Literal["student"] = "student"
    results: list[StudentResultRead]
    feedback: "FeedbackStudentRead | None" = None

    @classmethod
    def from_view(cls, view: SubmissionView, show_student: bool = False) -> "SubmissionStudentRead":
        return cls.model_validate(
            {
                **_detail_fields(view, show_student=False),
                "results": [_student_result(r, c) for r, c in _pairs(view)],
                "feedback": FeedbackStudentRead.from_entity(view.feedback),
            }
        )


class SubmissionInstructorRead(_DetailBase):
    view: Literal["instructor"] = "instructor"
    results: list[FullResultRead]
    feedback: "FeedbackInstructorRead | None" = None

    @classmethod
    def from_view(
        cls, view: SubmissionView, show_student: bool = True
    ) -> "SubmissionInstructorRead":
        return cls.model_validate(
            {
                **_detail_fields(view, show_student=True),
                "results": [_full_result(r, c) for r, c in _pairs(view)],
                "feedback": FeedbackInstructorRead.from_entity(view.feedback),
            }
        )


SubmissionDetailRead = Annotated[
    SubmissionStudentRead | SubmissionInstructorRead, Field(discriminator="view")
]


# ───────── AI 피드백


class EvidenceRead(BaseModel):
    type: Literal["log", "code", "test"]
    quote: str
    ref: str


class FeedbackContentRead(BaseModel):
    """학생에게 보여 주는 피드백 내용. 신뢰도·검증 내역은 포함하지 않습니다."""

    error_type: str
    root_cause: str
    evidence: list[EvidenceRead]
    hints: list[str]
    concepts: list[str]


FeedbackSource = Literal["ai_verified", "ai_reviewed", "rule_based", "rule_reviewed"]


class FeedbackStudentRead(BaseModel):
    state: Literal["published", "pending", "reviewing", "unavailable"]
    source: FeedbackSource | None = None
    content: FeedbackContentRead | None = None

    @classmethod
    def from_entity(cls, feedback: Feedback | None) -> "FeedbackStudentRead | None":
        if feedback is None:
            return None
        if feedback.status == FeedbackStatus.PENDING:
            return cls(state="pending")  # 생성·검증 중
        if feedback.status == FeedbackStatus.NEEDS_REVIEW:
            return cls(state="reviewing")  # 교수 확인 후 공개
        if feedback.status not in PUBLISHED_STATUSES:
            return cls(state="unavailable")
        content = FeedbackContentRead.model_validate(feedback.content)
        return cls(state="published", source=_source(feedback), content=content)


class FeedbackInstructorRead(BaseModel):
    """교수·관리자용: 상태와 검증 내역까지 모두 보여 줍니다."""

    id: int
    version: int
    status: FeedbackStatus
    source: FeedbackSource | None
    model: str | None
    confidence: float | None
    content: dict[str, Any]
    verification: dict[str, Any] | None
    published_at: AwareDatetime | None

    @classmethod
    def from_entity(cls, feedback: Feedback | None) -> "FeedbackInstructorRead | None":
        return None if feedback is None else cls.from_feedback(feedback)

    @classmethod
    def from_feedback(cls, feedback: Feedback) -> "FeedbackInstructorRead":
        return cls(
            id=feedback.id or 0,
            version=feedback.version,
            status=feedback.status,
            source=_source(feedback) if feedback.status in PUBLISHED_STATUSES else None,
            model=feedback.model,
            confidence=feedback.confidence,
            content=feedback.content,
            verification=feedback.verification,
            published_at=feedback.published_at,
        )


PUBLISHED_STATUSES = (FeedbackStatus.VERIFIED, FeedbackStatus.APPROVED, FeedbackStatus.FALLBACK)


def _source(feedback: Feedback) -> FeedbackSource:
    """학생 화면의 출처 배지: AI 작성인지 규칙 기반인지, 교수가 확인했는지."""
    rule_based = feedback.status == FeedbackStatus.FALLBACK or (feedback.model or "").startswith(
        "rule-based"
    )
    if feedback.status == FeedbackStatus.APPROVED:
        return "rule_reviewed" if rule_based else "ai_reviewed"
    return "rule_based" if rule_based else "ai_verified"
