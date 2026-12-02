"""Claude API 피드백 생성기 (FR-15).

- 모델: claude-opus-5-5(설정으로 변경 가능), 사고는 기본(적응형), effort는 설정값(기본 medium)
- 구조화 출력(output_config.format = JSON 스키마)으로 설계서 8.2 형식을 강제합니다.
- 안전 분류기가 거절하면 서버 쪽 대체 모델(fallbacks: "default")이 이어서 답합니다.
- 컨텍스트에는 가상 데이터와 학생에게 보여 줄 수 있는 정보만 담습니다(히든 테스트 내용·모범 답안 제외).

생성 결과는 FeedbackVerifier가 원본 데이터와 대조해 검증하므로 여기서는 형식 오류만 걸러냅니다.
"""

import json
import logging
from collections.abc import Callable
from typing import Any, Literal

import anthropic
from anthropic.types.beta import BetaMessageParam, BetaOutputConfigParam

from app.domain.feedback import (
    FEEDBACK_SCHEMA,
    HINT_COUNT,
    FeedbackContext,
    FeedbackGenerationError,
    GeneratedFeedback,
)

logger = logging.getLogger(__name__)

PROMPT_VERSION = "fb-v1"
MAX_FIELD_CHARS = 1_500  # 프롬프트에 넣는 출력·오류 메시지 한 항목의 최대 길이
FALLBACK_BETA = "server-side-fallback-2026-07-01"

SYSTEM_PROMPT = f"""당신은 대학 프로그래밍 실습 과목의 조교입니다. 학생이 제출한 코드와 자동 채점 결과를 보고,
학생이 스스로 고칠 수 있도록 오류의 원인과 단계별 힌트를 한국어 존댓말로 작성합니다.

지켜야 할 규칙
1. 근거(evidence)의 quote는 아래 자료에서 글자 그대로 복사합니다. 자료에 없는 문장을 지어내지 않습니다.
   - type "log": '컴파일·실행 오류 메시지' 절에 있는 줄
   - type "code": '학생 코드'에 있는 코드(앞의 줄 번호와 '|'는 빼고 복사)
   - type "test": 테스트 이름, 또는 공개 테스트의 입력·기대 출력·실제 출력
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
            tests.append(f"- [히든] {t.name}: {t.verdict.value} (내용 비공개)")
            continue
        tests.append(
            f"- [공개] {t.name}: {t.verdict.value}\n"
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


class ClaudeFeedbackGenerator:
    def __init__(
        self,
        client_factory: Callable[[], anthropic.Anthropic],
        model: str = "claude-opus-5-5",
        effort: Literal["low", "medium", "high", "xhigh", "max"] = "medium",
        max_tokens: int = 16_000,
    ) -> None:
        self._client_factory = client_factory
        self._client: anthropic.Anthropic | None = None
        self._model = model
        self._effort = effort
        self._max_tokens = max_tokens

    def _anthropic(self) -> anthropic.Anthropic:
        if self._client is None:
            self._client = self._client_factory()
        return self._client

    def generate(self, context: FeedbackContext, retry_notes: list[str]) -> GeneratedFeedback:
        output_config: BetaOutputConfigParam = {
            "effort": self._effort,
            "format": {"type": "json_schema", "schema": FEEDBACK_SCHEMA},
        }
        messages: list[BetaMessageParam] = [
            {"role": "user", "content": build_prompt(context, retry_notes)}
        ]
        try:
            response = self._anthropic().beta.messages.create(
                model=self._model,
                max_tokens=self._max_tokens,
                betas=[FALLBACK_BETA],
                fallbacks="default",
                system=SYSTEM_PROMPT,
                output_config=output_config,
                messages=messages,
            )
        except anthropic.AuthenticationError as exc:
            raise FeedbackGenerationError("Claude API 인증에 실패했습니다(API 키 확인).") from exc
        except anthropic.RateLimitError as exc:
            raise FeedbackGenerationError("Claude API 요청 한도를 넘었습니다.") from exc
        except anthropic.APIStatusError as exc:
            raise FeedbackGenerationError(f"Claude API 오류(HTTP {exc.status_code})") from exc
        except anthropic.APIConnectionError as exc:
            raise FeedbackGenerationError("Claude API에 연결하지 못했습니다.") from exc

        logger.info(
            "claude feedback request_id=%s model=%s stop=%s",
            getattr(response, "_request_id", None),
            response.model,
            response.stop_reason,
        )
        if response.stop_reason == "refusal":
            raise FeedbackGenerationError("모델이 응답을 거절했습니다.")
        if response.stop_reason == "max_tokens":
            raise FeedbackGenerationError("응답이 길이 제한에서 잘렸습니다.")
        text = next((b.text for b in response.content if b.type == "text"), None)
        if text is None:
            raise FeedbackGenerationError("응답에 텍스트가 없습니다.")
        try:
            content: dict[str, Any] = json.loads(text)
        except json.JSONDecodeError as exc:
            raise FeedbackGenerationError("응답 JSON을 해석하지 못했습니다.") from exc
        return GeneratedFeedback(content=content, model=f"{response.model}/{PROMPT_VERSION}")
