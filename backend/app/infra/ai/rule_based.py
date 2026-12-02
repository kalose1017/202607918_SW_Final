"""규칙 기반 피드백 생성기.

API 키가 없을 때의 기본 생성기이자, AI 피드백이 검증을 끝내 통과하지 못했을 때의 대체(FALLBACK)
생성기입니다. 채점 로그에서 직접 근거를 뽑으므로 근거가 원문과 어긋나지 않습니다.
원인을 확정할 수 없는 오답은 신뢰도를 낮게 두어 교수 검토로 보냅니다.
"""

import re
from typing import Any

from app.domain.enums import ErrorType, Verdict
from app.domain.feedback import (
    FeedbackContext,
    FeedbackGenerationError,
    GeneratedFeedback,
    TestView,
)

MODEL_NAME = "rule-based/v1"
_LINE_NO = re.compile(r":(\d+)(?::\d+)?:\s*error", re.IGNORECASE)

_HINTS: dict[ErrorType, list[str]] = {
    ErrorType.COMPILE_ERROR: [
        "컴파일러 메시지는 위에서부터 읽고, 가장 먼저 나온 오류부터 고쳐 보세요.",
        "메시지가 가리키는 줄과 그 바로 앞 줄을 함께 살펴보세요.",
        "세미콜론, 괄호 짝, 변수 선언과 이름 철자처럼 문법 요소가 빠지거나 틀리지 않았는지 확인해 보세요.",
    ],
    ErrorType.RUNTIME_ERROR: [
        "프로그램이 끝까지 실행되지 못하고 중간에 멈췄습니다. 오류 메시지의 종류를 먼저 확인해 보세요.",
        "배열·문자열 인덱스, 포인터나 참조 값, 0으로 나누기처럼 실행 중에만 드러나는 문제가 있는지 살펴보세요.",
        "문제가 되는 줄 앞에 값을 출력해 보며 변수의 범위와 상태를 직접 확인해 보세요.",
    ],
    ErrorType.TIME_LIMIT: [
        "시간 제한 안에 끝나지 않았습니다. 반복문이 반드시 끝나는지 먼저 확인해 보세요.",
        "반복 조건과 반복 변수의 증가·감소가 서로 맞는지 살펴보세요.",
        "입력이 클 때 반복 횟수가 얼마나 되는지 계산해 보고, 더 적게 반복하는 방법을 생각해 보세요.",
    ],
    ErrorType.MEMORY_LIMIT: [
        "메모리 제한을 넘었습니다. 크게 잡은 배열이나 계속 늘어나는 자료 구조가 있는지 확인해 보세요.",
        "필요한 만큼만 메모리를 쓰는지, 반복 안에서 계속 할당하지 않는지 살펴보세요.",
        "저장하지 않고 바로 계산할 수 있는 값이 있는지 생각해 보세요.",
    ],
    ErrorType.OUTPUT_LIMIT: [
        "출력이 너무 많습니다. 출력문이 반복 안에서 끝없이 실행되지 않는지 확인해 보세요.",
        "디버깅용으로 넣은 출력이 남아 있지 않은지 살펴보세요.",
        "문제에서 요구한 형식대로 필요한 값만 출력하는지 확인해 보세요.",
    ],
    ErrorType.WRONG_ANSWER: [
        "실행은 되지만 출력이 기대 결과와 다릅니다. 실패한 테스트의 입력으로 직접 실행해 보세요.",
        "기대 출력과 실제 출력이 처음 달라지는 부분이 어디인지 비교해 보세요.",
        "경계값(0, 음수, 가장 큰 값, 길이 1 등)에서 계산과 반복 범위가 맞는지 확인해 보세요.",
    ],
}

_CONCEPTS: dict[ErrorType, list[str]] = {
    ErrorType.COMPILE_ERROR: ["문법", "컴파일 오류"],
    ErrorType.RUNTIME_ERROR: ["런타임 오류", "메모리 접근"],
    ErrorType.TIME_LIMIT: ["반복문 종료 조건", "시간 복잡도"],
    ErrorType.MEMORY_LIMIT: ["메모리 사용량"],
    ErrorType.OUTPUT_LIMIT: ["출력 형식"],
    ErrorType.WRONG_ANSWER: ["경계값", "출력 형식"],
}

