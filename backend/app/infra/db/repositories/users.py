from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.entities import User
from app.domain.enums import Role
from app.domain.errors import ConflictError
from app.infra.db import mappers
from app.infra.db.models import UserModel


class SqlUserRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, user: User) -> User:
        row = mappers.user_to_model(user)
        self._session.add(row)
        try:
            self._session.flush()
        except IntegrityError as exc:
            raise ConflictError(
                f"이미 사용 중인 아이디입니다: {user.username}", code="USERNAME_TAKEN"
            ) from exc
        user.id = row.id
        return user

    def get(self, user_id: int) -> User | None:
        row = self._session.get(UserModel, user_id)
        return mappers.user_to_entity(row) if row else None

    def get_by_username(self, username: str) -> User | None:
        row = self._session.scalars(select(UserModel).where(UserModel.username == username)).first()
        return mappers.user_to_entity(row) if row else None

    def list_all(self) -> list[User]:
        rows = self._session.scalars(select(UserModel).order_by(UserModel.id))
        return [mappers.user_to_entity(row) for row in rows]

    def list_by_role(self, role: Role) -> list[User]:
        rows = self._session.scalars(
            select(UserModel).where(UserModel.role == role.value).order_by(UserModel.id)
        )
        return [mappers.user_to_entity(row) for row in rows]
