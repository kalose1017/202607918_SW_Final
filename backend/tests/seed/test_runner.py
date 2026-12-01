"""시드 실행 결과와 멱등성(여러 번 실행해도 같은 결과)을 검증합니다. (M1 완료 기준)"""

from collections import Counter

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from app.domain.enums import Role, SubmissionStatus
from app.infra.db import models
from app.infra.db.uow import SqlAlchemyUnitOfWork
from app.infra.security import verify_password
from seed.__main__ import main as seed_main
from seed.catalog import ASSIGNMENTS, SAMPLE_PASSWORD
from seed.runner import SeedReport, seed_database

ROUNDS = 4  # 테스트에서는 해시 비용을 낮춥니다.


def _counts(session_factory: sessionmaker[Session]) -> dict[str, int]:
    tables = {
        "users": models.UserModel,
        "courses": models.CourseModel,
        "enrollments": models.EnrollmentModel,
        "assignments": models.AssignmentModel,
        "test_cases": models.TestCaseModel,
        "submissions": models.SubmissionModel,
        "eval_cases": models.EvalCaseModel,
    }
    with session_factory() as session:
        return {
            name: session.scalar(select(func.count()).select_from(model)) or 0
            for name, model in tables.items()
        }


@pytest.fixture
def seeded(session_factory: sessionmaker[Session]) -> SeedReport:
    return seed_database(session_factory, hash_rounds=ROUNDS)


def test_seed_creates_expected_amount_of_data(
    session_factory: sessionmaker[Session], seeded: SeedReport
) -> None:
    counts = _counts(session_factory)

    assert counts["users"] == 1 + 2 + 20 + 1  # 관리자, 교수, 학생, 평가용
    assert counts["courses"] == 2
    assert counts["enrollments"] == 20 + 10
    assert counts["assignments"] == 5
    assert counts["test_cases"] == sum(len(spec.cases) for spec in ASSIGNMENTS)
    assert counts["eval_cases"] >= 60
    assert counts["submissions"] == 40 + counts["eval_cases"]
    assert seeded.created["users"] == counts["users"]
    assert sum(seeded.existing.values()) == 0


def test_seed_is_idempotent(session_factory: sessionmaker[Session]) -> None:
    seed_database(session_factory, hash_rounds=ROUNDS)
    first = _counts(session_factory)

    second_report = seed_database(session_factory, hash_rounds=ROUNDS)

    assert _counts(session_factory) == first
    assert sum(second_report.created.values()) == 0
    assert second_report.existing["users"] == first["users"]


def test_seed_data_is_deterministic(
    session_factory: sessionmaker[Session], seeded: SeedReport
) -> None:
    """비밀번호 해시를 제외한 내용은 실행할 때마다 같아야 합니다."""
    with SqlAlchemyUnitOfWork(session_factory) as uow:
        a1 = uow.assignments.list_for_course(uow.courses.get_by_code("CS101").id or 0)  # type: ignore[union-attr]
        snapshot = [
            (
                a.title,
                a.due_at,
                [(c.name, c.input_data, c.expected_output, c.weight) for c in a.test_cases],
            )
            for a in a1
        ]
        eval_cases = [
            (c.expected_error_type, c.expected_root_cause) for c in uow.evaluations.list_cases()
        ]

    assert snapshot[0][0] == "두 수의 합"
    assert str(snapshot[0][1]) == "2027-01-15 14:59:59+00:00"
    assert len(eval_cases) >= 60


def test_all_accounts_share_sample_password_and_hash_is_stored(
    session_factory: sessionmaker[Session], seeded: SeedReport
) -> None:
    with SqlAlchemyUnitOfWork(session_factory) as uow:
        user = uow.users.get_by_username("student01")

    assert user is not None
    assert user.password_hash != SAMPLE_PASSWORD
    assert verify_password(SAMPLE_PASSWORD, user.password_hash)


def test_seed_submissions_are_queued_and_eval_submissions_belong_to_eval_student(
    session_factory: sessionmaker[Session], seeded: SeedReport
) -> None:
    with SqlAlchemyUnitOfWork(session_factory) as uow:
        eval_student = uow.users.get_by_username("eval01")
        assert eval_student is not None
        assert eval_student.role == Role.STUDENT
        eval_ids = {c.submission_id for c in uow.evaluations.list_cases()}
        statuses: Counter[SubmissionStatus] = Counter()
        for course in (uow.courses.get_by_code("CS101"),):
            assert course is not None
            for assignment in uow.assignments.list_for_course(course.id or 0):
                for submission in uow.submissions.list_for_assignment(assignment.id or 0):
                    statuses[submission.status] += 1
                    if submission.id in eval_ids:
                        assert submission.student_id == eval_student.id

    assert set(statuses) == {SubmissionStatus.QUEUED}


def test_cli_runs_with_reset_and_refuses_prod(
    database_url: str, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("DATABASE_URL", database_url)
    from app.config import get_settings

    get_settings.cache_clear()

    assert seed_main(["--hash-rounds", "4"]) == 0
    assert seed_main(["--reset", "--hash-rounds", "4"]) == 0
    output = capsys.readouterr().out
    assert "가상 데이터 준비 완료" in output

    monkeypatch.setenv("APP_ENV", "prod")
    get_settings.cache_clear()
    assert seed_main(["--hash-rounds", "4"]) == 2
