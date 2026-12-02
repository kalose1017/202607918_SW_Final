"""설계서 4+1 시나리오 뷰의 핵심 시나리오 S-01~S-04 (코딩 규칙 8.1).

API → 큐 → 워커 → 피드백 → 검토 → 학생 화면까지 실제 구성 요소를 이어서 확인합니다.
기본 실행은 가짜 채점기를 쓰고, 실제 Docker 샌드박스로 확인하는 S-03은 external 표시가 있습니다.
"""

import threading
import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.bootstrap import Container
from app.domain.enums import Role
from app.domain.feedback import FeedbackContext, GeneratedFeedback
from app.services.feedback_service import FeedbackService
from app.services.feedback_verifier import FeedbackVerifier
from app.worker.main import GradingWorker
from tests.factories import NOW, make_user
from tests.world import PASSWORD, World

Login = Callable[[str], dict[str, str]]


def _container(api: TestClient) -> Container:
    container: Container = api.app.state.container  # type: ignore[attr-defined]
    return container


def _drain(worker: GradingWorker) -> None:
    """워커가 할 일이 없을 때까지 돌립니다."""
    for _ in range(500):
        if not worker.run_once():
            return
    raise AssertionError("워커가 끝나지 않습니다.")


def _submit(api: TestClient, headers: dict[str, str], assignment_id: int, code: str) -> int:
    response = api.post(
        f"/api/assignments/{assignment_id}/submissions",
        json={"language": "JAVA", "source_code": code},
        headers=headers,
    )
    assert response.status_code == 202, response.text
    return int(response.json()["id"])


def test_s01_submission_is_graded_and_verified_feedback_reaches_student(
    api: TestClient, world: World, login: Login
) -> None:
    """S-01: 제출 → 큐 → 채점 → 피드백 생성 → 자동 검증 통과 → 공개 → 학생 조회"""
    container = _container(api)
    student = login("student01")
    submission_id = _submit(api, student, world.assignment_id, "class Main {")  # 컴파일 오류

    queued = api.get(f"/api/submissions/{submission_id}", headers=student).json()
    _drain(
        GradingWorker(
            container.grading_service(), poll_seconds=0.01, feedback=container.feedback_service()
        )
    )
    graded = api.get(f"/api/submissions/{submission_id}", headers=student).json()

    assert queued["status"] == "QUEUED" and queued["feedback"] is None
    assert graded["status"] == "GRADED"
    assert graded["score"] == 0.0
    assert {r["verdict"] for r in graded["results"]} == {"CE"}
    assert graded["feedback"]["state"] == "published"
    assert graded["feedback"]["source"] == "rule_based"
    assert len(graded["feedback"]["content"]["hints"]) == 3


class _FirstFabricatesThenUnsure:
    """1차: 근거를 지어냄(검증 실패) → 2차: 근거는 맞지만 신뢰도가 낮음."""

    def __init__(self) -> None:
        self.calls = 0

    def generate(self, context: FeedbackContext, retry_notes: list[str]) -> GeneratedFeedback:
        self.calls += 1
        evidence = (
            [{"type": "log", "quote": "NullPointerException at Main.java:3", "ref": "x"}]
            if self.calls == 1
            else [{"type": "test", "quote": context.tests[0].name, "ref": context.tests[0].name}]
        )
        content: dict[str, Any] = {
            "error_type": "WRONG_ANSWER",
            "root_cause": "출력 형식이 기대와 다를 수 있습니다.",
            "evidence": evidence,
            "hints": ["출력을 비교하세요.", "main 메서드를 보세요.", "결과를 출력해 보세요."],
            "concepts": ["출력 형식"],
            "confidence": 0.55,
        }
        return GeneratedFeedback(content=content, model="scripted/s02")


def test_s02_failed_verification_is_regenerated_reviewed_and_published(
    api: TestClient, world: World, login: Login
) -> None:
    """S-02: 근거 대조 실패 → 재생성 → 신뢰도 낮음 → 검토 큐 → 교수 수정·승인 → 공개"""
    container = _container(api)
    student = login("student01")
    submission_id = _submit(api, student, world.assignment_id, "class Main {}")  # 오답
    container.grading_service().grade_next()
    generator = _FirstFabricatesThenUnsure()
    feedback = FeedbackService(container.uow, generator, FeedbackVerifier(), container.clock)
    feedback.request(submission_id)
    feedback.process_next()

    prof = login("prof01")
    queue = api.get("/api/reviews/queue", headers=prof).json()["items"]
    detail = api.get(f"/api/feedbacks/{queue[0]['feedback_id']}", headers=prof).json()
    before = api.get(f"/api/submissions/{submission_id}", headers=student).json()["feedback"]
    hints = [
        "main 메서드에서 무엇을 출력하는지 보세요.",
        "입력을 읽는지 확인하세요.",
        "두 수의 합을 출력해 보세요.",
    ]
    reviewed = api.post(
        f"/api/feedbacks/{queue[0]['feedback_id']}/review",
        json={"decision": "EDIT_APPROVE", "edited": {"hints": hints}, "comment": "힌트 구체화"},
        headers=prof,
    )
    after = api.get(f"/api/submissions/{submission_id}", headers=student).json()["feedback"]

    assert generator.calls == 2
    attempts = detail["feedback"]["verification"]["attempts"]
    assert any("evidence_grounded" in f for f in attempts[0]["failures"])
    assert attempts[1]["failures"] == []
    assert detail["feedback"]["status"] == "NEEDS_REVIEW"
    assert before["state"] == "reviewing"
    assert reviewed.status_code == 200
    assert after["state"] == "published"
    assert after["source"] == "ai_reviewed"
    assert after["content"]["hints"] == hints


