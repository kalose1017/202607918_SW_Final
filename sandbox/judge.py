"""채점 샌드박스 안에서 실행되는 드라이버 (M4).

/job/job.json과 소스 파일, 입력 파일을 읽어 컴파일하고 테스트마다 실행한 뒤,
결과를 JSON 한 개로 표준 출력에 씁니다. 정답 비교는 하지 않습니다(백엔드 채점 서비스 담당).

컨테이너 밖에서 걸어 두는 제한: 네트워크 없음, 권한 없는 사용자, 모든 capability 제거,
프로세스 수·메모리·CPU 제한. 여기서는 프로세스 단위로 시간·파일 크기·주소 공간을 더 제한합니다.

job.json 형식:
{"language": "JAVA|C|CPP", "time_limit_ms": 2000, "memory_limit_mb": 256,
 "cases": [{"id": 1, "input": "in/1.txt"}]}
"""

import contextlib
import json
import os
import resource
import signal
import subprocess
import sys
import time

JOB_DIR = "/job"
COMPILE_TIMEOUT_S = 20
OUTPUT_LIMIT = 1 << 20  # 표준 출력 1MB를 넘으면 출력 초과(OLE)
FILE_SIZE_LIMIT = 16 << 20  # 학생 프로세스가 쓸 수 있는 파일 하나의 최대 크기
STDERR_KEEP = 4_000
COMPILE_KEEP = 10_000
JAVA_TIME_FACTOR = 2  # JVM 시작 시간을 고려해 Java는 시간 제한을 2배 + 1초로 둡니다.
JAVA_EXTRA_MS = 1_000

SOURCE_FILE = {"JAVA": "Main.java", "C": "main.c", "CPP": "main.cpp"}
COMPILE_CMD = {
    # -g: 디버그 정보를 넣어 예외 메시지가 "<local1>" 대신 실제 변수 이름을 보여 줍니다.
    "JAVA": ["javac", "-g", "-encoding", "UTF-8", "-J-Xmx256m", "Main.java"],
    "C": ["gcc", "-O2", "-std=c11", "-o", "main", "main.c", "-lm"],
    "CPP": ["g++", "-O2", "-std=c++17", "-o", "main", "main.cpp"],
}


def run_command(language, memory_mb):
    if language == "JAVA":
        return ["java", f"-Xmx{memory_mb}m", "-Xss64m", "-XX:+UseSerialGC", "-cp", ".", "Main"]
    return ["./main"]


def time_limit_ms(language, limit_ms):
    if language == "JAVA":
        return limit_ms * JAVA_TIME_FACTOR + JAVA_EXTRA_MS
    return limit_ms


def child_limits(language, memory_mb):
    """자식 프로세스가 시작되기 직전에 적용할 제한."""

    def apply():
        os.setsid()  # 시간 초과 시 프로세스 그룹 전체를 종료하기 위해
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_SIZE_LIMIT, FILE_SIZE_LIMIT))
        if language != "JAVA":  # JVM은 가상 주소 공간을 크게 잡으므로 -Xmx로 제한합니다.
            limit = (memory_mb + 64) << 20
            resource.setrlimit(resource.RLIMIT_AS, (limit, limit))
            resource.setrlimit(resource.RLIMIT_STACK, (limit, limit))

    return apply


def read_text(path, keep=None):
    with open(path, "rb") as f:
        data = f.read() if keep is None else f.read(keep + 1)
    text = data.decode("utf-8", errors="replace")
    if keep is not None and len(text) > keep:
        text = text[:keep] + "\n…(생략)"
    return text


def compile_source(language):
    try:
        done = subprocess.run(
            COMPILE_CMD[language],
            cwd=JOB_DIR,
            capture_output=True,
            timeout=COMPILE_TIMEOUT_S,
            check=False,
            # 컴파일러 메시지를 ASCII 따옴표·영어로 고정해 결과를 재현 가능하게 합니다.
            env={**os.environ, "LC_ALL": "C", "LANG": "C"},
        )
    except subprocess.TimeoutExpired:
        return False, "컴파일 시간이 초과되었습니다."
    output = (done.stdout + done.stderr).decode("utf-8", errors="replace")[:COMPILE_KEEP]
    return done.returncode == 0, output


def wait_with_timeout(pid, timeout_s):
    """자식이 끝날 때까지 기다리며 (상태, 자원 사용량, 시간 초과 여부)를 돌려줍니다."""
    deadline = time.monotonic() + timeout_s
    while True:
        waited_pid, status, usage = os.wait4(pid, os.WNOHANG)
        if waited_pid == pid:
            return status, usage, False
        if time.monotonic() >= deadline:
            with contextlib.suppress(ProcessLookupError):
                os.killpg(pid, signal.SIGKILL)
            _, status, usage = os.wait4(pid, 0)
            return status, usage, True
        time.sleep(0.002)


