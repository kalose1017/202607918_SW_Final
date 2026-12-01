"""조립 모듈(Composition Root). 인프라 구현체를 만들어 서비스에 주입하는 유일한 곳입니다.

API 계층은 infra를 직접 import하지 않고 이 모듈을 통해서만 서비스를 얻습니다. (코딩 규칙 3.2)
"""

from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.domain.ports import Clock, CodeRunner, PasswordHasher, TokenService, UnitOfWork
from app.infra.clock import SystemClock
from app.infra.db.engine import create_db_engine, create_session_factory
from app.infra.db.uow import SqlAlchemyUnitOfWork
from app.infra.sandbox.docker_runner import DockerSandboxRunner
from app.infra.sandbox.fake_runner import FakeCodeRunner
from app.infra.security import BcryptPasswordHasher, JwtTokenService
from app.services.admin_service import AdminService
from app.services.assignment_service import AssignmentService
from app.services.auth_service import AuthService
from app.services.course_service import CourseService
from app.services.grading_service import GradingService
from app.services.submission_service import SubmissionService


class Container:
    """앱 하나가 공유하는 구현체 묶음. DB 엔진은 처음 쓸 때 만듭니다."""

    def __init__(
        self,
        settings: Settings,
        clock: Clock | None = None,
        hasher: PasswordHasher | None = None,
    ) -> None:
        self.settings = settings
        self.clock: Clock = clock or SystemClock()
        self.hasher: PasswordHasher = hasher or BcryptPasswordHasher()
        self.tokens: TokenService = JwtTokenService(
            secret=settings.jwt_secret.get_secret_value(),
            algorithm=settings.jwt_algorithm,
            expire_minutes=settings.jwt_expire_minutes,
            clock=self.clock,
        )
        self._engine: Engine | None = None
        self._session_factory: sessionmaker[Session] | None = None

    def uow(self) -> UnitOfWork:
        if self._session_factory is None:
            self._engine = create_db_engine(self.settings.database_url)
            self._session_factory = create_session_factory(self._engine)
        return SqlAlchemyUnitOfWork(self._session_factory)

    def auth_service(self) -> AuthService:
        return AuthService(self.uow, self.hasher, self.tokens)

    def course_service(self) -> CourseService:
        return CourseService(self.uow)

    def assignment_service(self) -> AssignmentService:
        return AssignmentService(self.uow, self.clock)

    def admin_service(self) -> AdminService:
        return AdminService(self.uow, self.hasher, self.clock)

    def submission_service(self) -> SubmissionService:
        return SubmissionService(self.uow, self.clock)

    def code_runner(self) -> CodeRunner:
        """settings.grader로 채점기를 고릅니다: fake(실행 없음) 또는 docker(샌드박스)."""
        if self.settings.grader == "docker":
            return DockerSandboxRunner(self.settings.sandbox_image, self.settings.sandbox_cpus)
        return FakeCodeRunner()

    def grading_service(self, runner: CodeRunner | None = None) -> GradingService:
        return GradingService(
            self.uow,
            runner or self.code_runner(),
            self.clock,
            timeout_seconds=self.settings.grading_timeout_seconds,
        )

    def close(self) -> None:
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None
            self._session_factory = None
