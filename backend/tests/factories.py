"""테스트용 엔티티 생성 도우미. 값은 모두 가상입니다."""

from datetime import UTC, datetime, timedelta

from app.domain.entities import (
    Assignment,
    Course,
    Submission,
    TestCase,
    User,
    build_user,
)
from app.domain.enums import Language, ReviewMode, Role, SubmissionStatus

NOW = datetime(2026, 12, 1, 9, 0, 0, tzinfo=UTC)


def make_user(username: str = "student01", role: Role = Role.STUDENT) -> User:
    return build_user(
        id=None,
        username=username,
        password_hash="hash-placeholder",
        name=f"가상 {username}",
        role=role,
        created_at=NOW,
    )


def make_course(instructor_id: int, code: str = "CS101") -> Course:
    return Course(id=None, code=code, title="가상 프로그래밍 실습", instructor_id=instructor_id)


def make_test_case(name: str = "공개 1", weight: int = 10, is_hidden: bool = False) -> TestCase:
    return TestCase(
        id=None,
        assignment_id=None,
        name=name,
        input_data="1 2\n",
        expected_output="3\n",
        weight=weight,
        is_hidden=is_hidden,
    )


def make_assignment(
    course_id: int,
    title: str = "두 수의 합",
    test_cases: list[TestCase] | None = None,
    due_at: datetime | None = NOW + timedelta(days=7),
) -> Assignment:
    return Assignment(
        id=None,
        course_id=course_id,
        title=title,
        description="두 정수를 더해 출력하세요.",
        languages=[Language.JAVA, Language.C],
        time_limit_ms=2000,
        memory_limit_mb=256,
        max_attempts=5,
        due_at=due_at,
        review_mode=ReviewMode.AUTO,
        reference_solution="print(a + b)",
        test_cases=test_cases if test_cases is not None else [make_test_case()],
    )


def make_submission(
    assignment_id: int,
    student_id: int,
    attempt_no: int = 1,
    status: SubmissionStatus = SubmissionStatus.QUEUED,
    submitted_at: datetime = NOW,
) -> Submission:
    return Submission(
        id=None,
        assignment_id=assignment_id,
        student_id=student_id,
        language=Language.JAVA,
        source_code="public class Main {}",
        status=status,
        attempt_no=attempt_no,
        submitted_at=submitted_at,
    )
