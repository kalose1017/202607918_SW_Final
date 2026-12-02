"""AI 피드백의 입력(컨텍스트)과 출력 형식 (설계서 8.1~8.2, FR-15~19).

컨텍스트에는 학생에게 보여 줄 수 있는 정보만 담습니다. 히든 테스트는 판정만 넣고 입력·출력·
오류 메시지는 넣지 않으므로, AI 피드백이 히든 테스트 내용을 인용하거나 유출할 수 없습니다.
모범 답안도 컨텍스트에 넣지 않고 정답 유출 검사에만 사용합니다.
"""

from dataclasses import dataclass, field
from typing import Any

from app.domain.entities import Assignment, Submission
from app.domain.enums import ErrorType, Language, Verdict

HINT_COUNT = 3
MAX_EVIDENCE = 5
EVIDENCE_TYPES = ("log", "code", "test")
FEEDBACK_ERROR_TYPES = tuple(e.value for e in ErrorType)

# 생성기가 지켜야 하는 출력 JSON 스키마(설계서 8.2). Claude 구조화 출력에도 그대로 씁니다.
FEEDBACK_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "error_type": {"type": "string", "enum": list(FEEDBACK_ERROR_TYPES)},
        "root_cause": {"type": "string"},
        "evidence": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "type": {"type": "string", "enum": list(EVIDENCE_TYPES)},
                    "quote": {"type": "string"},
                    "ref": {"type": "string"},
                },
                "required": ["type", "quote", "ref"],
                "additionalProperties": False,
            },
        },
        "hints": {"type": "array", "items": {"type": "string"}},
        "concepts": {"type": "array", "items": {"type": "string"}},
        "confidence": {"type": "number"},
    },
    "required": ["error_type", "root_cause", "evidence", "hints", "concepts", "confidence"],
    "additionalProperties": False,
}

# 판정 → 오류 유형. 여러 판정이 섞이면 앞쪽(더 근본적인) 것을 대표로 봅니다.
VERDICT_PRIORITY: list[tuple[Verdict, ErrorType]] = [
    (Verdict.CE, ErrorType.COMPILE_ERROR),
    (Verdict.RE, ErrorType.RUNTIME_ERROR),
    (Verdict.MLE, ErrorType.MEMORY_LIMIT),
    (Verdict.OLE, ErrorType.OUTPUT_LIMIT),
    (Verdict.TLE, ErrorType.TIME_LIMIT),
    (Verdict.WA, ErrorType.WRONG_ANSWER),
]


@dataclass(frozen=True, slots=True)
class TestView:
    """컨텍스트 안의 테스트 하나. 히든 테스트는 이름과 판정만 채웁니다."""

    __test__ = False

    name: str
    hidden: bool
    verdict: Verdict
    input_data: str | None = None
    expected_output: str | None = None
    actual_output: str | None = None
    stderr: str | None = None


@dataclass(frozen=True, slots=True)
class FeedbackContext:
    assignment_title: str
    assignment_description: str
    language: Language
    source_code: str
    compile_output: str | None
    tests: list[TestView]
    observed_error_types: list[ErrorType] = field(default_factory=list)

    @property
    def numbered_source(self) -> str:
        lines = self.source_code.splitlines()
        return "\n".join(f"{i:>4}| {line}" for i, line in enumerate(lines, start=1))

    def log_text(self) -> str:
        """근거 대조에 쓰는 '로그' 원문: 컴파일 메시지와 공개 테스트의 오류 메시지."""
        parts = [self.compile_output or ""]
        parts += [t.stderr or "" for t in self.tests if not t.hidden]
        return "\n".join(p for p in parts if p)

    def test_text(self) -> str:
        """근거 대조에 쓰는 '테스트' 원문: 테스트 이름과 공개 테스트의 입출력."""
        parts: list[str] = []
        for t in self.tests:
            parts.append(t.name)
            if not t.hidden:
                parts += [t.input_data or "", t.expected_output or "", t.actual_output or ""]
        return "\n".join(parts)


def observed_error_types(verdicts: list[Verdict]) -> list[ErrorType]:
    present = set(verdicts)
    return [error for verdict, error in VERDICT_PRIORITY if verdict in present]


def build_context(assignment: Assignment, submission: Submission) -> FeedbackContext:
    cases = {c.id: c for c in assignment.test_cases}
    tests: list[TestView] = []
    compile_output: str | None = None
    for result in submission.test_results:
        case = cases.get(result.test_case_id)
        if result.verdict == Verdict.CE and compile_output is None:
            compile_output = result.stderr
        if case is None or case.is_hidden:
            tests.append(
                TestView(
                    name=case.name if case else "(삭제된 테스트)",
                    hidden=True,
                    verdict=result.verdict,
                )
            )
            continue
        tests.append(
            TestView(
                name=case.name,
                hidden=False,
                verdict=result.verdict,
                input_data=case.input_data,
                expected_output=case.expected_output,
                actual_output=result.actual_output,
                stderr=None if result.verdict == Verdict.CE else result.stderr,
            )
        )
    return FeedbackContext(
        assignment_title=assignment.title,
        assignment_description=assignment.description,
        language=submission.language,
        source_code=submission.source_code,
        compile_output=compile_output,
        tests=tests,
        observed_error_types=observed_error_types([r.verdict for r in submission.test_results]),
    )


@dataclass(frozen=True, slots=True)
class GeneratedFeedback:
    content: dict[str, Any]
    model: str  # 생성기 이름과 프롬프트 버전(예: claude-opus-5-5/fb-v1, rule-based/v1)


class FeedbackGenerationError(RuntimeError):
    """생성 실패(외부 API 오류, 거절, 형식 오류 등). 검증 실패와 같이 재시도 대상입니다."""
