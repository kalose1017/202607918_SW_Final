"""피드백 컨텍스트: AI가 볼 수 있는 정보의 범위."""

from app.domain.enums import ErrorType, Verdict
from app.domain.feedback import build_context, observed_error_types
from tests.feedback_fixtures import HIDDEN_INPUT, REFERENCE, assignment, result, submission


def test_context_excludes_hidden_test_details_and_reference_solution() -> None:
    context = build_context(
        assignment(),
        submission([result(1, Verdict.WA, "-1\n"), result(2, Verdict.RE, "", "secret 123456")]),
    )

    public, hidden = context.tests
    assert public.input_data == "1 2\n" and public.actual_output == "-1\n"
    assert hidden.hidden and hidden.input_data is None and hidden.stderr is None
    everything = context.log_text() + context.test_text() + context.numbered_source
    assert HIDDEN_INPUT.strip() not in everything
    assert "secret" not in everything
    assert "long long" not in everything  # 모범 답안은 컨텍스트에 없음
    assert REFERENCE not in everything


def test_compile_output_comes_from_first_compile_error_result() -> None:
    message = "main.c:5:5: error: expected ';' before 'return'"
    context = build_context(
        assignment(),
        submission([result(1, Verdict.CE, stderr=message), result(2, Verdict.CE, stderr=message)]),
    )

    assert context.compile_output == message
    assert message in context.log_text()
    assert all(t.stderr is None for t in context.tests)  # 컴파일 메시지는 한 번만


def test_observed_error_types_are_ordered_by_severity() -> None:
    assert observed_error_types([Verdict.WA, Verdict.TLE, Verdict.AC]) == [
        ErrorType.TIME_LIMIT,
        ErrorType.WRONG_ANSWER,
    ]
    assert observed_error_types([Verdict.AC]) == []


def test_numbered_source_prefixes_line_numbers() -> None:
    context = build_context(assignment(), submission([result(1, Verdict.WA)]))

    assert context.numbered_source.splitlines()[1] == "   2| int main(void) {"
