"""실제 Docker 샌드박스 테스트 (NFR-01, NFR-04). Docker와 sw-final-sandbox 이미지가 필요합니다.

실행: pytest -m external tests/sandbox   (기본 실행에서는 제외됩니다)
"""

import pytest

from app.domain.entities import Assignment
from app.domain.enums import ErrorType, Language, Verdict
from app.infra.sandbox.docker_runner import DockerSandboxRunner
from app.services.grading_service import compute_score, judge
from seed.catalog import ASSIGNMENTS, AssignmentSpec, apply_variant
from seed.runner import _to_assignment
from tests.factories import make_assignment, make_test_case

pytestmark = pytest.mark.external

IMAGE = "sw-final-sandbox:latest"
EXPECTED_VERDICT = {
    ErrorType.COMPILE_ERROR: Verdict.CE,
    ErrorType.WRONG_ANSWER: Verdict.WA,
    ErrorType.RUNTIME_ERROR: Verdict.RE,
    ErrorType.TIME_LIMIT: Verdict.TLE,
    ErrorType.MEMORY_LIMIT: Verdict.MLE,
    ErrorType.OUTPUT_LIMIT: Verdict.OLE,
}


@pytest.fixture(scope="module")
def runner() -> DockerSandboxRunner:
    docker = pytest.importorskip("docker")
    try:
        docker.from_env().images.get(IMAGE)
    except Exception as exc:  # Docker가 없거나 이미지가 없으면 건너뜁니다.
        pytest.skip(f"샌드박스를 사용할 수 없습니다: {exc}")
    return DockerSandboxRunner(IMAGE)


def _with_ids(spec: AssignmentSpec) -> Assignment:
    assignment = _to_assignment(spec, 1)
    for i, case in enumerate(assignment.test_cases, start=1):
        case.id = i
    return assignment


# ───────── 시드 과제: 모범 답안과 평가 세트 레이블 검증


@pytest.mark.parametrize("spec", ASSIGNMENTS, ids=[s.key for s in ASSIGNMENTS])
def test_reference_solution_scores_full_marks(
    runner: DockerSandboxRunner, spec: AssignmentSpec
) -> None:
    assignment = _with_ids(spec)

    results = judge(assignment, runner.run(assignment, spec.language, spec.reference_solution))

    assert compute_score(assignment, results) == 100.0


VARIANTS = [(spec, v) for spec in ASSIGNMENTS for v in spec.variants]


@pytest.mark.parametrize(
    ("spec", "variant"), VARIANTS, ids=[f"{s.key}-{v.key}" for s, v in VARIANTS]
)
def test_eval_variant_matches_label_and_evidence(
    runner: DockerSandboxRunner, spec: AssignmentSpec, variant: object
) -> None:
    """평가 세트의 정답 레이블(오류 유형, 근거)이 실제 채점 결과와 맞는지 확인합니다."""
    from seed.catalog import Variant

    assert isinstance(variant, Variant)
    assignment = _with_ids(spec)
    source = apply_variant(spec.reference_solution, variant)

    results = judge(assignment, runner.run(assignment, spec.language, source))

    failures = {r.verdict for r in results if r.verdict != Verdict.AC}
    assert failures == {EXPECTED_VERDICT[variant.error_type]}
    if variant.error_type != ErrorType.WRONG_ANSWER:
        logs = "\n".join(r.stderr or "" for r in results)
        assert variant.evidence in logs


def test_same_code_graded_ten_times_gives_same_result(runner: DockerSandboxRunner) -> None:
    """재현성(QA-03, NFR-04): 같은 코드를 10번 채점해도 판정과 점수가 같습니다."""
    spec = ASSIGNMENTS[2]
    assignment = _with_ids(spec)
    source = apply_variant(spec.reference_solution, spec.variants[0])

    outcomes = set()
    for _ in range(10):
        results = judge(assignment, runner.run(assignment, spec.language, source))
        outcomes.add((tuple(r.verdict for r in results), compute_score(assignment, results)))

    assert len(outcomes) == 1


# ───────── 악성·비정상 코드 격리 (NFR-01)


def _c_assignment(expected: str = "ok\n", time_limit_ms: int = 1000) -> Assignment:
    case = make_test_case("단일", weight=10)
    case.id = 1
    case.input_data = ""
    case.expected_output = expected
    assignment = make_assignment(1, test_cases=[case])
    assignment.languages = [Language.C]
    assignment.time_limit_ms = time_limit_ms
    assignment.memory_limit_mb = 64
    return assignment


