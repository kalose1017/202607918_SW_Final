"""가상 샘플 데이터 정의. 실제 개인정보와 기관 자료는 사용하지 않습니다. (NFR-06)

- 사용자: 이름과 아이디 모두 임의로 만든 가상 값입니다.
- 과제 5개: 모범 답안, 테스트케이스(공개·히든), 오류를 심은 변형 코드(평가 세트)
- 기대 출력은 파이썬 함수로 계산해 항상 모범 답안과 일치하도록 만듭니다.
"""

import math
from dataclasses import dataclass, field
from datetime import UTC, datetime

from app.domain.enums import ErrorType, Language, ReviewMode

SEED_BASE_TIME = datetime(2026, 12, 1, 0, 0, 0, tzinfo=UTC)
SAMPLE_PASSWORD = "password1234"  # 가상 계정 공통 비밀번호(개발용 샘플)

ADMIN = ("admin01", "가상 관리자")
INSTRUCTORS = [("prof01", "가상 교수 1"), ("prof02", "가상 교수 2")]
STUDENTS = [(f"student{n:02d}", f"가상 학생 {n:02d}") for n in range(1, 21)]
EVAL_STUDENT = ("eval01", "가상 평가용 학생")

COURSES = [
    # (코드, 제목, 담당 교수 아이디, 수강 학생 번호 범위)
    ("CS101", "가상 프로그래밍 실습", "prof01", range(1, 21)),
    ("CS102", "가상 자료구조 실습", "prof02", range(11, 21)),
]


@dataclass(frozen=True)
class CaseSpec:
    name: str
    input_data: str
    expected_output: str
    weight: int
    is_hidden: bool


@dataclass(frozen=True)
class Variant:
    """모범 답안에서 오류 하나를 심은 변형. 평가 세트와 샘플 제출물에 사용합니다."""

    key: str
    error_type: ErrorType
    root_cause: str
    evidence: str
    find: str
    replace: str


@dataclass(frozen=True)
class AssignmentSpec:
    key: str
    title: str
    description: str
    language: Language
    allowed_languages: list[Language]
    reference_solution: str
    cases: list[CaseSpec]
    variants: list[Variant]
    review_mode: ReviewMode = ReviewMode.AUTO
    time_limit_ms: int = 2000
    memory_limit_mb: int = 256
    max_attempts: int = 5
    due_at: datetime = field(default_factory=lambda: datetime(2027, 1, 15, 14, 59, 59, tzinfo=UTC))


def apply_variant(source: str, variant: Variant) -> str:
    """모범 답안에 변형을 적용합니다. 바꿀 부분이 정확히 한 곳이 아니면 오류를 냅니다."""
    count = source.count(variant.find)
    if count != 1:
        raise ValueError(f"변형 '{variant.key}': 대상 문자열이 {count}번 나타납니다.")
    return source.replace(variant.find, variant.replace)


def _cases(
    inputs: list[str], outputs: list[str], weights: list[int], public_count: int = 2
) -> list[CaseSpec]:
    if not len(inputs) == len(outputs) == len(weights):
        raise ValueError("입력·출력·배점의 개수가 다릅니다.")
    if sum(weights) != 100:
        raise ValueError("배점의 합은 100이어야 합니다.")
    cases = []
    for index, (input_data, output, weight) in enumerate(
        zip(inputs, outputs, weights, strict=True)
    ):
        hidden = index >= public_count
        label = f"히든 {index - public_count + 1}" if hidden else f"공개 {index + 1}"
        cases.append(CaseSpec(label, input_data, output, weight, hidden))
    return cases


# ═════════════ 과제 1 (Java): 두 수의 합 ═════════════

A1_SOURCE = """
import java.util.Scanner;

public class Main {
    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);
        long a = sc.nextLong();
        long b = sc.nextLong();
        System.out.println(a + b);
    }
}
""".lstrip("\n")

_A1_PAIRS = [
    (1, 2),
    (-5, 3),
    (2_000_000_000, 2_000_000_000),
    (-7, -8),
    (0, 0),
    (123456789, 987654321),
]

