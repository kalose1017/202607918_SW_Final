"""Docker 채점기 단위 테스트. 실제 Docker 대신 가짜 클라이언트를 씁니다.

실제 컨테이너로 확인하는 테스트는 tests/sandbox/ (pytest -m external)에 있습니다.
"""

import io
import json
import tarfile
from typing import Any

import pytest
from docker.errors import APIError
from requests.exceptions import ReadTimeout

from app.domain.entities import Assignment
from app.domain.enums import Language, Verdict
from app.infra.sandbox.docker_runner import (
    RUNNER_UID,
    DockerSandboxRunner,
    SandboxError,
    build_job_archive,
    overall_timeout_s,
    parse_driver_output,
)
from tests.factories import make_assignment, make_test_case


def _assignment() -> Assignment:
    cases = [make_test_case("공개 1"), make_test_case("히든 1", is_hidden=True)]
    for i, case in enumerate(cases, start=1):
        case.id = i
    return make_assignment(1, test_cases=cases)


DRIVER_OK = json.dumps(
    {
        "compiled": True,
        "compile_output": "",
        "outcomes": [
            {"id": 1, "stdout": "3\n", "stderr": "", "time_ms": 4, "failure": None},
            {
                "id": 2,
                "stdout": "",
                "stderr": "[judge] Segmentation fault",
                "time_ms": 2,
                "failure": "RE",
            },
        ],
    }
).encode()


# ───────── 순수 함수


def test_job_archive_contains_job_source_and_inputs_owned_by_runner() -> None:
    raw = build_job_archive(_assignment(), Language.C, "int main(){}")

    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        members = {m.name: m for m in tar.getmembers()}
        job = json.loads(tar.extractfile("job.json").read())  # type: ignore[union-attr]
        source = tar.extractfile("main.c").read()  # type: ignore[union-attr]

    assert set(members) == {"in", "job.json", "main.c", "in/1.txt", "in/2.txt"}
    assert {m.uid for m in members.values()} == {RUNNER_UID}
    assert job["language"] == "C"
    assert job["cases"] == [{"id": 1, "input": "in/1.txt"}, {"id": 2, "input": "in/2.txt"}]
    assert source == b"int main(){}"


def test_java_source_file_name_is_main_java() -> None:
    raw = build_job_archive(_assignment(), Language.JAVA, "class Main {}")

    with tarfile.open(fileobj=io.BytesIO(raw)) as tar:
        assert "Main.java" in tar.getnames()


def test_overall_timeout_grows_with_cases() -> None:
    small = overall_timeout_s(make_assignment(1, test_cases=[make_test_case()]))
    large = overall_timeout_s(_assignment())

    assert large > small > 30


def test_parse_driver_output_maps_failures() -> None:
    result = parse_driver_output(DRIVER_OK)

    assert result.compiled is True
    assert [o.failure for o in result.outcomes] == [None, Verdict.RE]
    assert result.outcomes[0].stdout == "3\n"


@pytest.mark.parametrize("raw", [b"", b"not json", b'{"compiled": true}', b"\xff\xfe"])
def test_parse_driver_output_rejects_broken_output(raw: bytes) -> None:
    with pytest.raises(SandboxError):
        parse_driver_output(raw)


# ───────── 컨테이너 수명 주기 (가짜 클라이언트)


class FakeContainer:
    def __init__(self, wait_result: Any = None, oom: bool = False, logs: bytes = DRIVER_OK) -> None:
        self.id = "fake"
        self.attrs = {"State": {"OOMKilled": oom}}
        self._wait_result = wait_result if wait_result is not None else {"StatusCode": 0}
        self._logs = logs
        self.actions: list[str] = []
        self.archive: bytes = b""

    def put_archive(self, path: str, data: bytes) -> bool:
        self.actions.append(f"put:{path}")
        self.archive = data
        return True

    def start(self) -> None:
        self.actions.append("start")

    def wait(self, timeout: float) -> dict[str, int]:
        self.actions.append("wait")
        if isinstance(self._wait_result, Exception):
            raise self._wait_result
        return self._wait_result

    def kill(self) -> None:
        self.actions.append("kill")

    def reload(self) -> None:
        pass

    def logs(self, stdout: bool = True, stderr: bool = True) -> bytes:
        return self._logs if stdout else b"driver crashed"

    def remove(self, force: bool = False) -> None:
        self.actions.append("remove")


class FakeContainers:
    def __init__(self, container: FakeContainer | None, error: Exception | None = None) -> None:
        self._container = container
        self._error = error
        self.create_kwargs: dict[str, Any] = {}

    def create(self, image: str, **kwargs: Any) -> FakeContainer:
        if self._error:
            raise self._error
        self.create_kwargs = {"image": image, **kwargs}
        assert self._container is not None
        return self._container


class FakeClient:
    def __init__(self, containers: FakeContainers) -> None:
        self.containers = containers


def _runner(containers: FakeContainers) -> DockerSandboxRunner:
    return DockerSandboxRunner("sandbox:test", client_factory=lambda: FakeClient(containers))  # type: ignore[arg-type,return-value]


def test_run_creates_isolated_container_and_always_removes_it() -> None:
    container = FakeContainer()
    containers = FakeContainers(container)

    result = _runner(containers).run(_assignment(), Language.C, "int main(){}")

    options = containers.create_kwargs
    assert options["network_mode"] == "none"
    assert options["cap_drop"] == ["ALL"]
    assert options["security_opt"] == ["no-new-privileges"]
    assert options["user"] == f"{RUNNER_UID}:{RUNNER_UID}"
    assert options["pids_limit"] == 64
    assert options["mem_limit"] == options["memswap_limit"]
    assert container.actions == ["put:/job", "start", "wait", "remove"]
    assert [o.failure for o in result.outcomes] == [None, Verdict.RE]


def test_run_overall_timeout_kills_and_reports_tle() -> None:
    container = FakeContainer(wait_result=ReadTimeout())

    result = _runner(FakeContainers(container)).run(_assignment(), Language.C, "x")

    assert {o.failure for o in result.outcomes} == {Verdict.TLE}
    assert container.actions[-2:] == ["kill", "remove"]


def test_run_oom_killed_reports_mle() -> None:
    container = FakeContainer(wait_result={"StatusCode": 137}, oom=True)

    result = _runner(FakeContainers(container)).run(_assignment(), Language.JAVA, "x")

    assert {o.failure for o in result.outcomes} == {Verdict.MLE}


def test_run_driver_crash_raises_sandbox_error_and_removes_container() -> None:
    container = FakeContainer(wait_result={"StatusCode": 1}, logs=b"")

    with pytest.raises(SandboxError):
        _runner(FakeContainers(container)).run(_assignment(), Language.C, "x")

    assert container.actions[-1] == "remove"


def test_run_create_failure_raises_sandbox_error() -> None:
    containers = FakeContainers(None, error=APIError("image not found"))

    with pytest.raises(SandboxError):
        _runner(containers).run(_assignment(), Language.C, "x")
