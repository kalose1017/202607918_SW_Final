"""조립 모듈(Composition Root). 인프라 구현체를 만들어 서비스에 주입하는 유일한 곳입니다.

API 계층은 infra를 직접 import하지 않고 이 모듈을 통해서만 서비스를 얻습니다. (코딩 규칙 3.2)
"""

import anthropic
from google import genai
from pydantic import SecretStr
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import Settings
from app.domain.ports import (
    Clock,
    CodeRunner,
    FeedbackGenerator,
    PasswordHasher,
    TokenService,
    UnitOfWork,
)
from app.infra.ai.claude_generator import ClaudeFeedbackGenerator
from app.infra.ai.gemini_generator import GeminiFeedbackGenerator
from app.infra.ai.rule_based import RuleBasedFeedbackGenerator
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
from app.services.evaluation_service import EvaluationService
from app.services.feedback_service import FeedbackService
from app.services.feedback_verifier import FeedbackVerifier
from app.services.grading_service import GradingService
from app.services.review_service import ReviewService
from app.services.stats_service import StatsService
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

    def feedback_generators(self) -> tuple[FeedbackGenerator, FeedbackGenerator | None]:
        """(주 생성기, 대체 생성기). AI 생성기를 쓰면 규칙 기반 생성기가 대체 역할을 합니다."""
        settings = self.settings
        choice = settings.feedback_generator
        claude_key = _secret(settings.anthropic_api_key)
        gemini_key = _secret(settings.gemini_api_key)
        if choice == "auto":
            choice = "claude" if claude_key else "gemini" if gemini_key else "rule"
        rule_based = RuleBasedFeedbackGenerator()
        if choice == "claude":
            claude = ClaudeFeedbackGenerator(
                client_factory=lambda: anthropic.Anthropic(api_key=claude_key, timeout=120.0),
                model=settings.claude_model,
                effort=settings.claude_effort,
            )
            return claude, rule_based
        if choice == "gemini":
            gemini = GeminiFeedbackGenerator(
                client_factory=lambda: genai.Client(api_key=gemini_key),
                model=settings.gemini_model,
            )
            return gemini, rule_based
        return rule_based, None

    def feedback_service(self) -> FeedbackService:
        primary, fallback = self.feedback_generators()
        return FeedbackService(
            self.uow,
            primary,
            FeedbackVerifier(),
            self.clock,
            fallback=fallback,
            max_attempts=self.settings.feedback_max_attempts,
            confidence_threshold=self.settings.feedback_confidence_threshold,
        )

    def evaluation_service(self) -> EvaluationService:
        """운영과 같은 주 생성기로 정확도를 잽니다."""
        primary, _ = self.feedback_generators()
        return EvaluationService(self.uow, primary, self.clock)

    def review_service(self) -> ReviewService:
        return ReviewService(self.uow, self.clock)

    def stats_service(self) -> StatsService:
        return StatsService(self.uow)

    def close(self) -> None:
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None
            self._session_factory = None


def _secret(value: SecretStr | None) -> str | None:
    """비어 있는 키는 없는 것으로 봅니다."""
    return value.get_secret_value() or None if value is not None else None