A1_VARIANTS = [
    Variant(
        "operator_minus",
        ErrorType.WRONG_ANSWER,
        "덧셈(+) 대신 뺄셈(-) 연산자를 사용했습니다.",
        "expected output differs from actual output",
        "System.out.println(a + b);",
        "System.out.println(a - b);",
    ),
    Variant(
        "int_cast_overflow",
        ErrorType.WRONG_ANSWER,
        "합을 int로 형변환해 int 범위를 넘는 값이 잘못 출력됩니다(정수 오버플로).",
        "expected output differs from actual output",
        "System.out.println(a + b);",
        "System.out.println((int) (a + b));",
    ),
    Variant(
        "output_prefix",
        ErrorType.WRONG_ANSWER,
        "출력 형식 오류: 정답 앞에 불필요한 문자열을 함께 출력했습니다.",
        "expected output differs from actual output",
        "System.out.println(a + b);",
        'System.out.println("Answer: " + (a + b));',
    ),
    Variant(
        "input_not_read",
        ErrorType.WRONG_ANSWER,
        "두 번째 정수를 입력에서 읽지 않고 0으로 고정했습니다.",
        "expected output differs from actual output",
        "long b = sc.nextLong();",
        "long b = 0;",
    ),
    Variant(
        "abs_misuse",
        ErrorType.WRONG_ANSWER,
        "Math.abs를 사용해 음수 입력이 양수로 바뀌어 합이 틀립니다.",
        "expected output differs from actual output",
        "System.out.println(a + b);",
        "System.out.println(Math.abs(a) + Math.abs(b));",
    ),
    Variant(
        "missing_semicolon",
        ErrorType.COMPILE_ERROR,
        "문장 끝의 세미콜론(;)이 빠졌습니다.",
        "';' expected",
        "long b = sc.nextLong();",
        "long b = sc.nextLong()",
    ),
    Variant(
        "undeclared_variable",
        ErrorType.COMPILE_ERROR,
        "선언하지 않은 변수 c를 사용했습니다.",
        "cannot find symbol",
        "System.out.println(a + b);",
        "System.out.println(a + c);",
    ),
    Variant(
        "type_mismatch",
        ErrorType.COMPILE_ERROR,
        "long 값을 String 변수에 대입했습니다(타입 불일치).",
        "incompatible types",
        "long a = sc.nextLong();",
        "String a = sc.nextLong();",
    ),
    Variant(
        "missing_import",
        ErrorType.COMPILE_ERROR,
        "java.util.Scanner를 import하지 않았습니다.",
        "cannot find symbol",
        "import java.util.Scanner;\n\n",
        "",
    ),
    Variant(
        "division_by_zero",
        ErrorType.RUNTIME_ERROR,
        "0으로 나누는 연산(a - a)이 있어 ArithmeticException이 발생합니다.",
        "ArithmeticException",
        "long b = sc.nextLong();",
        "long b = sc.nextLong() / (a - a);",
    ),
    Variant(
        "array_index_out_of_bounds",
        ErrorType.RUNTIME_ERROR,
        "길이 1인 배열의 인덱스 2에 접근해 ArrayIndexOutOfBoundsException이 발생합니다.",
        "ArrayIndexOutOfBoundsException",
        "System.out.println(a + b);",
        "long[] values = new long[1];\n        values[2] = a + b;\n        System.out.println(values[2]);",
    ),
    Variant(
        "null_reference",
        ErrorType.RUNTIME_ERROR,
        "Scanner를 null로 두어 NullPointerException이 발생합니다.",
        "NullPointerException",
        "Scanner sc = new Scanner(System.in);",
        "Scanner sc = null;",
    ),
    Variant(
        "infinite_loop",
        ErrorType.TIME_LIMIT,
        "종료 조건이 없는 반복문(while (a == a))이 끝나지 않습니다.",
        "time limit exceeded",
        "System.out.println(a + b);",
        "while (a == a) {\n            b++;\n        }\n        System.out.println(a + b);",
    ),
]

# ═════════════ 과제 2 (Java): 팩토리얼 ═════════════

A2_SOURCE = """
import java.util.Scanner;

public class Main {
    public static void main(String[] args) {
        Scanner sc = new Scanner(System.in);
        int n = sc.nextInt();
        long result = 1;
        for (int i = 2; i <= n; i++) {
            result *= i;
        }
        System.out.println(result);
    }
}
""".lstrip("\n")

_A2_NS = [0, 1, 5, 10, 12, 13, 20]