SIGNAL_NAMES = {
    signal.SIGSEGV: "Segmentation fault",
    signal.SIGABRT: "Aborted",
    signal.SIGFPE: "Floating point exception",
    signal.SIGBUS: "Bus error",
    signal.SIGKILL: "Killed",
    signal.SIGXFSZ: "File size limit exceeded",
}


def judge_note(failure, status, limit_ms, memory_mb):
    """오류 로그에 덧붙일 채점기 메시지. AI 피드백의 근거 대조에도 쓰입니다."""
    if failure == "TLE":
        return f"[judge] time limit exceeded ({limit_ms} ms)"
    if failure == "OLE":
        return f"[judge] output limit exceeded ({OUTPUT_LIMIT} bytes)"
    if failure == "MLE":
        return f"[judge] memory limit exceeded ({memory_mb} MB)"
    if failure == "RE" and os.WIFSIGNALED(status):
        number = os.WTERMSIG(status)
        return f"[judge] {SIGNAL_NAMES.get(number, 'Killed by signal')} (signal {number})"
    if failure == "RE":
        return f"[judge] exit code {os.WEXITSTATUS(status)}"
    return ""


def run_case(language, case, limit_ms, memory_mb, index):
    out_path = f"/tmp/out_{index}"
    err_path = f"/tmp/err_{index}"
    with (
        open(os.path.join(JOB_DIR, case["input"]), "rb") as stdin,
        open(out_path, "wb") as stdout,
        open(err_path, "wb") as stderr,
    ):
        started = time.monotonic()
        process = subprocess.Popen(
            run_command(language, memory_mb),
            cwd=JOB_DIR,
            stdin=stdin,
            stdout=stdout,
            stderr=stderr,
            preexec_fn=child_limits(language, memory_mb),
        )
        status, usage, timed_out = wait_with_timeout(process.pid, limit_ms / 1000)
        elapsed_ms = int((time.monotonic() - started) * 1000)
    process.returncode = 0  # wait4로 이미 회수했으므로 Popen이 다시 기다리지 않게 합니다.

    stderr_text = read_text(err_path, STDERR_KEEP)
    out_size = os.path.getsize(out_path)
    stdout_text = read_text(out_path, OUTPUT_LIMIT)
    max_rss_kb = usage.ru_maxrss
    exit_code = os.WEXITSTATUS(status) if os.WIFEXITED(status) else -os.WTERMSIG(status)

    failure = None
    if timed_out:
        failure = "TLE"
    elif out_size > OUTPUT_LIMIT:
        failure = "OLE"  # 표준 출력이 너무 큼(다른 파일을 크게 쓰다 막힌 경우는 아래 RE)
    elif "OutOfMemoryError" in stderr_text or "std::bad_alloc" in stderr_text:
        failure = "MLE"
    elif language != "JAVA" and (
        max_rss_kb > memory_mb * 1024 or (exit_code != 0 and max_rss_kb > memory_mb * 1024 * 0.9)
    ):
        # JVM은 힙 밖 메모리도 크게 쓰므로 Java는 OutOfMemoryError로만 판단합니다.
        failure = "MLE"
    elif exit_code != 0:
        failure = "RE"
    for path in (out_path, err_path):
        os.remove(path)
    note = judge_note(failure, status, limit_ms, memory_mb)
    if note:
        stderr_text = f"{stderr_text}\n{note}".strip()
    return {
        "id": case["id"],
        "stdout": stdout_text if failure != "OLE" else "",
        "stderr": stderr_text,
        "time_ms": elapsed_ms,
        "failure": failure,
        "exit_code": exit_code,
    }


def main():
    with open(os.path.join(JOB_DIR, "job.json"), encoding="utf-8") as f:
        job = json.load(f)
    language = job["language"]
    memory_mb = int(job["memory_limit_mb"])
    limit_ms = time_limit_ms(language, int(job["time_limit_ms"]))

    compiled, compile_output = compile_source(language)
    outcomes = []
    if compiled:
        for index, case in enumerate(job["cases"]):
            outcomes.append(run_case(language, case, limit_ms, memory_mb, index))
    json.dump(
        {"compiled": compiled, "compile_output": compile_output, "outcomes": outcomes},
        sys.stdout,
        ensure_ascii=False,
    )
    sys.stdout.flush()


if __name__ == "__main__":
    main()
