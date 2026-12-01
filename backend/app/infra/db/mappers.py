"""도메인 엔티티와 DB 모델 사이의 변환. 변환 규칙은 이 파일에만 둡니다. (코딩 규칙 6.4)"""

from app.domain import entities as e
from app.domain.enums import (
    ErrorType,
    FeedbackStatus,
    Language,
    ReviewDecision,
    ReviewMode,
    Role,
    SubmissionStatus,
    Verdict,
)
from app.infra.db import models as m

# ───────────── 사용자·과목 ─────────────


def user_to_entity(row: m.UserModel) -> e.User:
    return e.build_user(
        id=row.id,
        username=row.username,
        password_hash=row.password_hash,
        name=row.name,
        role=Role(row.role),
        created_at=row.created_at,
    )


def user_to_model(user: e.User) -> m.UserModel:
    return m.UserModel(
        username=user.username,
        password_hash=user.password_hash,
        name=user.name,
        role=user.role.value,
        created_at=user.created_at,
    )


def course_to_entity(row: m.CourseModel) -> e.Course:
    return e.Course(id=row.id, code=row.code, title=row.title, instructor_id=row.instructor_id)


def course_to_model(course: e.Course) -> m.CourseModel:
    return m.CourseModel(code=course.code, title=course.title, instructor_id=course.instructor_id)


# ───────────── 과제·테스트케이스 ─────────────


def test_case_to_entity(row: m.TestCaseModel) -> e.TestCase:
    return e.TestCase(
        id=row.id,
        assignment_id=row.assignment_id,
        name=row.name,
        input_data=row.input_data,
        expected_output=row.expected_output,
        weight=row.weight,
        is_hidden=row.is_hidden,
    )


def test_case_to_model(case: e.TestCase, assignment_id: int) -> m.TestCaseModel:
    return m.TestCaseModel(
        assignment_id=assignment_id,
        name=case.name,
        input_data=case.input_data,
        expected_output=case.expected_output,
        weight=case.weight,
        is_hidden=case.is_hidden,
    )


def assignment_to_entity(
    row: m.AssignmentModel, test_cases: list[e.TestCase] | None = None
) -> e.Assignment:
    return e.Assignment(
        id=row.id,
        course_id=row.course_id,
        title=row.title,
        description=row.description,
        languages=[Language(value) for value in row.languages],
        time_limit_ms=row.time_limit_ms,
        memory_limit_mb=row.memory_limit_mb,
        max_attempts=row.max_attempts,
        due_at=row.due_at,
        review_mode=ReviewMode(row.review_mode),
        reference_solution=row.reference_solution,
        test_cases=test_cases or [],
    )


def assignment_to_model(assignment: e.Assignment) -> m.AssignmentModel:
    return m.AssignmentModel(
        course_id=assignment.course_id,
        title=assignment.title,
        description=assignment.description,
        languages=[language.value for language in assignment.languages],
        time_limit_ms=assignment.time_limit_ms,
        memory_limit_mb=assignment.memory_limit_mb,
        max_attempts=assignment.max_attempts,
        due_at=assignment.due_at,
        review_mode=assignment.review_mode.value,
        reference_solution=assignment.reference_solution,
    )


def apply_assignment_fields(row: m.AssignmentModel, assignment: e.Assignment) -> None:
    """수정 시 엔티티의 값을 기존 행에 덮어씁니다."""
    row.title = assignment.title
    row.description = assignment.description
    row.languages = [language.value for language in assignment.languages]
    row.time_limit_ms = assignment.time_limit_ms
    row.memory_limit_mb = assignment.memory_limit_mb
    row.max_attempts = assignment.max_attempts
    row.due_at = assignment.due_at
    row.review_mode = assignment.review_mode.value
    row.reference_solution = assignment.reference_solution


# ───────────── 제출·채점 결과 ─────────────


def test_result_to_entity(row: m.TestResultModel) -> e.TestResult:
    return e.TestResult(
        id=row.id,
        submission_id=row.submission_id,
        test_case_id=row.test_case_id,
        verdict=Verdict(row.verdict),
        actual_output=row.actual_output,
        stderr=row.stderr,
        time_ms=row.time_ms,
        points=row.points,
    )


def test_result_to_model(result: e.TestResult, submission_id: int) -> m.TestResultModel:
    return m.TestResultModel(
        submission_id=submission_id,
        test_case_id=result.test_case_id,
        verdict=result.verdict.value,
        actual_output=result.actual_output,
        stderr=result.stderr,
        time_ms=result.time_ms,
        points=result.points,
    )


