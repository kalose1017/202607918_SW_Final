"""Google Gemini API 피드백 생성기 (FR-15).

- Claude 생성기와 같은 프롬프트(app/infra/ai/prompt.py)를 쓰고, JSON 스키마로 출력 형식을 강제합니다.
- 무료 등급은 일시적인 과부하(503)나 요청 한도(429)가 잦으므로 몇 번 기다렸다가 다시 시도합니다.
- 컨텍스트에는 가상 데이터와 학생에게 보여 줄 수 있는 정보만 담습니다(히든 테스트 내용·모범 답안 제외).

생성 결과는 FeedbackVerifier가 원본 데이터와 대조해 검증하므로 여기서는 형식 오류만 걸러냅니다.
"""

import json
import logging
import time
from collections.abc import Callable
from typing import Any

from google import genai
from google.genai import errors, types

from app.domain.feedback import (
    FEEDBACK_SCHEMA,
    FeedbackContext,
    FeedbackGenerationError,
    GeneratedFeedback,
)
from app.infra.ai.prompt import PROMPT_VERSION, SYSTEM_PROMPT, build_prompt

logger = logging.getLogger(__name__)

RETRYABLE_CODES = {429, 500, 503}
DEFAULT_WAITS = (5.0, 15.0, 30.0)  # 재시도 전 대기 시간(초)


class GeminiFeedbackGenerator:
    def __init__(
        self,
        client_factory: Callable[[], genai.Client],
        model: str = "gemini-3.5-flash-lite",
        waits: tuple[float, ...] = DEFAULT_WAITS,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._client_factory = client_factory
        self._client: genai.Client | None = None
        self._model = model
        self._waits = waits
        self._sleep = sleep

    def _gemini(self) -> genai.Client:
        if self._client is None:
            self._client = self._client_factory()
        return self._client

    def generate(self, context: FeedbackContext, retry_notes: list[str]) -> GeneratedFeedback:
        config = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_json_schema=FEEDBACK_SCHEMA,
        )
        prompt = build_prompt(context, retry_notes)
        response = None
        for attempt in range(len(self._waits) + 1):
            try:
                response = self._gemini().models.generate_content(
                    model=self._model, contents=prompt, config=config
                )
                break
            except errors.APIError as exc:
                if exc.code in RETRYABLE_CODES and attempt < len(self._waits):
                    wait = self._waits[attempt]
                    logger.warning("gemini %s, retry in %.0fs", exc.code, wait)
                    self._sleep(wait)
                    continue
                raise FeedbackGenerationError(f"Gemini API 오류(HTTP {exc.code})") from exc
            except OSError as exc:  # 네트워크 연결 실패
                raise FeedbackGenerationError("Gemini API에 연결하지 못했습니다.") from exc
        if response is None:
            raise FeedbackGenerationError("Gemini 응답이 없습니다.")
        text = response.text
        if not text:
            raise FeedbackGenerationError("응답에 텍스트가 없습니다(차단 또는 빈 응답).")
        try:
            content: dict[str, Any] = json.loads(text)
        except json.JSONDecodeError as exc:
            raise FeedbackGenerationError("응답 JSON을 해석하지 못했습니다.") from exc
        return GeneratedFeedback(content=content, model=f"{self._model}/{PROMPT_VERSION}")
