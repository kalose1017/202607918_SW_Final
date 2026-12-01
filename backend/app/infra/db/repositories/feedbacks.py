from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.entities import Feedback, Review
from app.domain.enums import FeedbackStatus
from app.domain.errors import ConflictError, NotFoundError
from app.infra.db import mappers
from app.infra.db.models import FeedbackModel, ReviewModel


class SqlFeedbackRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, feedback: Feedback) -> Feedback:
        row = mappers.feedback_to_model(feedback)
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError(
                "같은 버전의 피드백이 이미 있거나 제출 정보가 올바르지 않습니다.",
                code="FEEDBACK_CONFLICT",
            ) from exc
        feedback.id = row.id
        return feedback

    def get(self, feedback_id: int) -> Feedback | None:
        row = self._session.get(FeedbackModel, feedback_id)
        return mappers.feedback_to_entity(row) if row else None

    def list_by_submission(self, submission_id: int) -> list[Feedback]:
        rows = self._session.scalars(
            select(FeedbackModel)
            .where(FeedbackModel.submission_id == submission_id)
            .order_by(FeedbackModel.version)
        )
        return [mappers.feedback_to_entity(row) for row in rows]

    def latest_for_submission(self, submission_id: int) -> Feedback | None:
        row = self._session.scalars(
            select(FeedbackModel)
            .where(FeedbackModel.submission_id == submission_id)
            .order_by(FeedbackModel.version.desc())
            .limit(1)
        ).first()
        return mappers.feedback_to_entity(row) if row else None

    def list_by_status(self, status: FeedbackStatus) -> list[Feedback]:
        rows = self._session.scalars(
            select(FeedbackModel)
            .where(FeedbackModel.status == status.value)
            .order_by(FeedbackModel.id)
        )
        return [mappers.feedback_to_entity(row) for row in rows]

    def save(self, feedback: Feedback) -> None:
        if feedback.id is None:
            raise NotFoundError("저장되지 않은 피드백입니다.")
        row = self._session.get(FeedbackModel, feedback.id)
        if row is None:
            raise NotFoundError("피드백을 찾을 수 없습니다.", code="FEEDBACK_NOT_FOUND")
        row.content_json = feedback.content
        row.model = feedback.model
        row.confidence = feedback.confidence
        row.verification_json = feedback.verification
        row.status = feedback.status.value
        row.published_at = feedback.published_at
        self._session.flush()


class SqlReviewRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, review: Review) -> Review:
        row = mappers.review_to_model(review)
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError("검토 정보가 올바르지 않습니다.", code="REVIEW_CONFLICT") from exc
        review.id = row.id
        return review

    def list_by_feedback(self, feedback_id: int) -> list[Review]:
        rows = self._session.scalars(
            select(ReviewModel)
            .where(ReviewModel.feedback_id == feedback_id)
            .order_by(ReviewModel.id)
        )
        return [mappers.review_to_entity(row) for row in rows]
