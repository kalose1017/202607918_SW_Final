"""Gemini 생성기(가짜 클라이언트)와 생성기 선택 설정."""

import json
from types import SimpleNamespace
from typing import Any

import pytest
from google.genai import errors

from app.bootstrap import Container
from app.config import Settings
from app.domain.feedback import FEEDBACK_SCHEMA, FeedbackGenerationError
from app.infra.ai.claude_generator import ClaudeFeedbackGenerator
from app.infra.ai.gemini_generator import GeminiFeedbackGenerator
from app.infra.ai.prompt import PROMPT_VERSION, SYSTEM_PROMPT
from app.infra.ai.rule_based import RuleBasedFeedbackGenerator
from tests.feedback_fixtures import HIDDEN_INPUT, good_feedback, wrong_answer_context


class FakeModels:
    def __init__(self, *outputs: Any) -> None:
        self._outputs = list(outputs)
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        output = self._outputs.pop(0)
        if isinstance(output, Exception):
            raise output
        return SimpleNamespace(text=output)


def _api_error(code: int) -> errors.APIError:
    return errors.APIError(code, {"error": {"code": code, "message": "x", "status": "X"}})


def _generator(models: FakeModels, sleeps: list[float]) -> GeminiFeedbackGenerator:
    return GeminiFeedbackGenerator(
        lambda: SimpleNamespace(models=models),  # type: ignore[arg-type,return-value]
        model="gemini-test",
        waits=(1.0, 2.0),
        sleep=sleeps.append,
    )


def test_request_uses_shared_prompt_and_json_schema() -> None:
    models = FakeModels(json.dumps(good_feedback(), ensure_ascii=False))

    generated = _generator(models, []).generate(wrong_answer_context(), ["이전 실패"])

    call = models.calls[0]
    assert call["model"] == "gemini-test"
    assert call["config"].system_instruction == SYSTEM_PROMPT
    assert call["config"].response_mime_type == "application/json"
    assert call["config"].response_json_schema == FEEDBACK_SCHEMA
    assert "이전 실패" in call["contents"]
    assert HIDDEN_INPUT.strip() not in call["contents"]
    assert generated.content == good_feedback()
    assert generated.model == f"gemini-test/{PROMPT_VERSION}"


def test_overload_and_rate_limit_are_retried_with_waits() -> None:
    sleeps: list[float] = []
    models = FakeModels(_api_error(503), _api_error(429), json.dumps(good_feedback()))

    _generator(models, sleeps).generate(wrong_answer_context(), [])

    assert sleeps == [1.0, 2.0]
    assert len(models.calls) == 3


def test_retries_are_limited() -> None:
    sleeps: list[float] = []
    models = FakeModels(_api_error(503), _api_error(503), _api_error(503))

    with pytest.raises(FeedbackGenerationError, match="503"):
        _generator(models, sleeps).generate(wrong_answer_context(), [])

    assert sleeps == [1.0, 2.0]


def test_client_errors_are_not_retried() -> None:
    sleeps: list[float] = []

    with pytest.raises(FeedbackGenerationError, match="404"):
        _generator(FakeModels(_api_error(404)), sleeps).generate(wrong_answer_context(), [])

    assert sleeps == []


@pytest.mark.parametrize(("text", "message"), [(None, "텍스트"), ("", "텍스트"), ("{oops", "JSON")])
def test_bad_responses_raise_generation_error(text: str | None, message: str) -> None:
    with pytest.raises(FeedbackGenerationError, match=message):
        _generator(FakeModels(text), []).generate(wrong_answer_context(), [])


# ───────── 생성기 선택(설정)


def _settings(**values: Any) -> Settings:
    base = {"anthropic_api_key": None, "gemini_api_key": None, "feedback_generator": "auto"}
    return Settings(**{**base, **values})


@pytest.mark.parametrize(
    ("values", "primary", "has_fallback"),
    [
        ({}, RuleBasedFeedbackGenerator, False),
        ({"anthropic_api_key": ""}, RuleBasedFeedbackGenerator, False),  # 빈 키는 없는 것
        ({"gemini_api_key": "g-key"}, GeminiFeedbackGenerator, True),
        ({"anthropic_api_key": "a-key", "gemini_api_key": "g-key"}, ClaudeFeedbackGenerator, True),
        (
            {
                "anthropic_api_key": "a-key",
                "gemini_api_key": "g-key",
                "feedback_generator": "gemini",
            },
            GeminiFeedbackGenerator,
            True,
        ),
        (
            {"gemini_api_key": "g-key", "feedback_generator": "rule"},
            RuleBasedFeedbackGenerator,
            False,
        ),
    ],
)
def test_generator_selection(values: dict[str, Any], primary: type, has_fallback: bool) -> None:
    generator, fallback = Container(_settings(**values)).feedback_generators()

    assert isinstance(generator, primary)
    assert (fallback is not None) == has_fallback
