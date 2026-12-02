"""AI 피드백 검증 파이프라인 (설계서 8.1의 ②~④, FR-16~18, NFR-05).

파이프-필터 구조: 규칙(VerificationRule)을 차례로 적용하고 결과를 모읍니다.
새 규칙은 클래스를 하나 추가해 DEFAULT_RULES에 넣으면 됩니다(QA-06).

① 형식 검사   : 필수 필드, 오류 유형 값, 힌트 3단계, 근거 개수, 신뢰도 범위
② 진단 대조   : 피드백의 오류 유형이 실제 채점 판정과 맞는지 (원본 데이터 대조)
③ 근거 대조   : 인용한 근거가 실제 로그·코드·테스트 원문에 그대로 있는지 (원본 데이터 대조)
④ 정답 유출   : 모범 답안의 코드 줄이나 긴 코드 조각이 피드백에 들어 있지 않은지
"""

import re
from dataclasses import dataclass, field
from typing import Any, Protocol

from app.domain.feedback import (
    EVIDENCE_TYPES,
    FEEDBACK_ERROR_TYPES,
    HINT_COUNT,
    MAX_EVIDENCE,
    FeedbackContext,
)

MAX_TEXT = 1_000  # 원인·힌트 한 항목의 최대 길이
LEAK_MIN_LINE = 12  # 이보다 짧은 모범 답안 줄(괄호, return 0; 등)은 유출 비교에서 뺍니다.
LEAK_NGRAM = 8  # 모범 답안과 이만큼 연속한 토큰이 겹치면 유출로 봅니다.
MAX_CODE_LINES = 2  # 피드백에 허용하는 코드 블록 최대 줄 수


@dataclass(frozen=True, slots=True)
class CheckResult:
    name: str
    passed: bool
    detail: str = ""
    metrics: dict[str, float] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class VerificationReport:
    checks: list[CheckResult]

    @property
    def passed(self) -> bool:
        return all(c.passed for c in self.checks)

    def failures(self) -> list[str]:
        return [f"{c.name}: {c.detail}" for c in self.checks if not c.passed]

    def metric(self, name: str) -> float | None:
        for check in self.checks:
            if name in check.metrics:
                return check.metrics[name]
        return None

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "checks": [
                {"name": c.name, "passed": c.passed, "detail": c.detail, "metrics": c.metrics}
                for c in self.checks
            ],
        }


class VerificationRule(Protocol):
    name: str

    def check(
        self, content: dict[str, Any], context: FeedbackContext, reference: str | None
    ) -> CheckResult: ...


def _normalize(text: str) -> str:
    """공백 차이를 무시하고 비교하기 위해 연속 공백을 하나로 줄입니다."""
    return " ".join(text.split())


def _feedback_texts(content: dict[str, Any]) -> list[str]:
    texts = [str(content.get("root_cause", ""))]
    texts += [str(h) for h in content.get("hints", []) if isinstance(h, str)]
    return texts


# ───────── ① 형식


class SchemaRule:
    name = "schema"

    def check(
        self, content: dict[str, Any], context: FeedbackContext, reference: str | None
    ) -> CheckResult:
        problems: list[str] = []
        if content.get("error_type") not in FEEDBACK_ERROR_TYPES:
            problems.append("error_type 값이 올바르지 않음")
        root_cause = content.get("root_cause")
        if not isinstance(root_cause, str) or not root_cause.strip():
            problems.append("root_cause가 비어 있음")
        elif len(root_cause) > MAX_TEXT:
            problems.append("root_cause가 너무 김")
        hints = content.get("hints")
        if (
            not isinstance(hints, list)
            or len(hints) != HINT_COUNT
            or not all(isinstance(h, str) and h.strip() and len(h) <= MAX_TEXT for h in hints)
        ):
            problems.append(f"hints는 비어 있지 않은 문장 {HINT_COUNT}개여야 함")
        evidence = content.get("evidence")
        if not isinstance(evidence, list) or not 1 <= len(evidence) <= MAX_EVIDENCE:
            problems.append(f"evidence는 1~{MAX_EVIDENCE}개여야 함")
        elif not all(
            isinstance(e, dict)
            and e.get("type") in EVIDENCE_TYPES
            and isinstance(e.get("quote"), str)
            and e["quote"].strip()
            for e in evidence
        ):
            problems.append("evidence 항목 형식이 올바르지 않음")
        if not isinstance(content.get("concepts"), list):
            problems.append("concepts는 목록이어야 함")
        confidence = content.get("confidence")
        if not isinstance(confidence, int | float) or not 0 <= confidence <= 1:
            problems.append("confidence는 0~1 사이 숫자여야 함")
        return CheckResult(self.name, not problems, "; ".join(problems))


