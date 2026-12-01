"""UnitOfWork 구현: 유스케이스 하나가 세션(트랜잭션) 하나를 사용합니다. (코딩 규칙 6.5)"""

from types import TracebackType
from typing import Self

from sqlalchemy.orm import Session, sessionmaker

from app.infra.db.repositories.assignments import SqlAssignmentRepository
from app.infra.db.repositories.courses import SqlCourseRepository
from app.infra.db.repositories.evaluations import SqlEvaluationRepository
from app.infra.db.repositories.feedbacks import SqlFeedbackRepository, SqlReviewRepository
from app.infra.db.repositories.submissions import SqlSubmissionRepository
from app.infra.db.repositories.users import SqlUserRepository


class SqlAlchemyUnitOfWork:
    """with 블록을 벗어날 때 commit하지 않은 변경은 자동으로 되돌립니다."""

    users: SqlUserRepository
    courses: SqlCourseRepository
    assignments: SqlAssignmentRepository
    submissions: SqlSubmissionRepository
    feedbacks: SqlFeedbackRepository
    reviews: SqlReviewRepository
    evaluations: SqlEvaluationRepository

    def __init__(self, session_factory: sessionmaker[Session]) -> None:
        self._session_factory = session_factory
        self._session: Session | None = None

    def __enter__(self) -> Self:
        session = self._session_factory()
        self._session = session
        self.users = SqlUserRepository(session)
        self.courses = SqlCourseRepository(session)
        self.assignments = SqlAssignmentRepository(session)
        self.submissions = SqlSubmissionRepository(session)
        self.feedbacks = SqlFeedbackRepository(session)
        self.reviews = SqlReviewRepository(session)
        self.evaluations = SqlEvaluationRepository(session)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        session = self._require_session()
        try:
            session.rollback()  # commit된 변경은 영향을 받지 않고, 남은 변경만 되돌립니다.
        finally:
            session.close()
            self._session = None

    def commit(self) -> None:
        self._require_session().commit()

    def rollback(self) -> None:
        self._require_session().rollback()

    def _require_session(self) -> Session:
        if self._session is None:
            raise RuntimeError("UnitOfWork는 with 블록 안에서만 사용할 수 있습니다.")
        return self._session
