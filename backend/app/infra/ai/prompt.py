"""AI 피드백 생성 프롬프트(모든 AI 생성기가 같은 프롬프트를 씁니다).

프롬프트를 바꾸면 PROMPT_VERSION을 올려 정확도 측정 이력에서 비교할 수 있게 합니다.
fb-v1: 최초 / fb-v2: test 근거 인용 규칙 보강(머리말 제외, 값 하나만)
fb-v3: 테스트 결과를 '이름/공개 여부/판정' 항목으로 나눠 보여 주고, test 근거는 테스트 이름만 쓰도록 명시
       (측정에서 "히든 1: TLE (내용 비공개)" 같은 표시 줄이나 판정 기호를 인용하는 실패가 나옴)
"""

from app.domain.feedback import HINT_COUNT, FeedbackContext

PROMPT_VERSION = "fb-v3"
MAX_FIELD_CHARS = 1_500  # 프롬프트에 넣는 출력·오류 메시지 한 항목의 최대 길이

SYSTEM_PROMPT = f"""당신은 대학 프로그래밍 실습 과목의 조교입니다. 학생이 제출한 코드와 자동 채점 결과를 보고,
학생이 스스로 고칠 수 있도록 오류의 원인과 단계별 힌트를 한국어 존댓말로 작성합니다.

지켜야 할 규칙
1. 근거(evidence)의 quote는 아래 자료에서 글자 그대로 복사합니다. 자료에 없는 문장을 지어내지 않습니다.
   - type "log": '컴파일·실행 오류 메시지' 절에 있는 줄
   - type "code": '학생 코드'에 있는 코드(앞의 줄 번호와 '|'는 빼고 복사)
   - type "test": '테스트 이름' 값 하나(예: 히든 1), 또는 공개 테스트의 입력·기대 출력·실제 출력 값 중 하나
     ("입력:", "판정:" 같은 머리말, 판정 기호(WA, TLE 등), "(입력·출력 비공개)" 같은 설명은
     quote에 넣지 않습니다)
   ref에는 줄 번호(예: "line 7")나 테스트 이름을 적습니다. 근거는 1~5개입니다.
2. error_type은 '채점에서 관찰된 오류 유형' 중 가장 근본적인 것 하나를 고릅니다.
3. hints는 정확히 {HINT_COUNT}개입니다. 1단계는 살펴볼 방향, 2단계는 원인이 있는 위치,
   3단계는 고치는 방법을 말로 설명합니다. 고친 코드나 정답 코드를 쓰지 않습니다.
   코드가 꼭 필요하면 학생 코드에 이미 있는 부분만 인용합니다.
4. root_cause는 한두 문장으로 씁니다. concepts에는 관련 개념 키워드를 2~4개 적습니다.
5. confidence는 진단이 맞을 가능성을 0~1 사이로 스스로 평가합니다. 로그만으로 원인을 확정할 수
   없으면(예: 히든 테스트만 실패) 낮게 줍니다.
6. 히든 테스트의 입력이나 기대 출력을 추측해 적지 않습니다."""


def _clip(text: str | None) -> str:
    if not text:
        return "(없음)"
    return text if len(text) <= MAX_FIELD_CHARS else text[:MAX_FIELD_CHARS] + "\n…(생략)"


def build_prompt(context: FeedbackContext, retry_notes: list[str]) -> str:
    tests: list[str] = []
    for t in context.tests:
        if t.hidden:
            tests.append(
                f"- 테스트 이름: {t.name}\n  공개 여부: 히든(입력·출력 비공개)\n"
                f"  판정: {t.verdict.value}"
            )
            continue
        tests.append(
            f"- 테스트 이름: {t.name}\n  공개 여부: 공개\n  판정: {t.verdict.value}\n"
            f"  입력:\n{_clip(t.input_data)}\n"
            f"  기대 출력:\n{_clip(t.expected_output)}\n"
            f"  실제 출력:\n{_clip(t.actual_output)}"
        )
    logs = [f"[컴파일]\n{_clip(context.compile_output)}"] if context.compile_output else []
    logs += [f"[{t.name}]\n{_clip(t.stderr)}" for t in context.tests if not t.hidden and t.stderr]
    observed = ", ".join(e.value for e in context.observed_error_types) or "(없음)"
    parts = [
        f"## 과제: {context.assignment_title}\n{context.assignment_description}",
        f"## 언어: {context.language.value}",
        f"## 학생 코드\n{context.numbered_source}",
        f"## 채점에서 관찰된 오류 유형\n{observed}",
        "## 테스트 결과\n" + "\n".join(tests),
        "## 컴파일·실행 오류 메시지\n" + ("\n".join(logs) if logs else "(없음)"),
    ]
    if retry_notes:
        notes = "\n".join(f"- {n}" for n in retry_notes)
        parts.append(f"## 이전 답변이 검증에서 떨어진 이유 (고쳐서 다시 작성하세요)\n{notes}")
    return "\n\n".join(parts)