# ───────── ② 진단 대조


class DiagnosisRule:
    """피드백의 오류 유형이 실제로 관찰된 판정 중 하나인지 확인합니다."""

    name = "diagnosis_matches_grading"

    def check(
        self, content: dict[str, Any], context: FeedbackContext, reference: str | None
    ) -> CheckResult:
        claimed = content.get("error_type")
        observed = [e.value for e in context.observed_error_types]
        if claimed in observed:
            return CheckResult(self.name, True)
        return CheckResult(
            self.name, False, f"채점 결과는 {observed}인데 피드백은 {claimed}로 진단함"
        )


# ───────── ③ 근거 대조


class EvidenceRule:
    """인용(quote)이 해당 종류의 원문에 그대로 있는지 확인합니다. 하나라도 없으면 실패입니다."""

    name = "evidence_grounded"

    def check(
        self, content: dict[str, Any], context: FeedbackContext, reference: str | None
    ) -> CheckResult:
        sources = {
            "log": _normalize(context.log_text()),
            "code": _normalize(context.source_code),
            "test": _normalize(context.test_text()),
        }
        evidence = [e for e in content.get("evidence", []) if isinstance(e, dict)]
        if not evidence:
            return CheckResult(self.name, False, "근거가 없음", {"citation_accuracy": 0.0})
        missing = [
            str(e.get("quote", ""))[:60]
            for e in evidence
            if _normalize(str(e.get("quote", ""))) not in sources.get(str(e.get("type")), "")
        ]
        accuracy = (len(evidence) - len(missing)) / len(evidence)
        detail = f"원문에서 찾을 수 없는 근거: {missing}" if missing else ""
        return CheckResult(self.name, not missing, detail, {"citation_accuracy": accuracy})


# ───────── ④ 정답 유출


def _tokens(text: str) -> list[str]:
    return re.findall(r"[A-Za-z_][A-Za-z0-9_]*|\d+|[^\sA-Za-z0-9_]", text)


def _code_block_lines(text: str) -> int:
    longest = 0
    for block in re.findall(r"```(?:[^\n]*)\n(.*?)```", text, flags=re.DOTALL):
        longest = max(longest, len([line for line in block.splitlines() if line.strip()]))
    return longest


class LeakRule:
    """모범 답안 유출과 긴 코드 블록을 막습니다. 힌트는 설명이어야 하며 정답 코드가 아닙니다."""

    name = "no_solution_leak"

    def check(
        self, content: dict[str, Any], context: FeedbackContext, reference: str | None
    ) -> CheckResult:
        text = "\n".join(_feedback_texts(content))
        problems: list[str] = []
        if _code_block_lines(text) > MAX_CODE_LINES:
            problems.append(f"{MAX_CODE_LINES}줄을 넘는 코드 블록")
        if reference:
            flat = _normalize(text)
            student_lines = {_normalize(line) for line in context.source_code.splitlines()}
            for line in reference.splitlines():
                candidate = _normalize(line)
                # 학생 코드에도 이미 있는 줄은 새로 알려 주는 정보가 아니므로 제외합니다.
                if (
                    len(candidate) >= LEAK_MIN_LINE
                    and candidate not in student_lines
                    and candidate in flat
                ):
                    problems.append(f"모범 답안 줄 포함: {candidate[:40]}")
                    break
            ref_tokens = _tokens(reference)
            student = " ".join(_tokens(context.source_code))
            feedback = " ".join(_tokens(text))
            for i in range(len(ref_tokens) - LEAK_NGRAM + 1):
                gram = " ".join(ref_tokens[i : i + LEAK_NGRAM])
                if gram in feedback and gram not in student:
                    problems.append("모범 답안과 긴 토큰열이 일치")
                    break
        leaked = 1.0 if problems else 0.0
        return CheckResult(self.name, not problems, "; ".join(problems), {"leaked": leaked})


DEFAULT_RULES: list[VerificationRule] = [SchemaRule(), DiagnosisRule(), EvidenceRule(), LeakRule()]


class FeedbackVerifier:
    def __init__(self, rules: list[VerificationRule] | None = None) -> None:
        self._rules = rules if rules is not None else DEFAULT_RULES

    def verify(
        self, content: dict[str, Any], context: FeedbackContext, reference: str | None
    ) -> VerificationReport:
        checks: list[CheckResult] = []
        for rule in self._rules:
            try:
                checks.append(rule.check(content, context, reference))
            except Exception as exc:  # 규칙 자체의 오류도 '통과 못 함'으로 기록합니다.
                checks.append(CheckResult(rule.name, False, f"검사 중 오류: {exc}"))
        return VerificationReport(checks)