def submission_to_entity(
    row: m.SubmissionModel, results: list[e.TestResult] | None = None
) -> e.Submission:
    return e.Submission(
        id=row.id,
        assignment_id=row.assignment_id,
        student_id=row.student_id,
        language=Language(row.language),
        source_code=row.source_code,
        status=SubmissionStatus(row.status),
        attempt_no=row.attempt_no,
        submitted_at=row.submitted_at,
        score=row.score,
        started_at=row.started_at,
        test_results=results or [],
    )


def submission_to_model(submission: e.Submission) -> m.SubmissionModel:
    return m.SubmissionModel(
        assignment_id=submission.assignment_id,
        student_id=submission.student_id,
        language=submission.language.value,
        source_code=submission.source_code,
        status=submission.status.value,
        score=submission.score,
        attempt_no=submission.attempt_no,
        submitted_at=submission.submitted_at,
        started_at=submission.started_at,
    )


# ───────────── 피드백·검토 ─────────────


def feedback_to_entity(row: m.FeedbackModel) -> e.Feedback:
    return e.Feedback(
        id=row.id,
        submission_id=row.submission_id,
        version=row.version,
        content=row.content_json,
        status=FeedbackStatus(row.status),
        model=row.model,
        confidence=row.confidence,
        verification=row.verification_json,
        published_at=row.published_at,
    )


def feedback_to_model(feedback: e.Feedback) -> m.FeedbackModel:
    return m.FeedbackModel(
        submission_id=feedback.submission_id,
        version=feedback.version,
        content_json=feedback.content,
        model=feedback.model,
        confidence=feedback.confidence,
        verification_json=feedback.verification,
        status=feedback.status.value,
        published_at=feedback.published_at,
    )


def review_to_entity(row: m.ReviewModel) -> e.Review:
    return e.Review(
        id=row.id,
        feedback_id=row.feedback_id,
        reviewer_id=row.reviewer_id,
        decision=ReviewDecision(row.decision),
        reviewed_at=row.reviewed_at,
        edited_content=row.edited_content,
        comment=row.comment,
    )


def review_to_model(review: e.Review) -> m.ReviewModel:
    return m.ReviewModel(
        feedback_id=review.feedback_id,
        reviewer_id=review.reviewer_id,
        decision=review.decision.value,
        edited_content=review.edited_content,
        comment=review.comment,
        reviewed_at=review.reviewed_at,
    )


# ───────────── 정확도 측정 ─────────────


def eval_case_to_entity(row: m.EvalCaseModel) -> e.EvalCase:
    return e.EvalCase(
        id=row.id,
        submission_id=row.submission_id,
        expected_error_type=ErrorType(row.expected_error_type),
        expected_root_cause=row.expected_root_cause,
        expected_evidence=row.expected_evidence,
    )


def eval_case_to_model(case: e.EvalCase) -> m.EvalCaseModel:
    return m.EvalCaseModel(
        submission_id=case.submission_id,
        expected_error_type=case.expected_error_type.value,
        expected_root_cause=case.expected_root_cause,
        expected_evidence=case.expected_evidence,
    )


def eval_run_to_entity(row: m.EvalRunModel) -> e.EvalRun:
    return e.EvalRun(
        id=row.id,
        started_at=row.started_at,
        model=row.model,
        prompt_version=row.prompt_version,
        diagnosis_accuracy=row.diagnosis_accuracy,
        citation_accuracy=row.citation_accuracy,
        leak_rate=row.leak_rate,
    )


def eval_run_to_model(run: e.EvalRun) -> m.EvalRunModel:
    return m.EvalRunModel(
        started_at=run.started_at,
        model=run.model,
        prompt_version=run.prompt_version,
        diagnosis_accuracy=run.diagnosis_accuracy,
        citation_accuracy=run.citation_accuracy,
        leak_rate=run.leak_rate,
    )


def eval_result_to_entity(row: m.EvalResultModel) -> e.EvalResult:
    return e.EvalResult(
        id=row.id,
        run_id=row.run_id,
        case_id=row.case_id,
        diagnosis_correct=row.diagnosis_correct,
        citation_valid=row.citation_valid,
        leaked=row.leaked,
    )


def eval_result_to_model(result: e.EvalResult) -> m.EvalResultModel:
    return m.EvalResultModel(
        run_id=result.run_id,
        case_id=result.case_id,
        diagnosis_correct=result.diagnosis_correct,
        citation_valid=result.citation_valid,
        leaked=result.leaked,
    )
