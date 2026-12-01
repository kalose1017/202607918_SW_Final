"""상태 확인 라우터."""

from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.config import Settings, get_settings

router = APIRouter(tags=["health"])


class HealthRead(BaseModel):
    status: str
    environment: str


@router.get("/health", summary="서버 상태 확인", response_model=HealthRead)
def read_health(settings: Annotated[Settings, Depends(get_settings)]) -> HealthRead:
    return HealthRead(status="ok", environment=settings.app_env)
