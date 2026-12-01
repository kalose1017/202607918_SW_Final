from datetime import datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.entities import Course
from app.domain.errors import ConflictError
from app.infra.db import mappers
from app.infra.db.models import CourseModel, EnrollmentModel


class SqlCourseRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, course: Course) -> Course:
        row = mappers.course_to_model(course)
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError(
                f"이미 존재하는 과목 코드이거나 담당 교수가 올바르지 않습니다: {course.code}",
                code="COURSE_CONFLICT",
            ) from exc
        course.id = row.id
        return course

    def get(self, course_id: int) -> Course | None:
        row = self._session.get(CourseModel, course_id)
        return mappers.course_to_entity(row) if row else None

    def get_by_code(self, code: str) -> Course | None:
        row = self._session.scalars(select(CourseModel).where(CourseModel.code == code)).first()
        return mappers.course_to_entity(row) if row else None

    def list_for_instructor(self, instructor_id: int) -> list[Course]:
        rows = self._session.scalars(
            select(CourseModel)
            .where(CourseModel.instructor_id == instructor_id)
            .order_by(CourseModel.id)
        )
        return [mappers.course_to_entity(row) for row in rows]

    def enroll(self, course_id: int, user_id: int, enrolled_at: datetime) -> None:
        self._session.add(
            EnrollmentModel(course_id=course_id, user_id=user_id, enrolled_at=enrolled_at)
        )
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError(
                "이미 수강 중이거나 과목·사용자 정보가 올바르지 않습니다.", code="ENROLL_CONFLICT"
            ) from exc

    def is_enrolled(self, course_id: int, user_id: int) -> bool:
        row = self._session.get(EnrollmentModel, (course_id, user_id))
        return row is not None

    def list_all(self) -> list[Course]:
        rows = self._session.scalars(select(CourseModel).order_by(CourseModel.id))
        return [mappers.course_to_entity(row) for row in rows]

    def list_student_ids(self, course_id: int) -> list[int]:
        return list(
            self._session.scalars(
                select(EnrollmentModel.user_id)
                .where(EnrollmentModel.course_id == course_id)
                .order_by(EnrollmentModel.user_id)
            )
        )

    def list_for_student(self, user_id: int) -> list[Course]:
        rows = self._session.scalars(
            select(CourseModel)
            .join(EnrollmentModel, EnrollmentModel.course_id == CourseModel.id)
            .where(EnrollmentModel.user_id == user_id)
            .order_by(CourseModel.id)
        )
        return [mappers.course_to_entity(row) for row in rows]
