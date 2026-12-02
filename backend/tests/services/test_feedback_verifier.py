"""AI 피드백 검증 파이프라인: 형식, 진단 대조, 근거 대조(원본 데이터 대조), 정답 유출 (FR-16~18)."""

import pytest

from app.services.feedback_verifier import (
    CheckResult,
    FeedbackVerifier,
    LeakRule,
    VerificationReport,
)
from tests.feedback_fixtures import REFERENCE, good_feedback, wrong_answer_context


def _verify(content: dict[str, object]) -> VerificationReport:
    return FeedbackVerifier().verify(content, wrong_answer_context(), REFERENCE)


def _check(report: VerificationReport, name: str) -> CheckResult:
    return next(c for c in report.checks if c.name == name)


def test_well_grounded_feedback_passes_every_check() -> None:
    report = _verify(good_feedback())

    assert report.passed, report.failures()
    assert report.metric("citation_accuracy") == 1.0
    assert report.metric("leaked") == 0.0
    assert report.to_dict()["passed"] is True


@pytest.mark.parametrize(
    "override",
    [
        {"error_type": "SYNTAX_PROBLEM"},
        {"root_cause": "  "},
        {"hints": ["하나", "둘"]},
        {"hints": ["", "둘", "셋"]},
        {"evidence": []},
        {"evidence": [{"type": "web", "quote": "x", "ref": "y"}]},
        {"confidence": 1.5},
        {"concepts": "산술"},
    ],
)
def test_schema_violations_fail(override: dict[str, object]) -> None:
    report = _verify(good_feedback(**override))

    assert not _check(report, "schema").passed


def test_diagnosis_that_contradicts_grading_fails() -> None:
    report = _verify(good_feedback(error_type="COMPILE_ERROR"))

    check = _check(report, "diagnosis_matches_grading")
    assert not check.passed
    assert "WRONG_ANSWER" in check.detail


def test_fabricated_evidence_fails_with_citation_accuracy() -> None:
    evidence = [
        {"type": "test", "quote": "공개 1", "ref": "공개 1"},
        {"type": "log", "quote": "Segmentation fault", "ref": "공개 1"},  # 로그에 없음
    ]

    report = _verify(good_feedback(evidence=evidence))

    check = _check(report, "evidence_grounded")
    assert not check.passed
    assert check.metrics["citation_accuracy"] == 0.5


def test_evidence_must_match_its_own_source_kind() -> None:
    # 코드 줄을 '로그'라고 인용하면 근거로 인정하지 않습니다.
    evidence = [{"type": "log", "quote": 'printf("%d\\n", a - b);', "ref": "line 5"}]

    assert not _check(_verify(good_feedback(evidence=evidence)), "evidence_grounded").passed


def test_evidence_comparison_ignores_whitespace_differences() -> None:
    evidence = [{"type": "code", "quote": 'printf("%d\\n",   a - b);', "ref": "line 5"}]

    assert _check(_verify(good_feedback(evidence=evidence)), "evidence_grounded").passed


def test_hidden_test_input_cannot_be_cited() -> None:
    evidence = [{"type": "test", "quote": "123456 654321", "ref": "히든 1"}]

    assert not _check(_verify(good_feedback(evidence=evidence)), "evidence_grounded").passed


def test_reference_solution_line_in_hint_is_a_leak() -> None:
    hints = [
        "출력 부분을 확인하세요.",
        "5번째 줄입니다.",
        'printf("%lld\\n", a + b); 로 바꾸면 됩니다.',
    ]

    check = _check(_verify(good_feedback(hints=hints)), "no_solution_leak")

    assert not check.passed
    assert check.metrics["leaked"] == 1.0


def test_long_code_block_is_a_leak_even_without_reference() -> None:
    hints = ["방향", "위치", "```c\nlong a;\nlong b;\nscanf(...);\n```"]
    context = wrong_answer_context()

    check = LeakRule().check(good_feedback(hints=hints), context, None)

    assert not check.passed


def test_quoting_students_own_line_is_not_a_leak() -> None:
    # 학생 코드에도 있는 줄(모범 답안과 같은 줄)은 정답 유출이 아닙니다.
    hints = [
        "방향",
        "위치",
        "return 0; 앞의 출력 줄을 보세요. #include <stdio.h> 는 그대로 두세요.",
    ]

    assert _check(_verify(good_feedback(hints=hints)), "no_solution_leak").passed


def test_rule_crash_is_recorded_as_failure() -> None:
    class Broken:
        name = "broken"

        def check(self, content, context, reference):
            raise RuntimeError("boom")

    report = FeedbackVerifier([Broken()]).verify(good_feedback(), wrong_answer_context(), None)

    assert not report.passed
    assert "boom" in report.failures()[0]
