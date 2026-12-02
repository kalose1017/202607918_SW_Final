"""과제별 통계와 성적 내보내기 (FR-25, FR-26).

통계는 수강생의 제출만 집계합니다(평가 세트용 계정 등 수강하지 않은 계정은 제외).
학생별 점수는 채점이 끝난 제출 중 최고점을 씁니다.
"""

import csv
import io
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from app.domain.entities import Assignment, Course, Submission, User
from app.domain.enums import FeedbackStatus, SubmissionStatus, Verdict
from app.domain.feedback import observed_error_types
from app.domain.ports import UnitOfWork
from app.services.access import ensure_can_manage_course, get_visible_assignment

SCORE_BUCKETS = [(0, 59.99, "0~59"), (60, 79.99, "60~79"), (80, 99.99, "80~99"), (100, 100, "100")]


@dataclass(frozen=True, slots=True)
class TestPassRate:
    __test__ = False

    test_case_id: int
    name: str
    is_hidden: bool
    passed: int
    total: int


@dataclass(frozen=True, slots=True)
class AssignmentStats:
    assignment: Assignment
    course: Course
    enrolled_students: int
    submitted_students: int
    submission_count: int
    graded_count: int
    average_best_score: float | None
    full_score_students: int
    score_distribution: dict[str, int]
    error_types: dict[str, int]
    test_pass_rates: list[TestPassRate]
    feedback_status: dict[str, int]
    review_pending: int


@dataclass(frozen=True, slots=True)
class GradeRow:
    username: str
    name: str
    attempts: int
    best_score: float | None
    latest_score: float | None
    last_submitted_at: datetime | None


class StatsService:
    def __init__(self, uow_factory: Callable[[], UnitOfWork]) -> None:
        self._uow_factory = uow_factory

    def assignment_stats(self, user: User, assignment_id: int) -> AssignmentStats:
        with self._uow_factory() as uow:
            assignment, course, students, submissions = self._load(uow, user, assignment_id)
            graded = [s for s in submissions if s.status == SubmissionStatus.GRADED]
            results = uow.submissions.results_for([s.id or 0 for s in graded])
            feedbacks = [uow.feedbacks.latest_for_submission(s.id or 0) for s in graded]

        best = _best_scores(graded)
        buckets = dict.fromkeys((label for *_, label in SCORE_BUCKETS), 0)
        for score in best.values():
            for low, high, label in SCORE_BUCKETS:
                if low <= score <= high:
                    buckets[label] += 1
        errors: Counter[str] = Counter()
        for submission in graded:
            observed = observed_error_types([r.verdict for r in results[submission.id or 0]])
            if observed:
                errors[observed[0].value] += 1
        rates = []
        for case in assignment.test_cases:
            verdicts = [
                r.verdict for rs in results.values() for r in rs if r.test_case_id == case.id
            ]
            rates.append(
                TestPassRate(
                    test_case_id=case.id or 0,
                    name=case.name,
                    is_hidden=case.is_hidden,
                    passed=sum(1 for v in verdicts if v == Verdict.AC),
                    total=len(verdicts),
                )
            )
        statuses = Counter(f.status.value for f in feedbacks if f is not None)
        return AssignmentStats(
            assignment=assignment,
            course=course,
            enrolled_students=len(students),
            submitted_students=len({s.student_id for s in submissions}),
            submission_count=len(submissions),
            graded_count=len(graded),
            average_best_score=round(sum(best.values()) / len(best), 2) if best else None,
            full_score_students=sum(1 for v in best.values() if v >= 100),
            score_distribution=buckets,
            error_types=dict(errors.most_common()),
            test_pass_rates=rates,
            feedback_status=dict(statuses),
            review_pending=statuses.get(FeedbackStatus.NEEDS_REVIEW.value, 0),
        )

    def grade_rows(self, user: User, assignment_id: int) -> tuple[Assignment, list[GradeRow]]:
        """수강생 전원의 성적 행(제출하지 않은 학생 포함, 아이디 순)."""
        with self._uow_factory() as uow:
            assignment, _, students, submissions = self._load(uow, user, assignment_id)
        rows: list[GradeRow] = []
        for student in sorted(students, key=lambda u: u.username):
            mine = sorted(
                (s for s in submissions if s.student_id == student.id),
                key=lambda s: (s.submitted_at, s.attempt_no),
            )
            graded = [s for s in mine if s.status == SubmissionStatus.GRADED]
            scores = [s.score for s in graded if s.score is not None]
            rows.append(
                GradeRow(
                    username=student.username,
                    name=student.name,
                    attempts=len(mine),
                    best_score=max(scores) if scores else None,
                    latest_score=graded[-1].score if graded else None,
                    last_submitted_at=mine[-1].submitted_at if mine else None,
                )
            )
        return assignment, rows

    def grades_csv(self, user: User, assignment_id: int) -> tuple[str, str]:
        """(파일 이름, CSV 내용). Excel에서 한글이 깨지지 않도록 UTF-8 BOM을 붙입니다."""
        assignment, rows = self.grade_rows(user, assignment_id)
        buffer = io.StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(
            ["아이디", "이름", "제출 횟수", "최고 점수", "최근 점수", "마지막 제출(UTC)"]
        )
        for row in rows:
            writer.writerow(
                [
                    row.username,
                    row.name,
                    row.attempts,
                    "" if row.best_score is None else row.best_score,
                    "" if row.latest_score is None else row.latest_score,
                    row.last_submitted_at.isoformat() if row.last_submitted_at else "",
                ]
            )
        return f"assignment-{assignment.id}-grades.csv", "﻿" + buffer.getvalue()

    @staticmethod
    def _load(
        uow: UnitOfWork, user: User, assignment_id: int
    ) -> tuple[Assignment, Course, list[User], list[Submission]]:
        assignment, course = get_visible_assignment(uow, user, assignment_id)
        ensure_can_manage_course(user, course)  # 학생은 통계를 볼 수 없습니다.
        student_ids = set(uow.courses.list_student_ids(course.id or 0))
        students = [u for sid in sorted(student_ids) if (u := uow.users.get(sid)) is not None]
        submissions = [
            s
            for s in uow.submissions.list_for_assignment(assignment_id)
            if s.student_id in student_ids
        ]
        return assignment, course, students, submissions


def _best_scores(graded: list[Submission]) -> dict[int, float]:
    best: dict[int, float] = {}
    for submission in graded:
        if submission.score is None:
            continue
        best[submission.student_id] = max(best.get(submission.student_id, 0.0), submission.score)
    return best
