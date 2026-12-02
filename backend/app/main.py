"""FastAPI 앱 진입점.

실행: uvicorn app.main:create_app --factory --reload
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.errors import register_exception_handlers
from app.api.routers import (
    admin,
    assignments,
    auth,
    courses,
    evaluations,
    health,
    reviews,
    submissions,
)
from app.bootstrap import Container
from app.config import Settings, get_settings
from app.logging_config import setup_logging


def create_app(settings: Settings | None = None, container: Container | None = None) -> FastAPI:
    """앱을 만들고 미들웨어, 예외 핸들러, 라우터를 조립합니다."""
    settings = settings or get_settings()
    setup_logging(settings.log_level)
    app_container = container or Container(settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        app_container.close()

    app = FastAPI(
        title="AI 자동 채점·피드백 시스템 API",
        version=__version__,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        lifespan=lifespan,
    )
    app.state.container = app_container
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    register_exception_handlers(app)
    for module in (
        health,
        auth,
        courses,
        assignments,
        submissions,
        reviews,
        evaluations,
        admin,
    ):
        app.include_router(module.router, prefix="/api")
    return app
