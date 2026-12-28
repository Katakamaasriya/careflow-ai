"""Health and runtime configuration status endpoint."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.connectors import mock_bed_management
from app.core.config import Settings, get_settings
from app.db.base import get_db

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
    infrastructure: dict
    simulated_connectors: dict
    timestamp: datetime


@router.get("/health", response_model=HealthResponse)
def get_health(
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
) -> HealthResponse:
    """Return service health, safety flags, and synthetic-data disclaimer."""
    try:
        if db.get_bind().dialect.name == "postgresql":
            db.execute(text("SET LOCAL statement_timeout = 2000"))
        db.execute(text("SELECT 1"))
        database_status = "connected"
        database_message = "PostgreSQL is reachable."
    except SQLAlchemyError as exc:
        database_status = "unavailable"
        database_message = f"Database health check failed: {type(exc).__name__}"

    bed_mode = mock_bed_management.fault_mode
    if bed_mode == "healthy":
        bed_status = "healthy"
        bed_message = "Ready"
    elif bed_mode == "connector_failure":
        bed_status = "degraded"
        bed_message = "Simulated connector failure"
    else:
        bed_status = "degraded"
        bed_message = "Simulated read-back mismatch"

    return HealthResponse(
        status="ok" if database_status == "connected" else "degraded",
        app_name=settings.app_name,
        environment=settings.app_env,
        llm_provider=settings.llm_provider,
        policy_version=settings.policy_version,
        demo_auth_enabled=settings.demo_auth_enabled,
        kill_switch_enabled=settings.kill_switch_enabled,
        queue_paused=settings.queue_paused,
        is_demonstration_data=True,
        synthetic_notice="DEMONSTRATION DATA — SYNTHETIC ONLY. No live patient data.",
        infrastructure={
            "api": {
                "status": "healthy",
                "message": "Backend API is responding.",
            },
            "database": {
                "status": database_status,
                "message": database_message,
                "engine": (
                    "PostgreSQL"
                    if settings.database_url.startswith("postgresql")
                    else "Other configured database"
                ),
            },
        },
        simulated_connectors={
            "mock_ehr": {
                "status": "healthy",
                "message": "Synthetic discharge events are available.",
            },
            "mock_bed_management": {
                "status": bed_status,
                "message": bed_message,
                "configured_mode": bed_mode,
            },
            "mock_housekeeping": {
                "status": "healthy",
                "message": "Synthetic work-order operations are available.",
            },
            "mock_inspection": {
                "status": "healthy",
                "message": "Synthetic inspection evidence is available.",
            },
        },
        timestamp=datetime.now(UTC),
    )