_VERDICT_OF: dict[ErrorType, Verdict] = {
    ErrorType.COMPILE_ERROR: Verdict.CE,
    ErrorType.RUNTIME_ERROR: Verdict.RE,
    ErrorType.TIME_LIMIT: Verdict.TLE,
    ErrorType.MEMORY_LIMIT: Verdict.MLE,
    ErrorType.OUTPUT_LIMIT: Verdict.OLE,
    ErrorType.WRONG_ANSWER: Verdict.WA,
}


def _first_line(text: str | None, keyword: str = "") -> str | None:
    for line in (text or "").splitlines():
        if line.strip() and keyword.lower() in line.lower():
            return line.strip()
    return None


def _first_failed(
    context: FeedbackContext, verdict: Verdict
) -> tuple[TestView | None, TestView | None]:
    public = next((t for t in context.tests if t.verdict == verdict and not t.hidden), None)
    any_test = next((t for t in context.tests if t.verdict == verdict), None)
    return public, any_test


class RuleBasedFeedbackGenerator:
    def generate(self, context: FeedbackContext, retry_notes: list[str]) -> GeneratedFeedback:
        if not context.observed_error_types:
            raise FeedbackGenerationError("실패한 테스트가 없습니다.")
        error = context.observed_error_types[0]
        evidence, root_cause, confidence = self._diagnose(context, error)
        if not evidence:
            raise FeedbackGenerationError("근거로 쓸 원문을 찾지 못했습니다.")
        content: dict[str, Any] = {
            "error_type": error.value,
            "root_cause": root_cause,
            "evidence": evidence,
            "hints": list(_HINTS[error]),
            "concepts": list(_CONCEPTS[error]),
            "confidence": confidence,
        }
        return GeneratedFeedback(content=content, model=MODEL_NAME)

    def _diagnose(
        self, context: FeedbackContext, error: ErrorType
    ) -> tuple[list[dict[str, str]], str, float]:
        if error == ErrorType.COMPILE_ERROR:
            return self._compile_error(context)
        public, any_test = _first_failed(context, _VERDICT_OF[error])
        evidence: list[dict[str, str]] = []
        if any_test is not None:
            evidence.append({"type": "test", "quote": any_test.name, "ref": any_test.name})
        if public is not None:
            log_line = _first_line(public.stderr, "exception") or _first_line(
                public.stderr, "[judge]"
            )
            if log_line and error != ErrorType.WRONG_ANSWER:
                evidence.append({"type": "log", "quote": log_line, "ref": public.name})
        if error == ErrorType.WRONG_ANSWER:
            if public is not None:
                cause = f"'{public.name}' 테스트에서 실제 출력이 기대 출력과 다릅니다."
            else:
                hidden = sum(1 for t in context.tests if t.hidden and t.verdict == Verdict.WA)
                cause = (
                    f"공개 테스트는 통과했지만 히든 테스트 {hidden}개에서 출력이 기대와 다릅니다."
                )
            # 오답의 원인은 로그만으로 확정할 수 없으므로 교수 검토로 보냅니다.
            return evidence, cause, 0.5
        name = any_test.name if any_test else "테스트"
        messages = {
            ErrorType.RUNTIME_ERROR: "실행 중 비정상 종료했습니다",
            ErrorType.TIME_LIMIT: "시간 제한 안에 끝나지 않았습니다",
            ErrorType.MEMORY_LIMIT: "메모리 제한을 넘었습니다",
            ErrorType.OUTPUT_LIMIT: "출력 제한을 넘었습니다",
        }
        confidence = 0.75 if len(evidence) > 1 else 0.6
        return evidence, f"'{name}' 테스트에서 프로그램이 {messages[error]}.", confidence

    @staticmethod
    def _compile_error(context: FeedbackContext) -> tuple[list[dict[str, str]], str, float]:
        line = _first_line(context.compile_output, "error") or _first_line(context.compile_output)
        if line is None:
            return [], "", 0.0
        evidence = [{"type": "log", "quote": line, "ref": "컴파일 메시지"}]
        match = _LINE_NO.search(line)
        location = ""
        if match:
            number = int(match.group(1))
            source_lines = context.source_code.splitlines()
            location = f" {number}번째 줄 근처를 확인해 보세요."
            if 0 < number <= len(source_lines) and source_lines[number - 1].strip():
                evidence.append(
                    {
                        "type": "code",
                        "quote": source_lines[number - 1].strip(),
                        "ref": f"line {number}",
                    }
                )
        message = line.split("error:", 1)[-1].strip()
        return evidence, f"컴파일 오류가 있습니다({message}).{location}", 0.85
