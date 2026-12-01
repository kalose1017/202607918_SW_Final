"""가상 데이터를 DB에 넣습니다. 여러 번 실행해도 같은 결과가 되도록 이미 있는 항목은 건너뜁니다."""

from collections import Counter
from dataclasses import dataclass, field
from datetime import timedelta

from sqlalchemy.orm import Session, sessionmaker

from app.domain.entities import (
    Assignment,
    Course,
    EvalCase,
    Submission,
    TestCase,
    User,
    build_user,
)
from app.domain.enums import Role, SubmissionStatus
from app.infra.db.uow import SqlAlchemyUnitOfWork
from app.infra.security import hash_password
from seed.catalog import (
    ADMIN,
    ASSIGNMENTS,
    COURSES,
    EVAL_STUDENT,
    INSTRUCTORS,
    SAMPLE_PASSWORD,
    SEED_BASE_TIME,
    STUDENTS,
    AssignmentSpec,
    apply_variant,
)

DEMO_COURSE_CODE = COURSES[0][0]


@dataclass
class SeedReport:
    created: Counter[str] = field(default_factory=Counter)
    existing: Counter[str] = field(default_factory=Counter)

    def _count(self, kind: str, was_created: bool) -> None:
        (self.created if was_created else self.existing)[kind] += 1


def seed_database(session_factory: sessionmaker[Session], *, hash_rounds: int = 12) -> SeedReport:
    """가상 사용자, 과목, 과제, 샘플 제출물, 평가 세트를 만듭니다. 이미 있는 항목은 그대로 둡니다."""
    report = SeedReport()
    with SqlAlchemyUnitOfWork(session_factory) as uow:
        users = _seed_users(uow, report, hash_rounds)
        course_ids = _seed_courses(uow, report, users)
        assignment_ids = _seed_assignments(uow, report, course_ids[DEMO_COURSE_CODE])
        _seed_demo_submissions(uow, report, users, assignment_ids)
        _seed_eval_set(uow, report, users[EVAL_STUDENT[0]], assignment_ids)
        uow.commit()
    return report


def _seed_users(uow: SqlAlchemyUnitOfWork, report: SeedReport, hash_rounds: int) -> dict[str, int]:
    plan: list[tuple[str, str, Role]] = [(*ADMIN, Role.ADMIN)]
    plan += [(username, name, Role.INSTRUCTOR) for username, name in INSTRUCTORS]
    plan += [(username, name, Role.STUDENT) for username, name in STUDENTS]
    plan.append((*EVAL_STUDENT, Role.STUDENT))

    ids: dict[str, int] = {}
    for username, name, role in plan:
        existing = uow.users.get_by_username(username)
        if existing is not None:
            ids[username] = existing.id or 0
            report._count("users", False)
            continue
        user: User = build_user(
            id=None,
            username=username,
            password_hash=hash_password(SAMPLE_PASSWORD, rounds=hash_rounds),
            name=name,
            role=role,
            created_at=SEED_BASE_TIME,
        )
        ids[username] = uow.users.add(user).id or 0
        report._count("users", True)
    return ids


def _seed_courses(
    uow: SqlAlchemyUnitOfWork, report: SeedReport, users: dict[str, int]
) -> dict[str, int]:
    course_ids: dict[str, int] = {}
    for code, title, instructor_username, student_numbers in COURSES:
        course = uow.courses.get_by_code(code)
        if course is None:
            course = uow.courses.add(
                Course(id=None, code=code, title=title, instructor_id=users[instructor_username])
            )
            report._count("courses", True)
        else:
            report._count("courses", False)
        course_id = course.id or 0
        course_ids[code] = course_id
        for number in student_numbers:
            student_id = users[f"student{number:02d}"]
            if uow.courses.is_enrolled(course_id, student_id):
                report._count("enrollments", False)
            else:
                uow.courses.enroll(course_id, student_id, SEED_BASE_TIME)
                report._count("enrollments", True)
    return course_ids


def _seed_assignments(
    uow: SqlAlchemyUnitOfWork, report: SeedReport, course_id: int
) -> dict[str, int]:
    existing_by_title = {a.title: a for a in uow.assignments.list_for_course(course_id)}
    ids: dict[str, int] = {}
    for spec in ASSIGNMENTS:
        found = existing_by_title.get(spec.title)
        if found is not None:
            ids[spec.key] = found.id or 0
            report._count("assignments", False)
            continue
        assignment = uow.assignments.add(_to_assignment(spec, course_id))
        ids[spec.key] = assignment.id or 0
        report._count("assignments", True)
        report.created["test_cases"] += len(spec.cases)
    return ids


