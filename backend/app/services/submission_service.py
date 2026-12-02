"""코드 제출과 제출 이력·결과 조회 (FR-07, FR-08, FR-09)."""

from collections.abc import Callable
from dataclasses import dataclass

from app.domain.entities import Assignment, Course, Feedback, Submission, User
from app.domain.enums import Language, Role, SubmissionStatus
from app.domain.errors import ForbiddenError, NotFoundError, ValidationError
from app.domain.ports import Clock, UnitOfWork
from app.services.access import (
    can_view_course,
    get_course_or_404,
    get_visible_assignment,
)

MAX_SOURCE_LENGTH = 65_536  # 제출 코드 최대 길이(문자)


@dataclass(frozen=True, slots=True)
class SubmissionView:
    """제출과 화면에 필요한 과제 정보. 결과 노출 범위는 API 계층이 역할에 따라 정합니다."""

    submission: Submission
    assignment: Assignment
    course: Course
    student: User | None = None
    feedback: Feedback | None = None  # 가장 최근 피드백(상세 조회에서만 채움)


class SubmissionService:
    def __init__(self, uow_factory: Callable[[], UnitOfWork], clock: Clock) -> None:
        self._uow_factory = uow_factory
        self._clock = clock

    def submit(
        self, user: User, assignment_id: int, language: Language, source_code: str
    ) -> SubmissionView:
        """제출을 대기열(QUEUED)에 넣습니다. 채점은 워커가 비동기로 합니다."""
        if user.role != Role.STUDENT or user.id is None:
            raise ForbiddenError("학생만 코드를 제출할 수 있습니다.", code="STUDENT_ONLY")
        if not source_code.strip():
            raise ValidationError("코드가 비어 있습니다.", code="EMPTY_SOURCE")
        if len(source_code) > MAX_SOURCE_LENGTH:
            raise ValidationError(
                f"코드는 {MAX_SOURCE_LENGTH:,}자 이하로 제출해 주세요.", code="SOURCE_TOO_LONG"
            )
        now = self._clock.now()
        with self._uow_factory() as uow:
            assignment, course = get_visible_assignment(uow, user, assignment_id)
            if language not in assignment.languages:
                raise ValidationError(
                    "이 과제에서 허용하지 않는 언어입니다.", code="LANGUAGE_NOT_ALLOWED"
                )
            if not assignment.is_open(now):
                raise ValidationError("마감된 과제입니다.", code="ASSIGNMENT_CLOSED")
            attempt_no = uow.submissions.next_attempt_no(assignment_id, user.id)
            if attempt_no > assignment.max_attempts:
                raise ValidationError(
                    f"최대 제출 횟수({assignment.max_attempts}회)를 모두 사용했습니다.",
                    code="ATTEMPTS_EXCEEDED",
                )
            submission = Submission(
                id=None,
                assignment_id=assignment_id,
                student_id=user.id,
                language=language,
                source_code=source_code,
                status=SubmissionStatus.QUEUED,
                attempt_no=attempt_no,
                submitted_at=now,
            )
            # 같은 회차가 동시에 들어오면 저장소의 유일 제약이 ConflictError로 막습니다.
            uow.submissions.add(submission)
            uow.commit()
            return SubmissionView(submission, assignment, course)

    def list_for_user(self, user: User, assignment_id: int | None = None) -> list[SubmissionView]:
        """학생은 본인 제출만, 교수는 담당 과목, 관리자는 전체 제출을 최신순으로 봅니다."""
        with self._uow_factory() as uow:
            if user.role == Role.STUDENT:
                return self._own(uow, user, assignment_id)
            if assignment_id is not None:
                assignment, course = get_visible_assignment(uow, user, assignment_id)
                pairs = [(assignment, course)]
            else:
                pairs = self._managed_assignments(uow, user)
            views: list[SubmissionView] = []
            students: dict[int, User | None] = {}
            for assignment, course in pairs:
                for submission in uow.submissions.list_for_assignment(assignment.id or 0):
                    if submission.student_id not in students:
                        students[submission.student_id] = uow.users.get(submission.student_id)
                    views.append(
                        SubmissionView(
                            submission, assignment, course, students[submission.student_id]
                        )
                    )
            views.sort(
                key=lambda v: (v.submission.submitted_at, v.submission.id or 0), reverse=True
            )
            return views

    def get_for_user(self, user: User, submission_id: int) -> SubmissionView:
        """학생은 본인 제출만 볼 수 있습니다. 볼 수 없는 제출은 404로 응답합니다."""
        with self._uow_factory() as uow:
            submission = uow.submissions.get(submission_id)
            if (
                submission is not None
                and user.role == Role.STUDENT
                and submission.student_id != user.id
            ):
                submission = None  # 남의 제출은 존재 여부도 드러내지 않습니다.
            if submission is not None:
                assignment = uow.assignments.get(submission.assignment_id)
                course = uow.courses.get(assignment.course_id) if assignment else None
                if assignment and course and can_view_course(uow, user, course):
                    student = uow.users.get(submission.student_id)
                    feedback = uow.feedbacks.latest_for_submission(submission_id)
                    return SubmissionView(submission, assignment, course, student, feedback)
        raise NotFoundError("제출을 찾을 수 없습니다.", code="SUBMISSION_NOT_FOUND")

    @staticmethod
    def _own(uow: UnitOfWork, user: User, assignment_id: int | None) -> list[SubmissionView]:
        if assignment_id is not None:
            get_visible_assignment(uow, user, assignment_id)
        views: list[SubmissionView] = []
        cache: dict[int, tuple[Assignment, Course]] = {}
        for submission in uow.submissions.list_by_student(user.id or 0, assignment_id):
            if submission.assignment_id not in cache:
                assignment = uow.assignments.get(submission.assignment_id)
                if assignment is None:
                    continue
                cache[submission.assignment_id] = (
                    assignment,
                    get_course_or_404(uow, assignment.course_id),
                )
            assignment, course = cache[submission.assignment_id]
            views.append(SubmissionView(submission, assignment, course, user))
        return views

    @staticmethod
    def _managed_assignments(uow: UnitOfWork, user: User) -> list[tuple[Assignment, Course]]:
        if user.role == Role.ADMIN:
            courses = uow.courses.list_all()
        else:
            courses = uow.courses.list_for_instructor(user.id or 0)
        return [(a, c) for c in courses for a in uow.assignments.list_for_course(c.id or 0)]