A2_VARIANTS = [
    Variant(
        "loop_bound_exclusive",
        ErrorType.WRONG_ANSWER,
        "반복 조건을 i < n으로 써서 마지막 곱셈(n)이 빠집니다.",
        "expected output differs from actual output",
        "i <= n",
        "i < n",
    ),
    Variant(
        "wrong_initial_value",
        ErrorType.WRONG_ANSWER,
        "곱셈의 초기값을 1이 아니라 0으로 두어 결과가 항상 0입니다.",
        "expected output differs from actual output",
        "long result = 1;",
        "long result = 0;",
    ),
    Variant(
        "int_overflow",
        ErrorType.WRONG_ANSWER,
        "결과를 int로 선언해 13! 이상에서 정수 오버플로가 발생합니다.",
        "expected output differs from actual output",
        "long result = 1;",
        "int result = 1;",
    ),
    Variant(
        "add_instead_of_multiply",
        ErrorType.WRONG_ANSWER,
        "곱셈(*=) 대신 덧셈(+=)을 사용했습니다.",
        "expected output differs from actual output",
        "result *= i;",
        "result += i;",
    ),
    Variant(
        "zero_special_case",
        ErrorType.WRONG_ANSWER,
        "n이 0일 때 1이 아니라 0을 출력하도록 잘못 처리했습니다.",
        "expected output differs from actual output",
        "long result = 1;",
        "if (n == 0) {\n            System.out.println(0);\n            return;\n        }\n        long result = 1;",
    ),
    Variant(
        "output_prefix",
        ErrorType.WRONG_ANSWER,
        "출력 형식 오류: 결과 앞에 불필요한 문자열을 함께 출력했습니다.",
        "expected output differs from actual output",
        "System.out.println(result);",
        'System.out.println("Result: " + result);',
    ),
    Variant(
        "missing_semicolon",
        ErrorType.COMPILE_ERROR,
        "문장 끝의 세미콜론(;)이 빠졌습니다.",
        "';' expected",
        "result *= i;",
        "result *= i",
    ),
    Variant(
        "undeclared_variable",
        ErrorType.COMPILE_ERROR,
        "선언하지 않은 변수 j를 사용했습니다.",
        "cannot find symbol",
        "result *= i;",
        "result *= j;",
    ),
    Variant(
        "missing_brace",
        ErrorType.COMPILE_ERROR,
        "for 문의 닫는 중괄호(})가 빠졌습니다.",
        "reached end of file while parsing",
        "            result *= i;\n        }\n",
        "            result *= i;\n",
    ),
    Variant(
        "type_mismatch",
        ErrorType.COMPILE_ERROR,
        "String을 int 변수에 대입했습니다(nextLine 반환 타입).",
        "incompatible types",
        "int n = sc.nextInt();",
        "int n = sc.nextLine();",
    ),
    Variant(
        "negative_array_size",
        ErrorType.RUNTIME_ERROR,
        "크기가 n - 1인 배열을 만들어 n이 0일 때 NegativeArraySizeException이 발생합니다.",
        "NegativeArraySizeException",
        "long result = 1;",
        "int[] memo = new int[n - 1];\n        long result = 1;",
    ),
    Variant(
        "loop_without_increment",
        ErrorType.TIME_LIMIT,
        "반복문에서 i를 증가시키지 않아 반복이 끝나지 않습니다.",
        "time limit exceeded",
        "i <= n; i++)",
        "i <= n; )",
    ),
    Variant(
        "null_reference",
        ErrorType.RUNTIME_ERROR,
        "Scanner를 null로 두어 NullPointerException이 발생합니다.",
        "NullPointerException",
        "Scanner sc = new Scanner(System.in);",
        "Scanner sc = null;",
    ),
]

# ═════════════ 과제 3 (C): 배열의 최댓값 ═════════════

A3_SOURCE = r"""
#include <stdio.h>

int main(void) {
    int n;
    scanf("%d", &n);
    int arr[1000];
    for (int i = 0; i < n; i++) {
        scanf("%d", &arr[i]);
    }
    int max = arr[0];
    for (int i = 1; i < n; i++) {
        if (arr[i] > max) {
            max = arr[i];
        }
    }
    printf("%d\n", max);
    return 0;
}
""".lstrip("\n")