def _to_assignment(spec: AssignmentSpec, course_id: int) -> Assignment:
    return Assignment(
        id=None,
        course_id=course_id,
        title=spec.title,
        description=spec.description,
        languages=spec.allowed_languages,
        time_limit_ms=spec.time_limit_ms,
        memory_limit_mb=spec.memory_limit_mb,
        max_attempts=spec.max_attempts,
        due_at=spec.due_at,
        review_mode=spec.review_mode,
        reference_solution=spec.reference_solution,
        test_cases=[
            TestCase(
                id=None,
                assignment_id=None,
                name=case.name,
                input_data=case.input_data,
                expected_output=case.expected_output,
                weight=case.weight,
                is_hidden=case.is_hidden,
            )
            for case in spec.cases
        ],
    )


def _demo_plan() -> list[tuple[int, AssignmentSpec, int]]:
    """(학생 번호, 과제, 변형 번호) 목록. 변형 번호 0은 모범 답안, 1~13은 오류를 심은 코드입니다."""
    plan: list[tuple[int, AssignmentSpec, int]] = []
    first, *others = ASSIGNMENTS
    variant_count = len(first.variants) + 1
    plan += [(n, first, (n - 1) % variant_count) for n in range(1, 21)]
    for spec in others:
        plan += [(n, spec, (n * 2 - 2) % (len(spec.variants) + 1)) for n in range(1, 6)]
    return plan


def _seed_demo_submissions(
    uow: SqlAlchemyUnitOfWork,
    report: SeedReport,
    users: dict[str, int],
    assignment_ids: dict[str, int],
) -> None:
    for offset, (number, spec, variant_no) in enumerate(_demo_plan()):
        source = (
            spec.reference_solution
            if variant_no == 0
            else apply_variant(spec.reference_solution, spec.variants[variant_no - 1])
        )
        created = _ensure_submission(
            uow,
            student_id=users[f"student{number:02d}"],
            assignment_id=assignment_ids[spec.key],
            attempt_no=1,
            spec=spec,
            source=source,
            submitted_at=SEED_BASE_TIME + timedelta(hours=1, minutes=offset),
        )
        report._count("demo_submissions", created[1])


def _seed_eval_set(
    uow: SqlAlchemyUnitOfWork,
    report: SeedReport,
    eval_student_id: int,
    assignment_ids: dict[str, int],
) -> None:
    offset = 0
    for spec in ASSIGNMENTS:
        for attempt_no, variant in enumerate(spec.variants, start=1):
            offset += 1
            submission, created = _ensure_submission(
                uow,
                student_id=eval_student_id,
                assignment_id=assignment_ids[spec.key],
                attempt_no=attempt_no,
                spec=spec,
                source=apply_variant(spec.reference_solution, variant),
                submitted_at=SEED_BASE_TIME + timedelta(hours=2, minutes=offset),
            )
            report._count("eval_submissions", created)
            if uow.evaluations.get_case_by_submission(submission.id or 0) is None:
                uow.evaluations.add_case(
                    EvalCase(
                        id=None,
                        submission_id=submission.id or 0,
                        expected_error_type=variant.error_type,
                        expected_root_cause=variant.root_cause,
                        expected_evidence=variant.evidence,
                    )
                )
                report._count("eval_cases", True)
            else:
                report._count("eval_cases", False)


def _ensure_submission(
    uow: SqlAlchemyUnitOfWork,
    *,
    student_id: int,
    assignment_id: int,
    attempt_no: int,
    spec: AssignmentSpec,
    source: str,
    submitted_at,  # noqa: ANN001 - datetime
) -> tuple[Submission, bool]:
    for existing in uow.submissions.list_by_student(student_id, assignment_id):
        if existing.attempt_no == attempt_no:
            return existing, False
    submission = uow.submissions.add(
        Submission(
            id=None,
            assignment_id=assignment_id,
            student_id=student_id,
            language=spec.language,
            source_code=source,
            status=SubmissionStatus.QUEUED,
            attempt_no=attempt_no,
            submitted_at=submitted_at,
        )
    )
    return submission, True
