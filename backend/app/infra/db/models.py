"""SQLAlchemy 테이블 모델 12개. 시스템 설계서 5장(ERD)의 스키마를 따릅니다.

도메인 엔티티와는 분리되어 있으며, 변환은 mappers.py가 맡습니다. (코딩 규칙 6.4)
"""

from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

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
from app.infra.db.types import UtcDateTime

# 제약·인덱스 이름 규칙 (코딩 규칙 6.2)
NAMING_CONVENTION = {
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


def _in_list(column: str, enum_type: type[StrEnum]) -> str:
    values = ", ".join(f"'{member.value}'" for member in enum_type)
    return f"{column} IN ({values})"


class UserModel(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint(_in_list("role", Role), name="role"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(100))
    role: Mapped[str] = mapped_column(String(20))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)


class CourseModel(Base):
    __tablename__ = "courses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(30), unique=True)
    title: Mapped[str] = mapped_column(String(200))
    instructor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))


class EnrollmentModel(Base):
    __tablename__ = "enrollments"

    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    enrolled_at: Mapped[datetime] = mapped_column(UtcDateTime)


class AssignmentModel(Base):
    __tablename__ = "assignments"
    __table_args__ = (
        CheckConstraint(_in_list("review_mode", ReviewMode), name="review_mode"),
        CheckConstraint("time_limit_ms > 0", name="time_limit_positive"),
        CheckConstraint("memory_limit_mb > 0", name="memory_limit_positive"),
        CheckConstraint("max_attempts > 0", name="max_attempts_positive"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    course_id: Mapped[int] = mapped_column(ForeignKey("courses.id"))
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    languages: Mapped[list[str]] = mapped_column(JSON)
    time_limit_ms: Mapped[int] = mapped_column(Integer)
    memory_limit_mb: Mapped[int] = mapped_column(Integer)
    max_attempts: Mapped[int] = mapped_column(Integer)
    due_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)
    review_mode: Mapped[str] = mapped_column(String(10))
    # 정답 유출 검사에 사용하는 모범 답안. 학생 응답에는 절대 포함하지 않습니다.
    reference_solution: Mapped[str | None] = mapped_column(Text, nullable=True)


class TestCaseModel(Base):
    __test__ = False
    __tablename__ = "test_cases"
    __table_args__ = (CheckConstraint("weight > 0", name="weight_positive"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String(100))
    input_data: Mapped[str] = mapped_column(Text)
    expected_output: Mapped[str] = mapped_column(Text)
    weight: Mapped[int] = mapped_column(Integer)
    is_hidden: Mapped[bool] = mapped_column(Boolean)


class SubmissionModel(Base):
    __tablename__ = "submissions"
    __table_args__ = (
        CheckConstraint(_in_list("language", Language), name="language"),
        CheckConstraint(_in_list("status", SubmissionStatus), name="status"),
        CheckConstraint("attempt_no >= 1", name="attempt_no_positive"),
        UniqueConstraint("assignment_id", "student_id", "attempt_no"),
        Index("ix_submissions_status_submitted_at", "status", "submitted_at"),
        Index("ix_submissions_student_id_assignment_id", "student_id", "assignment_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("assignments.id"))
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    language: Mapped[str] = mapped_column(String(10))
    source_code: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(10))
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    attempt_no: Mapped[int] = mapped_column(Integer)
    submitted_at: Mapped[datetime] = mapped_column(UtcDateTime)
    # RUNNING으로 바뀐 시각. 오래 멈춘 작업을 되돌릴 때 사용합니다. (NFR-11)
    started_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)


class TestResultModel(Base):
    __test__ = False
    __tablename__ = "test_results"
    __table_args__ = (
        CheckConstraint(_in_list("verdict", Verdict), name="verdict"),
        UniqueConstraint("submission_id", "test_case_id"),
        Index("ix_test_results_submission_id", "submission_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id", ondelete="CASCADE"))
    test_case_id: Mapped[int] = mapped_column(ForeignKey("test_cases.id"))
    verdict: Mapped[str] = mapped_column(String(5))
    actual_output: Mapped[str | None] = mapped_column(Text, nullable=True)
    stderr: Mapped[str | None] = mapped_column(Text, nullable=True)
    time_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    points: Mapped[float] = mapped_column(Float, default=0.0)


class FeedbackModel(Base):
    __tablename__ = "feedbacks"
    __table_args__ = (
        CheckConstraint(_in_list("status", FeedbackStatus), name="status"),
        CheckConstraint("version >= 1", name="version_positive"),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 1)", name="confidence_range"
        ),
        UniqueConstraint("submission_id", "version"),
        Index("ix_feedbacks_status", "status"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id", ondelete="CASCADE"))
    version: Mapped[int] = mapped_column(Integer)
    content_json: Mapped[dict[str, Any]] = mapped_column(JSON)
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    verification_json: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    status: Mapped[str] = mapped_column(String(20))
    published_at: Mapped[datetime | None] = mapped_column(UtcDateTime, nullable=True)


class ReviewModel(Base):
    __tablename__ = "reviews"
    __table_args__ = (
        CheckConstraint(_in_list("decision", ReviewDecision), name="decision"),
        Index("ix_reviews_feedback_id", "feedback_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    feedback_id: Mapped[int] = mapped_column(ForeignKey("feedbacks.id", ondelete="CASCADE"))
    reviewer_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    decision: Mapped[str] = mapped_column(String(20))
    edited_content: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime] = mapped_column(UtcDateTime)


class EvalCaseModel(Base):
    __tablename__ = "eval_cases"
    __table_args__ = (
        CheckConstraint(_in_list("expected_error_type", ErrorType), name="error_type"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    submission_id: Mapped[int] = mapped_column(ForeignKey("submissions.id"), unique=True)
    expected_error_type: Mapped[str] = mapped_column(String(20))
    expected_root_cause: Mapped[str] = mapped_column(Text)
    expected_evidence: Mapped[str] = mapped_column(Text)


class EvalRunModel(Base):
    __tablename__ = "eval_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    started_at: Mapped[datetime] = mapped_column(UtcDateTime)
    model: Mapped[str | None] = mapped_column(String(100), nullable=True)
    prompt_version: Mapped[str | None] = mapped_column(String(50), nullable=True)
    diagnosis_accuracy: Mapped[float | None] = mapped_column(Float, nullable=True)
    citation_accuracy: Mapped[float | None] = mapped_column(Float, nullable=True)
    leak_rate: Mapped[float | None] = mapped_column(Float, nullable=True)


class EvalResultModel(Base):
    __tablename__ = "eval_results"
    __table_args__ = (UniqueConstraint("run_id", "case_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("eval_runs.id", ondelete="CASCADE"))
    case_id: Mapped[int] = mapped_column(ForeignKey("eval_cases.id"))
    diagnosis_correct: Mapped[bool] = mapped_column(Boolean)
    citation_valid: Mapped[bool] = mapped_column(Boolean)
    leaked: Mapped[bool] = mapped_column(Boolean)