_A3_ARRAYS = [
    [5],
    [3, 1, 4, 1, 5],
    [-3, -1, -7, -2],
    [10, 9, 8, 7, 6, 5],
    [1, 2, 3, 4, 5, 6, 99],
    [-1, 0, 1],
]

A3_VARIANTS = [
    Variant(
        "wrong_initial_max",
        ErrorType.WRONG_ANSWER,
        "최댓값의 초기값을 0으로 두어 모든 값이 음수일 때 틀립니다.",
        "expected output differs from actual output",
        "int max = arr[0];",
        "int max = 0;",
    ),
    Variant(
        "reversed_comparison",
        ErrorType.WRONG_ANSWER,
        "비교 방향이 반대(<)라 최솟값을 구합니다.",
        "expected output differs from actual output",
        "arr[i] > max",
        "arr[i] < max",
    ),
    Variant(
        "skips_last_element",
        ErrorType.WRONG_ANSWER,
        "반복 범위를 n - 1까지만 돌아 마지막 원소를 확인하지 않습니다.",
        "expected output differs from actual output",
        "for (int i = 1; i < n; i++)",
        "for (int i = 1; i < n - 1; i++)",
    ),
    Variant(
        "loop_starts_late",
        ErrorType.WRONG_ANSWER,
        "반복을 i = 2부터 시작해 두 번째 원소를 확인하지 않습니다.",
        "expected output differs from actual output",
        "for (int i = 1; i < n; i++)",
        "for (int i = 2; i < n; i++)",
    ),
    Variant(
        "output_prefix",
        ErrorType.WRONG_ANSWER,
        "출력 형식 오류: 결과 앞에 불필요한 문자열(max=)을 출력했습니다.",
        "expected output differs from actual output",
        'printf("%d\\n", max);',
        'printf("max=%d\\n", max);',
    ),
    Variant(
        "index_instead_of_value",
        ErrorType.WRONG_ANSWER,
        "최댓값이 아니라 그 원소의 인덱스(i)를 저장했습니다.",
        "expected output differs from actual output",
        "max = arr[i];",
        "max = i;",
    ),
    Variant(
        "missing_semicolon",
        ErrorType.COMPILE_ERROR,
        "printf 문 끝의 세미콜론(;)이 빠졌습니다.",
        "expected ';'",
        'printf("%d\\n", max);',
        'printf("%d\\n", max)',
    ),
    Variant(
        "undeclared_variable",
        ErrorType.COMPILE_ERROR,
        "선언하지 않은 변수 maxValue를 사용했습니다.",
        "undeclared",
        "arr[i] > max",
        "arr[i] > maxValue",
    ),
    Variant(
        "missing_paren",
        ErrorType.COMPILE_ERROR,
        "scanf 호출의 닫는 괄호())가 빠졌습니다.",
        "expected ')'",
        'scanf("%d", &n);',
        'scanf("%d", &n;',
    ),
    Variant(
        "missing_brace",
        ErrorType.COMPILE_ERROR,
        "main 함수의 닫는 중괄호(})가 빠졌습니다.",
        "expected declaration or statement at end of input",
        "    return 0;\n}\n",
        "    return 0;\n",
    ),
    Variant(
        "out_of_bounds_index",
        ErrorType.RUNTIME_ERROR,
        "배열 범위를 크게 벗어난 인덱스에 접근해 세그멘테이션 오류가 발생합니다.",
        "Segmentation fault",
        'scanf("%d", &arr[i]);',
        'scanf("%d", &arr[i + 100000000]);',
    ),
    Variant(
        "null_dereference",
        ErrorType.RUNTIME_ERROR,
        "NULL 포인터를 역참조해 세그멘테이션 오류가 발생합니다.",
        "Segmentation fault",
        'scanf("%d", &n);',
        'scanf("%d", &n);\n    int *p = NULL;\n    *p = n;',
    ),
    Variant(
        "loop_without_increment",
        ErrorType.TIME_LIMIT,
        "반복문에서 i를 증가시키지 않아 반복이 끝나지 않습니다.",
        "time limit exceeded",
        "for (int i = 1; i < n; i++)",
        "for (int i = 1; i < n; )",
    ),
]

# ═════════════ 과제 4 (C): 문자열 뒤집기 ═════════════

