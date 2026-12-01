"""과제·테스트케이스 스키마.

학생용 응답(AssignmentStudentRead)에는 히든 테스트케이스의 입력·기대 출력과 모범 답안 필드가
아예 없습니다. 응답 직전에 지우는 방식이 아니라 스키마로 막습니다. (코딩 규칙 5.2)
"""

from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field

from app.domain.entities import TestCase
from app.domain.enums import Language, ReviewMode
from app.services.assignment_service import AssignmentInput, AssignmentView, TestCaseInput

MAX_TEXT = 100_000  # 입력·출력·코드 문자열의 최대 길이


# ───────── 테스트케이스 ─────────


class TestCaseCreate(BaseModel):
    __test__ = False

    name: str = Field(min_length=1, max_length=100)
    input_data: str = Field(default="", max_length=MAX_TEXT)
    expected_output: str = Field(max_length=MAX_TEXT)
    weight: int = Field(ge=1, le=1000)
    is_hidden: bool = False

    def to_input(self) -> TestCaseInput:
        return TestCaseInput(
            name=self.name,
            input_data=self.input_data,
            expected_output=self.expected_output,
            weight=self.weight,
            is_hidden=self.is_hidden,
        )


class TestCaseUpdate(TestCaseCreate):
    __test__ = False


class TestCaseRead(BaseModel):
    """교수·관리자용. 히든 테스트케이스도 모든 내용을 보여 줍니다."""

    __test__ = False

    id: int
    name: str
    input_data: str
    expected_output: str
    weight: int
    is_hidden: bool

    @classmethod
    def from_entity(cls, case: TestCase) -> "TestCaseRead":
        return cls(
            id=case.id or 0,
            name=case.name,
            input_data=case.input_data,
            expected_output=case.expected_output,
            weight=case.weight,
            is_hidden=case.is_hidden,
        )


class PublicTestCaseRead(BaseModel):
    """학생용. 공개 테스트케이스에만 사용합니다."""

    id: int
    name: str
    input_data: str
    expected_output: str
    weight: int


# ───────── 과제 요청 ─────────


class AssignmentFields(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=20_000)
    languages: list[Language] = Field(min_length=1, max_length=3)
    time_limit_ms: int = Field(default=2000, ge=100, le=10_000)
    memory_limit_mb: int = Field(default=256, ge=16, le=1024)
    max_attempts: int = Field(default=10, ge=1, le=100)
    due_at: AwareDatetime | None = None
    review_mode: ReviewMode = ReviewMode.AUTO
    reference_solution: str | None = Field(default=None, max_length=MAX_TEXT)

    def to_input(self) -> AssignmentInput:
        return AssignmentInput(
            title=self.title,
            description=self.description,
            languages=list(self.languages),
            time_limit_ms=self.time_limit_ms,
            memory_limit_mb=self.memory_limit_mb,
            max_attempts=self.max_attempts,
            due_at=self.due_at,
            review_mode=self.review_mode,
            reference_solution=self.reference_solution,
        )


class AssignmentCreate(AssignmentFields):
    course_id: int = Field(gt=0)
    test_cases: list[TestCaseCreate] = Field(default_factory=list, max_length=50)


class AssignmentUpdate(AssignmentFields):
    """과제 속성 전체를 바꿉니다. 과목과 테스트케이스는 바꾸지 않습니다."""


# ───────── 과제 응답 ─────────


class AssignmentSummaryRead(BaseModel):
    id: int
    course_id: int
    course_code: str
    course_title: str
    title: str
    languages: list[Language]
    due_at: AwareDatetime | None
    max_attempts: int
    is_open: bool
    attempts_used: int | None = Field(description="학생 본인의 제출 횟수. 교수·관리자는 null")

    @classmethod
    def from_view(cls, view: AssignmentView) -> "AssignmentSummaryRead":
        a, c = view.assignment, view.course
        return cls(
            id=a.id or 0,
            course_id=a.course_id,
            course_code=c.code,
            course_title=c.title,
            title=a.title,
            languages=a.languages,
            due_at=a.due_at,
            max_attempts=a.max_attempts,
            is_open=view.is_open,
            attempts_used=view.attempts_used,
        )


class _AssignmentDetailBase(BaseModel):
    id: int
    course_id: int
    course_code: str
    course_title: str
    title: str
    description: str
    languages: list[Language]
    time_limit_ms: int
    memory_limit_mb: int
    max_attempts: int
    due_at: AwareDatetime | None
    is_open: bool
    total_weight: int


def _base_fields(view: AssignmentView) -> dict[str, object]:
    a, c = view.assignment, view.course
    return {
        "id": a.id or 0,
        "course_id": a.course_id,
        "course_code": c.code,
        "course_title": c.title,
        "title": a.title,
        "description": a.description,
        "languages": a.languages,
        "time_limit_ms": a.time_limit_ms,
        "memory_limit_mb": a.memory_limit_mb,
        "max_attempts": a.max_attempts,
        "due_at": a.due_at,
        "is_open": view.is_open,
        "total_weight": a.total_weight(),
    }


class AssignmentStudentRead(_AssignmentDetailBase):
    view: Literal["student"] = "student"
    attempts_used: int
    public_test_cases: list[PublicTestCaseRead]
    hidden_test_case_count: int

    @classmethod
    def from_view(cls, view: AssignmentView) -> "AssignmentStudentRead":
        cases = view.assignment.test_cases
        return cls.model_validate(
            {
                **_base_fields(view),
                "attempts_used": view.attempts_used or 0,
                "public_test_cases": [
                    PublicTestCaseRead(
                        id=c.id or 0,
                        name=c.name,
                        input_data=c.input_data,
                        expected_output=c.expected_output,
                        weight=c.weight,
                    )
                    for c in cases
                    if not c.is_hidden
                ],
                "hidden_test_case_count": sum(1 for c in cases if c.is_hidden),
            }
        )


class AssignmentInstructorRead(_AssignmentDetailBase):
    view: Literal["instructor"] = "instructor"
    review_mode: ReviewMode
    reference_solution: str | None
    test_cases: list[TestCaseRead]

    @classmethod
    def from_view(cls, view: AssignmentView) -> "AssignmentInstructorRead":
        a = view.assignment
        return cls.model_validate(
            {
                **_base_fields(view),
                "review_mode": a.review_mode,
                "reference_solution": a.reference_solution,
                "test_cases": [TestCaseRead.from_entity(c) for c in a.test_cases],
            }
        )


AssignmentDetailRead = Annotated[
    AssignmentStudentRead | AssignmentInstructorRead, Field(discriminator="view")
]
