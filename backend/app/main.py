"""FastAPI 앱 진입점.

실행: uvicorn app.main:create_app --factory --reload
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.errors import register_exception_handlers
from app.api.routers import health
from app.config import get_settings
from app.logging_config import setup_logging


def create_app() -> FastAPI:
    """앱을 만들고 미들웨어, 예외 핸들러, 라우터를 조립합니다."""
    settings = get_settings()
    setup_logging(settings.log_level)

    app = FastAPI(
        title="AI 자동 채점·피드백 시스템 API",
        version=__version__,
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
    )
    register_exception_handlers(app)
    app.include_router(health.router, prefix="/api")
    return app
