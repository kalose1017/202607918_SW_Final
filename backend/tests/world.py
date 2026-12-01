"""권한 테스트용 가상 데이터 묶음.

- 과목 CS101(prof01 담당, student01 수강), CS102(prof02 담당, 수강생 없음)
- CS101 과제 1개: 공개 테스트 1개 + 히든 테스트 1개, 모범 답안 포함
- student02는 어느 과목도 수강하지 않습니다.
"""

from dataclasses import dataclass

from sqlalchemy.orm import Session, sessionmaker

from app.domain.entities import User
from app.domain.enums import Role
from app.infra.db.uow import SqlAlchemyUnitOfWork
from tests.factories import NOW, make_assignment, make_course, make_test_case, make_user
from tests.fakes import FakeHasher

PASSWORD = "test-password-1"  # 테스트 전용 더미 값
HIDDEN_INPUT = "999 1\n"
REFERENCE = "class Main { /* 모범 답안 */ }"


@dataclass
class World:
    admin: User
    prof1: User
    prof2: User
    student1: User
    student2: User
    course1_id: int
    course2_id: int
    assignment_id: int
    public_case_id: int
    hidden_case_id: int


def build_world(session_factory: sessionmaker[Session], hasher: FakeHasher) -> World:
    with SqlAlchemyUnitOfWork(session_factory) as uow:
        users = {}
        for username, role in [
            ("admin01", Role.ADMIN),
            ("prof01", Role.INSTRUCTOR),
            ("prof02", Role.INSTRUCTOR),
            ("student01", Role.STUDENT),
            ("student02", Role.STUDENT),
        ]:
            user = make_user(username, role)
            user.password_hash = hasher.hash(PASSWORD)
            users[username] = uow.users.add(user)

        course1 = uow.courses.add(make_course(users["prof01"].id or 0, "CS101"))
        course2 = uow.courses.add(make_course(users["prof02"].id or 0, "CS102"))
        uow.courses.enroll(course1.id or 0, users["student01"].id or 0, NOW)

        public = make_test_case("공개 1", weight=40)
        hidden = make_test_case("히든 1", weight=60, is_hidden=True)
        hidden.input_data = HIDDEN_INPUT
        assignment = make_assignment(course1.id or 0, test_cases=[public, hidden])
        assignment.reference_solution = REFERENCE
        uow.assignments.add(assignment)
        uow.commit()

        return World(
            admin=users["admin01"],
            prof1=users["prof01"],
            prof2=users["prof02"],
            student1=users["student01"],
            student2=users["student02"],
            course1_id=course1.id or 0,
            course2_id=course2.id or 0,
            assignment_id=assignment.id or 0,
            public_case_id=public.id or 0,
            hidden_case_id=hidden.id or 0,
        )