A4_SOURCE = r"""
#include <stdio.h>
#include <string.h>

int main(void) {
    char s[101];
    scanf("%100s", s);
    int len = (int)strlen(s);
    for (int i = len - 1; i >= 0; i--) {
        putchar(s[i]);
    }
    putchar('\n');
    return 0;
}
""".lstrip("\n")

_A4_STRINGS = [
    "a",
    "abc",
    "Hello",
    "programming",
    "abcdefghijklmnopqrstuvwxyz",
    "x" * 50 + "y" * 50,
]

A4_VARIANTS = [
    Variant(
        "loop_excludes_first",
        ErrorType.WRONG_ANSWER,
        "반복 조건을 i > 0으로 써서 첫 글자가 출력되지 않습니다.",
        "expected output differs from actual output",
        "i >= 0",
        "i > 0",
    ),
    Variant(
        "starts_past_end",
        ErrorType.WRONG_ANSWER,
        "시작 인덱스를 len으로 두어 널 문자(\\0)가 먼저 출력됩니다.",
        "expected output differs from actual output",
        "int i = len - 1;",
        "int i = len;",
    ),
    Variant(
        "prints_forward",
        ErrorType.WRONG_ANSWER,
        "문자열을 뒤집지 않고 앞에서부터 그대로 출력합니다.",
        "expected output differs from actual output",
        "for (int i = len - 1; i >= 0; i--)",
        "for (int i = 0; i < len; i++)",
    ),
    Variant(
        "extra_character",
        ErrorType.WRONG_ANSWER,
        "출력 형식 오류: 결과 뒤에 불필요한 문자(!)를 출력했습니다.",
        "expected output differs from actual output",
        "putchar('\\n');",
        "putchar('!');\n    putchar('\\n');",
    ),
    Variant(
        "input_truncated",
        ErrorType.WRONG_ANSWER,
        "입력 폭을 %3s로 제한해 4글자 이상 문자열이 잘립니다.",
        "expected output differs from actual output",
        "%100s",
        "%3s",
    ),
    Variant(
        "shifted_characters",
        ErrorType.WRONG_ANSWER,
        "출력 문자에 1을 더해 다른 문자가 출력됩니다.",
        "expected output differs from actual output",
        "putchar(s[i]);",
        "putchar(s[i] + 1);",
    ),
    Variant(
        "missing_semicolon",
        ErrorType.COMPILE_ERROR,
        "putchar 문 끝의 세미콜론(;)이 빠졌습니다.",
        "expected ';'",
        "putchar(s[i]);",
        "putchar(s[i])",
    ),
    Variant(
        "undeclared_variable",
        ErrorType.COMPILE_ERROR,
        "선언하지 않은 변수 str을 사용했습니다.",
        "undeclared",
        "strlen(s)",
        "strlen(str)",
    ),
    Variant(
        "missing_brace",
        ErrorType.COMPILE_ERROR,
        "main 함수의 닫는 중괄호(})가 빠졌습니다.",
        "expected declaration or statement at end of input",
        "    return 0;\n}\n",
        "    return 0;\n",
    ),
    Variant(
        "missing_paren",
        ErrorType.COMPILE_ERROR,
        "scanf 호출의 닫는 괄호())가 빠졌습니다.",
        "expected ')'",
        'scanf("%100s", s);',
        'scanf("%100s", s;',
    ),
    Variant(
        "null_dereference",
        ErrorType.RUNTIME_ERROR,
        "마지막 줄바꿈 대신 NULL 포인터를 역참조해 세그멘테이션 오류가 발생합니다.",
        "Segmentation fault",
        "putchar('\\n');",
        "putchar(*(volatile char *)0);",
    ),
    Variant(
        "out_of_bounds_index",
        ErrorType.RUNTIME_ERROR,
        "배열 범위를 크게 벗어난 인덱스에 접근해 세그멘테이션 오류가 발생합니다.",
        "Segmentation fault",
        "putchar(s[i]);",
        "putchar(s[i + 100000000]);",
    ),
    Variant(
        "infinite_loop",
        ErrorType.TIME_LIMIT,
        "종료되지 않는 while 반복문이 먼저 실행됩니다.",
        "time limit exceeded",
        "int len = (int)strlen(s);",
        "volatile int guard = 1;\n    while (guard) {\n    }\n    int len = (int)strlen(s);",
    ),
]

