"""피드백 생성기: 규칙 기반 생성기와 Claude 생성기(가짜 클라이언트)."""

import json
from types import SimpleNamespace
from typing import Any

import anthropic
import httpx2 as httpx  # anthropic SDK 2.x가 쓰는 HTTP 클라이언트
import pytest

from app.domain.enums import Verdict
from app.domain.feedback import FEEDBACK_SCHEMA, FeedbackGenerationError, build_context
from app.infra.ai.claude_generator import (
    FALLBACK_BETA,
    PROMPT_VERSION,
    ClaudeFeedbackGenerator,
    build_prompt,
)
from app.infra.ai.rule_based import RuleBasedFeedbackGenerator
from app.services.feedback_verifier import FeedbackVerifier
from tests.feedback_fixtures import (
    HIDDEN_INPUT,
    REFERENCE,
    assignment,
    good_feedback,
    result,
    submission,
    wrong_answer_context,
)

# ───────── 규칙 기반


def _rule(results: list[Any], source: str | None = None) -> dict[str, Any]:
    context = build_context(assignment(), submission(results, *(source,) if source else ()))
    content = RuleBasedFeedbackGenerator().generate(context, []).content
    report = FeedbackVerifier().verify(content, context, REFERENCE)
    assert report.passed, report.failures()  # 규칙 기반 피드백은 항상 검증을 통과해야 합니다.
    return content


def test_rule_based_compile_error_cites_compiler_line_and_code_line() -> None:
    message = "main.c:5:30: error: expected ';' before 'return'\n    5 | ..."

    content = _rule([result(1, Verdict.CE, stderr=message), result(2, Verdict.CE, stderr=message)])

    assert content["error_type"] == "COMPILE_ERROR"
    assert content["evidence"][0]["quote"].startswith("main.c:5:30: error")
    assert content["evidence"][1] == {
        "type": "code",
        "quote": 'printf("%d\\n", a - b);',
        "ref": "line 5",
    }
    assert content["confidence"] >= 0.7


def test_rule_based_java_compile_error_line_number() -> None:
    message = "Main.java:2: error: ';' expected"

    content = _rule([result(1, Verdict.CE, stderr=message)])

    assert "2번째 줄" in content["root_cause"]


def test_rule_based_runtime_error_cites_judge_log() -> None:
    stderr = "[judge] Segmentation fault (signal 11)"

    content = _rule([result(1, Verdict.RE, stderr=stderr), result(2, Verdict.AC)])

    assert content["error_type"] == "RUNTIME_ERROR"
    assert {"type": "log", "quote": stderr, "ref": "공개 1"} in content["evidence"]
    assert content["confidence"] >= 0.7


def test_rule_based_hidden_only_wrong_answer_has_low_confidence() -> None:
    content = _rule([result(1, Verdict.AC, "3\n"), result(2, Verdict.WA, "0\n")])

    assert content["error_type"] == "WRONG_ANSWER"
    assert "히든 테스트 1개" in content["root_cause"]
    assert content["confidence"] < 0.7
    assert HIDDEN_INPUT.strip() not in json.dumps(content, ensure_ascii=False)


def test_rule_based_without_failures_raises() -> None:
    context = build_context(assignment(), submission([result(1, Verdict.AC)]))

    with pytest.raises(FeedbackGenerationError):
        RuleBasedFeedbackGenerator().generate(context, [])


# ───────── Claude (가짜 클라이언트)


class FakeMessages:
    def __init__(self, response: Any = None, error: Exception | None = None) -> None:
        self._response = response
        self._error = error
        self.kwargs: dict[str, Any] = {}

    def create(self, **kwargs: Any) -> Any:
        self.kwargs = kwargs
        if self._error:
            raise self._error
        return self._response


def _client(messages: FakeMessages) -> Any:
    return SimpleNamespace(beta=SimpleNamespace(messages=messages))


def _response(text: str | None, stop_reason: str = "end_turn") -> Any:
    content = [SimpleNamespace(type="thinking", thinking="")]
    if text is not None:
        content.append(SimpleNamespace(type="text", text=text))
    return SimpleNamespace(content=content, stop_reason=stop_reason, model="claude-opus-5-5")


def _generator(messages: FakeMessages) -> ClaudeFeedbackGenerator:
    return ClaudeFeedbackGenerator(lambda: _client(messages))


def test_claude_request_uses_structured_output_effort_and_fallbacks() -> None:
    messages = FakeMessages(_response(json.dumps(good_feedback(), ensure_ascii=False)))

    generated = _generator(messages).generate(wrong_answer_context(), [])

    kwargs = messages.kwargs
    assert kwargs["model"] == "claude-opus-5-5"
    assert kwargs["betas"] == [FALLBACK_BETA]
    assert kwargs["fallbacks"] == "default"
    assert kwargs["output_config"] == {
        "effort": "medium",
        "format": {"type": "json_schema", "schema": FEEDBACK_SCHEMA},
    }
    assert "thinking" not in kwargs  # Opus 5.5 기본(적응형) 사고를 그대로 씁니다.
    assert generated.content == good_feedback()
    assert generated.model == f"claude-opus-5-5/{PROMPT_VERSION}"


def test_claude_prompt_has_student_view_only() -> None:
    prompt = build_prompt(wrong_answer_context(), ["evidence_grounded: 원문에 없음"])

    assert "   5|     printf(" in prompt  # 줄 번호가 붙은 학생 코드
    assert "테스트 이름: 히든 1\n  공개 여부: 히든(입력·출력 비공개)\n  판정: WA" in prompt
    assert HIDDEN_INPUT.strip() not in prompt
    assert "long long" not in prompt  # 모범 답안 제외
    assert "이전 답변이 검증에서 떨어진 이유" in prompt


@pytest.mark.parametrize(
    ("response", "message"),
    [
        (_response(None, "refusal"), "거절"),
        (_response('{"error_type": "WRO', "max_tokens"), "잘렸"),
        (_response("not json"), "JSON"),
        (_response(None), "텍스트"),
    ],
)
def test_claude_bad_responses_raise_generation_error(response: Any, message: str) -> None:
    with pytest.raises(FeedbackGenerationError, match=message):
        _generator(FakeMessages(response)).generate(wrong_answer_context(), [])


def _status_error(cls: type[anthropic.APIStatusError], status: int) -> anthropic.APIStatusError:
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    return cls("error", response=httpx.Response(status, request=request), body=None)


@pytest.mark.parametrize(
    "error",
    [
        _status_error(anthropic.AuthenticationError, 401),
        _status_error(anthropic.RateLimitError, 429),
        _status_error(anthropic.InternalServerError, 500),
        anthropic.APIConnectionError(
            request=httpx.Request("POST", "https://api.anthropic.com/v1/messages")
        ),
    ],
)
def test_claude_api_errors_become_generation_errors(error: Exception) -> None:
    with pytest.raises(FeedbackGenerationError):
        _generator(FakeMessages(error=error)).generate(wrong_answer_context(), [])
