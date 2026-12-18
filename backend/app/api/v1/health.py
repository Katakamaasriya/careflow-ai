"""Health and runtime configuration status endpoint."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.config import Settings, get_settings

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Health check response matching API_CONTRACT.md."""

    status: str
    app_name: str
    environment: str
    llm_provider: str
    policy_version: str
    demo_auth_enabled: bool
    kill_switch_enabled: bool
    queue_paused: bool
    is_demonstration_data: bool
    synthetic_notice: str
    timestamp: datetime


@router.get("/health", response_model=HealthResponse)
def get_health(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
    """Return service health, safety flags, and synthetic-data disclaimer."""
    return HealthResponse(
        status="ok",
        app_name=settings.app_name,
        environment=settings.app_env,
        llm_provider=settings.llm_provider,
        policy_version=settings.policy_version,
        demo_auth_enabled=settings.demo_auth_enabled,
        kill_switch_enabled=settings.kill_switch_enabled,
        queue_paused=settings.queue_paused,
        is_demonstration_data=True,
        synthetic_notice="DEMONSTRATION DATA — SYNTHETIC ONLY. No live patient data.",
        timestamp=datetime.now(UTC),
    )
