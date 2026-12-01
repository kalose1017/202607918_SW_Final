"""인증·사용자·과목 스키마. 비밀번호 해시는 어떤 응답에도 포함하지 않습니다."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.domain.entities import Course, User
from app.domain.enums import Role


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=128)


class UserRead(BaseModel):
    id: int
    username: str
    name: str
    role: Role

    @classmethod
    def from_entity(cls, user: User) -> "UserRead":
        return cls(id=user.id or 0, username=user.username, name=user.name, role=user.role)


class AdminUserRead(UserRead):
    created_at: datetime

    @classmethod
    def from_entity(cls, user: User) -> "AdminUserRead":
        return cls(
            id=user.id or 0,
            username=user.username,
            name=user.name,
            role=user.role,
            created_at=user.created_at,
        )


class TokenRead(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105 (토큰 종류 이름이며 비밀 값이 아님)
    expires_in: int = Field(description="토큰 유효 시간(초)")
    user: UserRead


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-z0-9_]+$")
    name: str = Field(min_length=1, max_length=50)
    role: Role
    password: str = Field(min_length=8, max_length=128)


class CourseRead(BaseModel):
    id: int
    code: str
    title: str
    instructor_id: int

    @classmethod
    def from_entity(cls, course: Course) -> "CourseRead":
        return cls(
            id=course.id or 0,
            code=course.code,
            title=course.title,
            instructor_id=course.instructor_id,
        )


class EnrollmentCreate(BaseModel):
    user_id: int = Field(gt=0)


class EnrollmentListRead(BaseModel):
    course_id: int
    student_ids: list[int]
