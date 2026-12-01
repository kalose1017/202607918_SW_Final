"""Docker 샌드박스 채점기 (M4, NFR-01).

제출마다 일회용 컨테이너를 만들어 sandbox/judge.py 드라이버로 컴파일·실행하고,
드라이버가 표준 출력으로 돌려준 JSON을 RunResult로 바꿉니다. 컨테이너는 항상 지웁니다.

격리 설정
- 네트워크 없음(network_mode="none"), 권한 없는 사용자(uid 10001)
- 모든 Linux capability 제거, 권한 상승 금지(no-new-privileges)
- 프로세스 수·메모리(스왑 포함)·CPU 제한, 전체 실행 시간 제한
"""

import io
import json
import logging
import tarfile
from collections.abc import Callable
from typing import Any

import docker
from docker.errors import DockerException
from docker.models.containers import Container
from requests.exceptions import ConnectionError as RequestsConnectionError
from requests.exceptions import ReadTimeout

from app.domain.entities import Assignment
from app.domain.enums import Language, Verdict
from app.domain.ports import CaseOutcome, RunResult

logger = logging.getLogger(__name__)

RUNNER_UID = 10001
SOURCE_FILE = {Language.JAVA: "Main.java", Language.C: "main.c", Language.CPP: "main.cpp"}
PIDS_LIMIT = 64
# 컴파일러·JVM·드라이버가 쓰는 몫. 학생 프로그램의 메모리 제한은 드라이버가 프로세스 단위로 겁니다.
MEMORY_OVERHEAD_MB = {Language.JAVA: 640, Language.C: 256, Language.CPP: 320}
COMPILE_BUDGET_S = 30
EXTRA_BUDGET_S = 15


class SandboxError(RuntimeError):
    """채점 환경 문제(드라이버 출력 이상 등). 학생 코드의 잘못이 아닙니다."""


def build_job_archive(assignment: Assignment, language: Language, source_code: str) -> bytes:
    """컨테이너의 /job에 넣을 tar 묶음(job.json, 소스, 입력 파일)을 만듭니다."""
    job = {
        "language": language.value,
        "time_limit_ms": assignment.time_limit_ms,
        "memory_limit_mb": assignment.memory_limit_mb,
        "cases": [{"id": c.id, "input": f"in/{c.id}.txt"} for c in assignment.test_cases],
    }
    files = {
        "job.json": json.dumps(job).encode("utf-8"),
        SOURCE_FILE[language]: source_code.encode("utf-8"),
    }
    for case in assignment.test_cases:
        files[f"in/{case.id}.txt"] = case.input_data.encode("utf-8")

    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w") as tar:
        folder = tarfile.TarInfo("in")
        folder.type = tarfile.DIRTYPE
        folder.mode = 0o755
        folder.uid = folder.gid = RUNNER_UID
        tar.addfile(folder)
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            info.mode = 0o644
            info.uid = info.gid = RUNNER_UID
            tar.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def overall_timeout_s(assignment: Assignment) -> float:
    """컨테이너 전체 실행 시간 상한. Java 기준(시간 제한 2배 + 1초)으로 넉넉히 잡습니다."""
    per_case = (assignment.time_limit_ms * 2 + 1000) / 1000 + 0.5
    return COMPILE_BUDGET_S + per_case * len(assignment.test_cases) + EXTRA_BUDGET_S


def parse_driver_output(raw: bytes) -> RunResult:
    try:
        data: dict[str, Any] = json.loads(raw.decode("utf-8"))
        outcomes = [
            CaseOutcome(
                test_case_id=int(o["id"]),
                stdout=str(o["stdout"]),
                stderr=str(o["stderr"]),
                time_ms=int(o["time_ms"]),
                failure=Verdict(o["failure"]) if o["failure"] else None,
            )
            for o in data["outcomes"]
        ]
        return RunResult(
            compiled=bool(data["compiled"]),
            compile_output=str(data["compile_output"]),
            outcomes=outcomes,
        )
    except (UnicodeDecodeError, ValueError, KeyError, TypeError) as exc:
        raise SandboxError(f"채점 드라이버 출력을 해석하지 못했습니다: {raw[:200]!r}") from exc


def _all_failed(assignment: Assignment, failure: Verdict, message: str) -> RunResult:
    return RunResult(
        compiled=True,
        compile_output="",
        outcomes=[
            CaseOutcome(c.id or 0, "", message, None, failure) for c in assignment.test_cases
        ],
    )


class DockerSandboxRunner:
    """CodeRunner 포트의 Docker 구현."""

    def __init__(
        self,
        image: str,
        cpus: float = 1.0,
        client_factory: Callable[[], docker.DockerClient] = docker.from_env,
    ) -> None:
        self._image = image
        self._cpus = cpus
        self._client_factory = client_factory
        self._client: docker.DockerClient | None = None

    def _docker(self) -> docker.DockerClient:
        if self._client is None:
            self._client = self._client_factory()
        return self._client

    def run(self, assignment: Assignment, language: Language, source_code: str) -> RunResult:
        memory_mb = assignment.memory_limit_mb + MEMORY_OVERHEAD_MB[language]
        try:
            container: Container = self._docker().containers.create(
                self._image,
                command=["python3", "/opt/judge/judge.py"],
                user=f"{RUNNER_UID}:{RUNNER_UID}",
                working_dir="/job",
                network_mode="none",
                cap_drop=["ALL"],
                security_opt=["no-new-privileges"],
                pids_limit=PIDS_LIMIT,
                mem_limit=f"{memory_mb}m",
                memswap_limit=f"{memory_mb}m",
                nano_cpus=int(self._cpus * 1_000_000_000),
                labels={"app": "sw-final-sandbox"},
            )
        except DockerException as exc:
            raise SandboxError(f"샌드박스 컨테이너를 만들지 못했습니다: {exc}") from exc
        try:
            return self._execute(container, assignment, language, source_code)
        finally:
            try:
                container.remove(force=True)
            except DockerException:
                logger.warning("sandbox container cleanup failed id=%s", container.id)

    def _execute(
        self, container: Container, assignment: Assignment, language: Language, source: str
    ) -> RunResult:
        try:
            container.put_archive("/job", build_job_archive(assignment, language, source))
            container.start()
        except DockerException as exc:
            raise SandboxError(f"샌드박스를 시작하지 못했습니다: {exc}") from exc
        try:
            status = container.wait(timeout=overall_timeout_s(assignment))
        except (ReadTimeout, RequestsConnectionError):
            container.kill()
            logger.warning("sandbox overall timeout container=%s", container.id)
            return _all_failed(assignment, Verdict.TLE, "[judge] time limit exceeded (container)")
        if status.get("StatusCode") == 0:
            # 드라이버가 정상 종료했으면 드라이버의 판정을 그대로 씁니다.
            return parse_driver_output(container.logs(stdout=True, stderr=False))
        container.reload()
        if container.attrs.get("State", {}).get("OOMKilled"):
            return _all_failed(assignment, Verdict.MLE, "[judge] memory limit exceeded (container)")
        stderr = container.logs(stdout=False, stderr=True)[-500:]
        raise SandboxError(f"채점 드라이버가 비정상 종료했습니다: {status} {stderr!r}")
