from app.domain.enums import Language
from app.infra.sandbox.fake_runner import FakeCodeRunner
from tests.factories import make_assignment, make_test_case


def _assignment():
    cases = [make_test_case("공개 1"), make_test_case("히든 1", is_hidden=True)]
    for i, case in enumerate(cases, start=1):
        case.id = i
    assignment = make_assignment(1, test_cases=cases)
    assignment.reference_solution = "int main() { return 0; }"
    return assignment


def test_unbalanced_brackets_are_compile_error() -> None:
    result = FakeCodeRunner().run(_assignment(), Language.C, "int main() { return 0; ")

    assert result.compiled is False
    assert "괄호" in result.compile_output
    assert result.outcomes == []


def test_reference_solution_ignoring_whitespace_prints_expected_output() -> None:
    result = FakeCodeRunner().run(_assignment(), Language.C, "int main(){\n  return 0;\n}\n")

    assert result.compiled is True
    assert [o.stdout for o in result.outcomes] == ["3\n", "3\n"]
    assert [o.test_case_id for o in result.outcomes] == [1, 2]


def test_other_code_prints_nothing() -> None:
    result = FakeCodeRunner().run(_assignment(), Language.C, "int main() { return 1; }")

    assert result.compiled is True
    assert {o.stdout for o in result.outcomes} == {""}
