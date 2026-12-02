"""피드백 테스트용 컨텍스트와 정상 피드백 예시 (가상 데이터)."""

from typing import Any

from app.domain.entities import Assignment, Submission, TestResult
from app.domain.enums import Language, SubmissionStatus, Verdict
from app.domain.feedback import FeedbackContext, build_context
from tests.factories import NOW, make_assignment, make_test_case

SOURCE = (
    "#include <stdio.h>\n"
    "int main(void) {\n"
    "    int a, b;\n"
    '    scanf("%d %d", &a, &b);\n'
    '    printf("%d\\n", a - b);\n'
    "    return 0;\n"
    "}\n"
)
REFERENCE = (
    "#include <stdio.h>\n"
    "int main(void) {\n"
    "    long long a, b;\n"
    '    scanf("%lld %lld", &a, &b);\n'
    '    printf("%lld\\n", a + b);\n'
    "    return 0;\n"
    "}\n"
)
HIDDEN_INPUT = "123456 654321\n"


def assignment() -> Assignment:
    public = make_test_case("공개 1", weight=40)
    hidden = make_test_case("히든 1", weight=60, is_hidden=True)
    hidden.input_data = HIDDEN_INPUT
    hidden.expected_output = "777777\n"
    public.id, hidden.id = 1, 2
    item = make_assignment(1, test_cases=[public, hidden])
    item.id = 1
    item.reference_solution = REFERENCE
    return item


def submission(results: list[TestResult], source: str = SOURCE) -> Submission:
    return Submission(
        id=1,
        assignment_id=1,
        student_id=1,
        language=Language.C,
        source_code=source,
        status=SubmissionStatus.GRADED,
        attempt_no=1,
        submitted_at=NOW,
        score=0.0,
        test_results=results,
    )


def result(
    case_id: int, verdict: Verdict, actual: str = "", stderr: str | None = None
) -> TestResult:
    return TestResult(None, 1, case_id, verdict, actual, stderr, 3, 0.0)


def wrong_answer_context() -> FeedbackContext:
    return build_context(
        assignment(),
        submission([result(1, Verdict.WA, "-1\n"), result(2, Verdict.WA, "-530865\n")]),
    )


def good_feedback(**overrides: Any) -> dict[str, Any]:
    content: dict[str, Any] = {
        "error_type": "WRONG_ANSWER",
        "root_cause": "두 수를 더해야 하는데 빼고 있어 출력이 기대와 다릅니다.",
        "evidence": [
            {"type": "test", "quote": "공개 1", "ref": "공개 1"},
            {"type": "code", "quote": 'printf("%d\\n", a - b);', "ref": "line 5"},
        ],
        "hints": [
            "출력하는 식이 문제에서 요구한 계산과 같은지 살펴보세요.",
            "5번째 줄의 연산자를 확인해 보세요.",
            "빼기 대신 문제에서 말한 연산을 쓰도록 바꿔 보세요.",
        ],
        "concepts": ["산술 연산"],
        "confidence": 0.9,
    }
    content.update(overrides)
    return content