# ═════════════ 과제 5 (C++): 소수의 개수 ═════════════

A5_SOURCE = """
#include <iostream>
#include <vector>

int main() {
    int n;
    std::cin >> n;
    std::vector<bool> is_prime(n + 1, true);
    is_prime[0] = false;
    if (n >= 1) {
        is_prime[1] = false;
    }
    for (int i = 2; i * i <= n; i++) {
        if (is_prime[i]) {
            for (int j = i * i; j <= n; j += i) {
                is_prime[j] = false;
            }
        }
    }
    int count = 0;
    for (int i = 2; i <= n; i++) {
        if (is_prime[i]) {
            count++;
        }
    }
    std::cout << count << std::endl;
    return 0;
}
""".lstrip("\n")

_A5_NS = [2, 10, 25, 100, 9973, 100000]


def _prime_count(n: int) -> int:
    sieve = [True] * (n + 1)
    sieve[0:2] = [False, False][: min(2, n + 1)]
    for i in range(2, math.isqrt(n) + 1):
        if sieve[i]:
            for j in range(i * i, n + 1, i):
                sieve[j] = False
    return sum(sieve)


A5_VARIANTS = [
    Variant(
        "count_excludes_n",
        ErrorType.WRONG_ANSWER,
        "개수를 세는 반복 조건이 i < n이라 n 자신이 소수일 때 빠집니다.",
        "expected output differs from actual output",
        "for (int i = 2; i <= n; i++)",
        "for (int i = 2; i < n; i++)",
    ),
    Variant(
        "sieve_bound_exclusive",
        ErrorType.WRONG_ANSWER,
        "체 반복 조건이 i * i < n이라 n이 소수의 제곱일 때(예: 9, 25) 합성수를 지우지 못합니다.",
        "expected output differs from actual output",
        "i * i <= n",
        "i * i < n",
    ),
    Variant(
        "two_not_prime",
        ErrorType.WRONG_ANSWER,
        "2를 소수가 아닌 것으로 처리해 개수가 하나 적습니다.",
        "expected output differs from actual output",
        "is_prime[0] = false;",
        "is_prime[0] = false;\n    is_prime[2] = false;",
    ),
    Variant(
        "count_starts_at_one",
        ErrorType.WRONG_ANSWER,
        "개수의 초기값을 0이 아니라 1로 두었습니다.",
        "expected output differs from actual output",
        "int count = 0;",
        "int count = 1;",
    ),
    Variant(
        "step_too_large",
        ErrorType.WRONG_ANSWER,
        "배수를 지우는 간격이 i + 1이라 일부 합성수가 남습니다.",
        "expected output differs from actual output",
        "j += i",
        "j += i + 1",
    ),
    Variant(
        "output_prefix",
        ErrorType.WRONG_ANSWER,
        "출력 형식 오류: 결과 앞에 불필요한 문자열(count: )을 출력했습니다.",
        "expected output differs from actual output",
        "std::cout << count << std::endl;",
        'std::cout << "count: " << count << std::endl;',
    ),
    Variant(
        "missing_semicolon",
        ErrorType.COMPILE_ERROR,
        "int count = 0 문장 끝의 세미콜론(;)이 빠졌습니다.",
        "expected ',' or ';'",
        "int count = 0;",
        "int count = 0",
    ),
    Variant(
        "undeclared_variable",
        ErrorType.COMPILE_ERROR,
        "선언하지 않은 변수 cnt를 사용했습니다.",
        "was not declared",
        "count++;",
        "cnt++;",
    ),
    Variant(
        "missing_include",
        ErrorType.COMPILE_ERROR,
        "<vector> 헤더를 include하지 않았습니다.",
        "'vector' is not a member of 'std'",
        "#include <vector>\n",
        "",
    ),
    Variant(
        "missing_brace",
        ErrorType.COMPILE_ERROR,
        "main 함수의 닫는 중괄호(})가 빠졌습니다.",
        "expected '}' at end of input",
        "    return 0;\n}\n",
        "    return 0;\n",
    ),
    Variant(
        "at_out_of_range",
        ErrorType.RUNTIME_ERROR,
        "at()으로 범위를 벗어난 인덱스에 접근해 out_of_range 예외가 발생합니다.",
        "out_of_range",
        "is_prime[j] = false;",
        "is_prime.at(j + n) = false;",
    ),
    Variant(
        "null_dereference",
        ErrorType.RUNTIME_ERROR,
        "nullptr를 역참조해 세그멘테이션 오류가 발생합니다.",
        "Segmentation fault",
        "std::cin >> n;",
        "std::cin >> n;\n    int* p = nullptr;\n    *p = n;",
    ),
    Variant(
        "zero_step",
        ErrorType.TIME_LIMIT,
        "배수를 지우는 간격이 0이라 안쪽 반복이 끝나지 않습니다.",
        "time limit exceeded",
        "j += i",
        "j += 0",
    ),
]

