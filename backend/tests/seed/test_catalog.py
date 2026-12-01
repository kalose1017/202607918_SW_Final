"""샘플 데이터 정의의 일관성을 검증합니다."""

import pytest

from app.domain.enums import ErrorType
from seed.catalog import (
    ASSIGNMENTS,
    STUDENTS,
    AssignmentSpec,
    Variant,
    apply_variant,
)

ALL_VARIANTS = [(spec, variant) for spec in ASSIGNMENTS for variant in spec.variants]


def test_there_are_five_assignments_and_sixty_five_eval_variants() -> None:
    assert len(ASSIGNMENTS) == 5
    assert len(ALL_VARIANTS) >= 60  # NFR-05: 평가 세트 60건 이상


def test_every_assignment_has_weights_summing_to_100_and_hidden_cases() -> None:
    for spec in ASSIGNMENTS:
        assert sum(case.weight for case in spec.cases) == 100, spec.key
        assert any(case.is_hidden for case in spec.cases), spec.key
        assert any(not case.is_hidden for case in spec.cases), spec.key


def test_all_error_types_are_covered_by_eval_variants() -> None:
    covered = {variant.error_type for _, variant in ALL_VARIANTS}

    assert {
        ErrorType.COMPILE_ERROR,
        ErrorType.WRONG_ANSWER,
        ErrorType.RUNTIME_ERROR,
        ErrorType.TIME_LIMIT,
    } <= covered


@pytest.mark.parametrize(("spec", "variant"), ALL_VARIANTS, ids=lambda v: getattr(v, "key", None))
def test_variant_changes_the_reference_solution(spec: AssignmentSpec, variant: Variant) -> None:
    mutated = apply_variant(spec.reference_solution, variant)

    assert mutated != spec.reference_solution
    assert variant.root_cause
    assert variant.evidence


def test_variant_keys_are_unique_per_assignment() -> None:
    for spec in ASSIGNMENTS:
        keys = [variant.key for variant in spec.variants]
        assert len(keys) == len(set(keys)), spec.key


def test_apply_variant_rejects_missing_or_ambiguous_target() -> None:
    missing = Variant("m", ErrorType.WRONG_ANSWER, "r", "e", "없는 문자열", "x")
    ambiguous = Variant("a", ErrorType.WRONG_ANSWER, "r", "e", "i", "x")

    with pytest.raises(ValueError):
        apply_variant("abc", missing)
    with pytest.raises(ValueError):
        apply_variant("iii", ambiguous)


def test_expected_outputs_match_known_values() -> None:
    by_key = {spec.key: spec for spec in ASSIGNMENTS}

    assert by_key["A1"].cases[2].expected_output == "4000000000\n"  # int 범위(약 21억)를 넘는 합
    assert by_key["A2"].cases[-1].expected_output == "2432902008176640000\n"  # 20!
    assert by_key["A3"].cases[2].expected_output == "-1\n"  # 모두 음수
    assert by_key["A4"].cases[2].expected_output == "olleH\n"
    assert by_key["A5"].cases[1].expected_output == "4\n"  # 10 이하 소수
    assert by_key["A5"].cases[-1].expected_output == "9592\n"  # 100000 이하 소수


def test_sample_accounts_are_clearly_fictional() -> None:
    assert len(STUDENTS) == 20
    assert all(name.startswith("가상 ") for _, name in STUDENTS)