def test_s03_malicious_code_is_stopped_without_harming_the_service(
    api: TestClient, world: World, login: Login
) -> None:
    """S-03(가짜 채점기 버전): 비정상 코드도 채점 흐름을 멈추지 않고 판정을 남깁니다.

    실제 격리(무한 루프·fork bomb·파일 접근 차단)는 아래 external 테스트와
    tests/sandbox/test_sandbox_external.py에서 실제 컨테이너로 확인합니다.
    """
    container = _container(api)
    student = login("student01")
    bomb = "class Main { public static void main(String[] a) { while (true) {} } }"
    submission_id = _submit(api, student, world.assignment_id, bomb)

    _drain(GradingWorker(container.grading_service(), poll_seconds=0.01))

    body = api.get(f"/api/submissions/{submission_id}", headers=student).json()
    assert body["status"] == "GRADED"
    assert api.get("/api/health").status_code == 200


@pytest.mark.external
def test_s03_real_sandbox_infinite_loop_and_file_access_are_contained(
    api: TestClient, world: World, login: Login
) -> None:
    """S-03(실제 샌드박스): 무한 루프는 시간 초과, 시스템 파일 쓰기는 막혀 런타임 오류."""
    docker = pytest.importorskip("docker")
    from app.infra.sandbox.docker_runner import DockerSandboxRunner

    # 샌드박스 테스트(tests/sandbox)와 같이 Docker나 이미지가 없으면 실패가 아니라 건너뜁니다.
    try:
        docker.from_env().images.get("sw-final-sandbox:latest")
    except Exception as exc:
        pytest.skip(f"샌드박스를 사용할 수 없습니다: {exc}")

    container = _container(api)
    student = login("student01")
    loop_id = _submit(
        api,
        student,
        world.assignment_id,
        "public class Main { public static void main(String[] a) { while (true) {} } }",
    )
    write_id = _submit(
        api,
        student,
        world.assignment_id,
        "import java.io.*; public class Main { public static void main(String[] a)"
        ' throws Exception { new FileWriter("/usr/bin/evil").write("x"); } }',
    )
    grading = container.grading_service(DockerSandboxRunner("sw-final-sandbox:latest"))
    while grading.grade_next() is not None:
        pass

    loop = api.get(f"/api/submissions/{loop_id}", headers=student).json()
    write = api.get(f"/api/submissions/{write_id}", headers=student).json()
    assert {r["verdict"] for r in loop["results"]} == {"TLE"}
    assert {r["verdict"] for r in write["results"]} == {"RE"}


def test_s04_burst_of_submissions_is_accepted_fast_and_graded_once_each(
    api: TestClient, world: World, login: Login
) -> None:
    """S-04: 마감 직전 20건 동시 제출 → 즉시 접수(202) → 워커 2개가 병렬로 빠짐없이 한 번씩 처리"""
    container = _container(api)
    with container.uow() as uow:
        for i in range(20):
            user = make_user(f"burst{i:02d}", Role.STUDENT)
            user.password_hash = container.hasher.hash(PASSWORD)
            uow.users.add(user)
            uow.courses.enroll(world.course1_id, user.id or 0, NOW)
        uow.commit()
    headers = [login(f"burst{i:02d}") for i in range(20)]

    def submit(h: dict[str, str]) -> tuple[int, float]:
        started = time.perf_counter()
        response = api.post(
            f"/api/assignments/{world.assignment_id}/submissions",
            json={"language": "JAVA", "source_code": "class Main {}"},
            headers=h,
        )
        return response.status_code, time.perf_counter() - started

    with ThreadPoolExecutor(max_workers=10) as pool:
        responses = list(pool.map(submit, headers))
    workers = [GradingWorker(container.grading_service(), poll_seconds=0.01) for _ in range(2)]
    threads = [threading.Thread(target=_drain, args=(w,)) for w in workers]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)

    assert [code for code, _ in responses] == [202] * 20
    assert max(seconds for _, seconds in responses) < 2.0  # 접수는 채점을 기다리지 않습니다.
    with container.uow() as uow:
        submissions = uow.submissions.list_for_assignment(world.assignment_id)
        results = uow.submissions.results_for([s.id or 0 for s in submissions])
    assert len(submissions) == 20
    assert {s.status.value for s in submissions} == {"GRADED"}
    assert all(len(rs) == 2 for rs in results.values())  # 중복 채점 없음(테스트 2개씩)