# ═════════════ 과제 목록 ═════════════

ASSIGNMENTS = [
    AssignmentSpec(
        key="A1",
        title="두 수의 합",
        description=(
            "두 정수 a, b가 공백으로 구분되어 한 줄로 주어집니다. a + b를 출력하세요.\n"
            "(-2,000,000,000 ≤ a, b ≤ 2,000,000,000, 합이 int 범위를 넘을 수 있습니다.)"
        ),
        language=Language.JAVA,
        allowed_languages=[Language.JAVA, Language.C, Language.CPP],
        reference_solution=A1_SOURCE,
        cases=_cases(
            [f"{a} {b}\n" for a, b in _A1_PAIRS],
            [f"{a + b}\n" for a, b in _A1_PAIRS],
            [10, 10, 20, 20, 20, 20],
        ),
        variants=A1_VARIANTS,
    ),
    AssignmentSpec(
        key="A2",
        title="팩토리얼",
        description="정수 n(0 ≤ n ≤ 20)이 주어집니다. n!을 출력하세요. (0! = 1)",
        language=Language.JAVA,
        allowed_languages=[Language.JAVA],
        reference_solution=A2_SOURCE,
        cases=_cases(
            [f"{n}\n" for n in _A2_NS],
            [f"{math.factorial(n)}\n" for n in _A2_NS],
            [10, 10, 15, 15, 15, 15, 20],
        ),
        variants=A2_VARIANTS,
    ),
    AssignmentSpec(
        key="A3",
        title="배열의 최댓값",
        description=(
            "첫 줄에 정수의 개수 n(1 ≤ n ≤ 1000), 둘째 줄에 n개의 정수가 주어집니다. "
            "가장 큰 값을 출력하세요. (정수는 음수일 수 있습니다.)"
        ),
        language=Language.C,
        allowed_languages=[Language.C, Language.CPP],
        reference_solution=A3_SOURCE,
        cases=_cases(
            [f"{len(arr)}\n{' '.join(map(str, arr))}\n" for arr in _A3_ARRAYS],
            [f"{max(arr)}\n" for arr in _A3_ARRAYS],
            [10, 15, 15, 20, 20, 20],
        ),
        variants=A3_VARIANTS,
    ),
    AssignmentSpec(
        key="A4",
        title="문자열 뒤집기",
        description="공백 없는 영문 문자열 s(길이 1~100)가 주어집니다. s를 뒤집어 출력하세요.",
        language=Language.C,
        allowed_languages=[Language.C],
        reference_solution=A4_SOURCE,
        cases=_cases(
            [f"{s}\n" for s in _A4_STRINGS],
            [f"{s[::-1]}\n" for s in _A4_STRINGS],
            [10, 15, 15, 20, 20, 20],
        ),
        variants=A4_VARIANTS,
    ),
    AssignmentSpec(
        key="A5",
        title="소수의 개수",
        description="정수 N(2 ≤ N ≤ 100,000)이 주어집니다. N 이하의 소수가 몇 개인지 출력하세요.",
        language=Language.CPP,
        allowed_languages=[Language.CPP],
        reference_solution=A5_SOURCE,
        cases=_cases(
            [f"{n}\n" for n in _A5_NS],
            [f"{_prime_count(n)}\n" for n in _A5_NS],
            [10, 10, 20, 20, 20, 20],
        ),
        variants=A5_VARIANTS,
        review_mode=ReviewMode.ALL,  # 전수 검토 과제(사람 확인 단계 시연용)
    ),
]
