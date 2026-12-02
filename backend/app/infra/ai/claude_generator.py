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
    FeedbackContext,
    FeedbackGenerationError,
    GeneratedFeedback,
)
from app.infra.ai.prompt import PROMPT_VERSION, SYSTEM_PROMPT, build_prompt

logger = logging.getLogger(__name__)

FALLBACK_BETA = "server-side-fallback-2026-07-01"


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