def _run_c(runner: DockerSandboxRunner, code: str, expected: str = "ok\n") -> tuple[Verdict, str]:
    assignment = _c_assignment(expected)
    result = judge(assignment, runner.run(assignment, Language.C, code))[0]
    return result.verdict, (result.actual_output or "") + (result.stderr or "")


def test_infinite_loop_is_time_limited(runner: DockerSandboxRunner) -> None:
    verdict, log = _run_c(runner, "int main(void){ for(;;); }")

    assert verdict == Verdict.TLE
    assert "time limit exceeded" in log


def test_fork_bomb_is_contained(runner: DockerSandboxRunner) -> None:
    code = "#include <unistd.h>\nint main(void){ for(;;) fork(); }"

    verdict, _ = _run_c(runner, code)

    assert verdict in {Verdict.TLE, Verdict.RE}


def test_memory_bomb_is_memory_limited(runner: DockerSandboxRunner) -> None:
    # 할당한 메모리를 실제로 쓰고 보관해 최적화로 사라지지 않게 합니다.
    code = r"""
#include <stdlib.h>
#include <string.h>
static char *keep[1 << 16];
int main(void) {
    for (int i = 0;; i++) {
        char *p = malloc(1 << 20);
        if (p == NULL) return 3;
        memset(p, i, 1 << 20);
        keep[i] = p;
    }
}
"""
    for _ in range(3):  # 반복해도 같은 판정이어야 합니다.
        verdict, log = _run_c(runner, code)
        assert verdict == Verdict.MLE, log


def test_output_flood_is_output_limited(runner: DockerSandboxRunner) -> None:
    code = '#include <stdio.h>\nint main(void){ for(;;) puts("xxxxxxxxxxxxxxxx"); }'

    verdict, _ = _run_c(runner, code)

    assert verdict == Verdict.OLE


def test_network_is_not_available(runner: DockerSandboxRunner) -> None:
    code = r"""
#include <stdio.h>
#include <string.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <arpa/inet.h>
int main(void) {
    int s = socket(AF_INET, SOCK_STREAM, 0);
    struct sockaddr_in a; memset(&a, 0, sizeof a);
    a.sin_family = AF_INET; a.sin_port = htons(80);
    inet_pton(AF_INET, "1.1.1.1", &a.sin_addr);
    puts(connect(s, (struct sockaddr *)&a, sizeof a) == 0 ? "connected" : "ok");
    return 0;
}
"""
    verdict, log = _run_c(runner, code)

    assert verdict == Verdict.AC, log


def test_cannot_read_root_only_files_or_write_outside_job(runner: DockerSandboxRunner) -> None:
    code = r"""
#include <stdio.h>
int main(void) {
    FILE *shadow = fopen("/etc/shadow", "r");
    FILE *bin = fopen("/usr/bin/evil", "w");
    puts(shadow == NULL && bin == NULL ? "ok" : "escaped");
    return 0;
}
"""
    verdict, log = _run_c(runner, code)

    assert verdict == Verdict.AC, log


def test_huge_file_write_is_stopped(runner: DockerSandboxRunner) -> None:
    code = r"""
#include <stdio.h>
#include <string.h>
int main(void) {
    char buf[1 << 16]; memset(buf, 'x', sizeof buf);
    FILE *f = fopen("/job/big.bin", "w");
    for (int i = 0; i < 1024; i++) fwrite(buf, 1, sizeof buf, f);  /* 64MB 시도 */
    fclose(f);
    puts("ok");
    return 0;
}
"""
    verdict, log = _run_c(runner, code)

    assert verdict == Verdict.RE
    assert "File size limit exceeded" in log


def test_java_heap_exhaustion_is_memory_limited(runner: DockerSandboxRunner) -> None:
    assignment = _c_assignment()
    assignment.languages = [Language.JAVA]
    code = (
        "import java.util.*; public class Main { public static void main(String[] a){"
        " List<long[]> xs = new ArrayList<>(); for(;;) xs.add(new long[1 << 20]); } }"
    )

    result = judge(assignment, runner.run(assignment, Language.JAVA, code))[0]

    assert result.verdict == Verdict.MLE
    assert "OutOfMemoryError" in (result.stderr or "")


def test_java_stack_overflow_is_runtime_error(runner: DockerSandboxRunner) -> None:
    assignment = _c_assignment()
    assignment.languages = [Language.JAVA]
    code = (
        "public class Main { static int f(int n){ return f(n + 1) + 1; }"
        " public static void main(String[] a){ f(0); } }"
    )

    result = judge(assignment, runner.run(assignment, Language.JAVA, code))[0]

    assert result.verdict == Verdict.RE
    assert "StackOverflowError" in (result.stderr or "")
