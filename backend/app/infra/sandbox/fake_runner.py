"""가짜 채점기(M3). 코드를 실제로 실행하지 않고 흐름 확인용 결과를 만듭니다.

규칙(결정적):
1. 괄호 (), {}, [] 짝이 맞지 않으면 컴파일 오류로 처리합니다.
2. 공백을 무시하고 모범 답안과 같으면 모든 테스트의 출력이 기대 출력과 같다고 봅니다.
3. 그 밖의 코드는 출력이 없는 것으로 봅니다(채점 서비스가 오답으로 판정).

M4에서 Docker 샌드박스 러너로 바꾸면 실제 실행 결과로 채점합니다.
"""

from app.domain.entities import Assignment
from app.domain.enums import Language
from app.domain.ports import CaseOutcome, RunResult

FAKE_NOTE = "[가짜 채점기] 코드를 실제로 실행하지 않았습니다."
_PAIRS = {")": "(", "}": "{", "]": "["}


def _brackets_balanced(source: str) -> bool:
    stack: list[str] = []
    for char in source:
        if char in "({[":
            stack.append(char)
        elif char in _PAIRS and (not stack or stack.pop() != _PAIRS[char]):
            return False
    return not stack


def _squash(text: str) -> str:
    return "".join(text.split())


class FakeCodeRunner:
    def run(self, assignment: Assignment, language: Language, source_code: str) -> RunResult:
        if not _brackets_balanced(source_code):
            return RunResult(
                compiled=False,
                compile_output=f"{FAKE_NOTE}\n괄호의 짝이 맞지 않습니다.",
                outcomes=[],
            )
        reference = assignment.reference_solution
        is_reference = reference is not None and _squash(reference) == _squash(source_code)
        outcomes = [
            CaseOutcome(
                test_case_id=case.id or 0,
                stdout=case.expected_output if is_reference else "",
                stderr="",
                time_ms=1,
            )
            for case in assignment.test_cases
        ]
        return RunResult(compiled=True, compile_output=FAKE_NOTE, outcomes=outcomes)
