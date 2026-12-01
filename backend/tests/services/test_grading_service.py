"""채점: 판정 규칙, 점수 계산, 큐 처리, 실패 복구 (FR-10~12 판정 부분, NFR-04, NFR-11)."""

from collections.abc import Callable
from datetime import timedelta

import pytest

from app.domain.entities import Assignment
from app.domain.enums import Language, SubmissionStatus, Verdict
from app.domain.ports import CaseOutcome, RunResult, UnitOfWork
from app.infra.sandbox.fake_runner import FakeCodeRunner
from app.services.grading_service import GradingService, compute_score, judge
from tests.factories import NOW, make_assignment, make_submission, make_test_case
from tests.fakes import FixedClock, ScriptedRunner
from tests.world import REFERENCE, World


def _assignment() -> Assignment:
    cases = [
        make_test_case("A", weight=30),
        make_test_case("B", weight=30),
        make_test_case("C", weight=40),
    ]
    for i, case in enumerate(cases, start=1):
        case.id = i
    return make_assignment(1, test_cases=cases)


def _outcome(case_id: int, stdout: str = "3\n", failure: Verdict | None = None) -> CaseOutcome:
    return CaseOutcome(test_case_id=case_id, stdout=stdout, stderr="", time_ms=5, failure=failure)


# ───────── 판정과 점수 (순수 함수)


def test_judge_compares_output_ignoring_trailing_whitespace() -> None:
    run = RunResult(
        compiled=True,
        compile_output="",
        outcomes=[_outcome(1, "3   \n\n"), _outcome(2, "4\n"), _outcome(3, failure=Verdict.TLE)],
    )

    results = judge(_assignment(), run)

    assert [r.verdict for r in results] == [Verdict.AC, Verdict.WA, Verdict.TLE]
    assert [r.points for r in results] == [30.0, 0.0, 0.0]
    assert compute_score(_assignment(), results) == 30.0


def test_judge_compile_error_marks_every_case_and_keeps_message() -> None:
    run = RunResult(compiled=False, compile_output="error: ';' expected", outcomes=[])

    results = judge(_assignment(), run)

    assert {r.verdict for r in results} == {Verdict.CE}
    assert results[0].stderr == "error: ';' expected"
    assert compute_score(_assignment(), results) == 0.0


def test_judge_missing_outcome_is_runtime_error() -> None:
    run = RunResult(compiled=True, compile_output="", outcomes=[_outcome(1), _outcome(2)])

    results = judge(_assignment(), run)

    assert results[2].verdict == Verdict.RE


def test_judge_clips_very_long_output() -> None:
    run = RunResult(
        compiled=True,
        compile_output="",
        outcomes=[_outcome(1, "x" * 50_000), _outcome(2), _outcome(3)],
    )

    results = judge(_assignment(), run)

    assert len(results[0].actual_output or "") < 11_000


def test_compute_score_without_test_cases_is_zero() -> None:
    assert compute_score(make_assignment(1, test_cases=[]), []) == 0.0


def test_judge_same_input_gives_same_result_every_time() -> None:
    """재현성(NFR-04): 같은 실행 결과는 10번 판정해도 같습니다."""
    run = RunResult(compiled=True, compile_output="", outcomes=[_outcome(1), _outcome(2, "9")])

    results = {tuple((r.verdict, r.points) for r in judge(_assignment(), run)) for _ in range(10)}

    assert len(results) == 1


# ───────── 큐 처리 (임시 DB)


@pytest.fixture
def queued(world: World, uow_factory: Callable[[], UnitOfWork]) -> int:
    with uow_factory() as uow:
        submission = make_submission(world.assignment_id, world.student1.id or 0)
        submission.source_code = REFERENCE
        uow.submissions.add(submission)
        uow.commit()
        return submission.id or 0


def _service(
    uow_factory: Callable[[], UnitOfWork], clock: FixedClock, runner: object
) -> GradingService:
    return GradingService(uow_factory, runner, clock, timeout_seconds=300)  # type: ignore[arg-type]


def test_grade_next_with_fake_runner_grades_reference_solution_full_score(
    queued: int, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    service = _service(uow_factory, clock, FakeCodeRunner())

    assert service.grade_next() == queued

    with uow_factory() as uow:
        graded = uow.submissions.get(queued)
    assert graded is not None
    assert graded.status == SubmissionStatus.GRADED
    assert graded.score == 100.0
    assert [r.verdict for r in graded.test_results] == [Verdict.AC, Verdict.AC]
    assert graded.started_at == NOW


def test_grade_next_empty_queue_returns_none(
    world: World, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    runner = ScriptedRunner(error=AssertionError("호출되면 안 됩니다"))

    assert _service(uow_factory, clock, runner).grade_next() is None
    assert runner.calls == []


def test_grade_next_runner_failure_marks_error_without_results(
    queued: int, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    service = _service(uow_factory, clock, ScriptedRunner(error=RuntimeError("docker down")))

    service.grade_next()

    with uow_factory() as uow:
        failed = uow.submissions.get(queued)
    assert failed is not None
    assert failed.status == SubmissionStatus.ERROR
    assert failed.score is None
    assert failed.test_results == []


def test_grade_next_passes_language_and_source_to_runner(
    queued: int, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    runner = ScriptedRunner(lambda a: RunResult(True, "", []))

    _service(uow_factory, clock, runner).grade_next()

    assert runner.calls == [(1, Language.JAVA, REFERENCE)]


def test_grade_processes_queue_in_submission_order(
    world: World, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    with uow_factory() as uow:
        late = make_submission(world.assignment_id, world.student1.id or 0, attempt_no=1)
        early = make_submission(
            world.assignment_id,
            world.student1.id or 0,
            attempt_no=2,
            submitted_at=NOW - timedelta(minutes=5),
        )
        uow.submissions.add(late)
        uow.submissions.add(early)
        uow.commit()
    service = _service(uow_factory, clock, FakeCodeRunner())

    assert [service.grade_next(), service.grade_next(), service.grade_next()] == [
        early.id,
        late.id,
        None,
    ]


def test_recover_stale_requeues_only_old_running_submissions(
    queued: int, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    with uow_factory() as uow:
        uow.submissions.claim_next_queued(clock.now())
        uow.commit()
    service = _service(uow_factory, clock, FakeCodeRunner())

    assert service.recover_stale() == 0
    clock.advance(seconds=301)
    assert service.recover_stale() == 1

    with uow_factory() as uow:
        recovered = uow.submissions.get(queued)
    assert recovered is not None
    assert recovered.status == SubmissionStatus.QUEUED


def test_requeue_errors_only_or_everything(
    world: World, uow_factory: Callable[[], UnitOfWork], clock: FixedClock
) -> None:
    with uow_factory() as uow:
        for attempt in (1, 2):
            uow.submissions.add(
                make_submission(world.assignment_id, world.student1.id or 0, attempt_no=attempt)
            )
        uow.commit()
    graded = _service(uow_factory, clock, FakeCodeRunner())
    graded.grade_next()
    _service(uow_factory, clock, ScriptedRunner(error=RuntimeError("down"))).grade_next()

    assert graded.requeue() == 1  # ERROR 1건
    assert graded.requeue(include_graded=True) == 1  # 남은 GRADED 1건

    with uow_factory() as uow:
        statuses = {s.status for s in uow.submissions.list_for_assignment(world.assignment_id)}
        results = uow.submissions.get(1)
    assert statuses == {SubmissionStatus.QUEUED}
    assert results is not None and results.test_results == [] and results.score is None
