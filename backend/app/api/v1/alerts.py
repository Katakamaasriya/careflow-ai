"""Alert listing and role-checked actions."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.auth import DemoActor, get_demo_actor, require_roles
from app.db.base import get_db
from app.schemas.alerts import AlertResolution, AlertResult
from app.services.alerts import acknowledge_alert, list_alerts, resolve_alert

router = APIRouter()
DbSession = Annotated[Session, Depends(get_db)]
CurrentActor = Annotated[DemoActor, Depends(get_demo_actor)]


@router.get("/alerts", response_model=list[AlertResult], tags=["alerts"])
def get_alerts(
    db: DbSession,
    _actor: CurrentActor,
    severity: Literal["CRITICAL", "WARNING", "INFO"] | None = None,
    status_filter: Annotated[
        Literal["NEW", "ACKNOWLEDGED", "RESOLVED"] | None, Query(alias="status")
    ] = None,
    category: str | None = None,
    search: str | None = None,
) -> list[AlertResult]:
    return list_alerts(db, severity, status_filter, category, search)


@router.post(
    "/alerts/{alert_id}/acknowledge",
    response_model=AlertResult,
    tags=["alerts"],
)
def post_acknowledge_alert(
    alert_id: str,
    db: DbSession,
    actor: Annotated[
        DemoActor,
        Depends(
            require_roles(
                "BED_COORDINATOR",
                "HOUSEKEEPING_SUPERVISOR",
                "INSPECTOR",
                "OPERATIONS_ADMIN",
            )
        ),
    ],
) -> AlertResult:
    return acknowledge_alert(db, alert_id, actor)


@router.post("/alerts/{alert_id}/resolve", response_model=AlertResult, tags=["alerts"])
def post_resolve_alert(
    alert_id: str,
    resolution: AlertResolution,
    db: DbSession,
    actor: Annotated[DemoActor, Depends(require_roles("INSPECTOR", "OPERATIONS_ADMIN"))],
) -> AlertResult:
    return resolve_alert(db, alert_id, resolution.resolution_notes, actor)
