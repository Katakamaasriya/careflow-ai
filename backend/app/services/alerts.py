"""Persistent alert queries and role-checked state transitions."""

from datetime import UTC, datetime
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.auth import DemoActor
from app.db.models import Alert, AuditLog
from app.services.workflow import get_policy_version


def list_alerts(
    db: Session,
    severity: str | None = None,
    alert_status: str | None = None,
    category: str | None = None,
    search: str | None = None,
) -> list[Alert]:
    statement = select(Alert).order_by(Alert.created_at.desc(), Alert.id)
    if severity:
        statement = statement.where(Alert.severity == severity)
    if alert_status:
        statement = statement.where(Alert.status == alert_status)
    if category:
        statement = statement.where(Alert.category == category)
    if search:
        term = f"%{search.strip()}%"
        statement = statement.where(
            Alert.title.ilike(term)
            | Alert.description.ilike(term)
            | Alert.category.ilike(term)
            | Alert.related_bed_code.ilike(term)
        )
    return list(db.scalars(statement).all())


def _record_alert_action(
    db: Session, alert: Alert, actor: DemoActor, action: str, previous_status: str
) -> None:
    db.add(
        AuditLog(
            case_id=None,
            correlation_id=str(uuid4()),
            actor=actor.actor,
            actor_role=actor.role,
            action=action,
            from_state=previous_status,
            to_state=alert.status,
            policy_version=get_policy_version(),
            details={"alert_id": alert.id},
        )
    )


def acknowledge_alert(db: Session, alert_id: str, actor: DemoActor) -> Alert:
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert was not found.")
    if alert.status != "NEW":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only new alerts can be acknowledged.",
        )

    alert.status = "ACKNOWLEDGED"
    alert.acknowledged_by = actor.actor
    alert.acknowledged_at = datetime.now(UTC)
    _record_alert_action(db, alert, actor, "ALERT_ACKNOWLEDGED", "NEW")
    db.commit()
    db.refresh(alert)
    return alert


def resolve_alert(db: Session, alert_id: str, resolution_notes: str, actor: DemoActor) -> Alert:
    if len(resolution_notes.strip()) < 3:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Provide at least three non-space characters in resolution notes.",
        )
    alert = db.get(Alert, alert_id)
    if alert is None:
        raise HTTPException(status_code=404, detail="Alert was not found.")
    if alert.status != "ACKNOWLEDGED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Acknowledge the alert before resolving it.",
        )

    alert.status = "RESOLVED"
    alert.resolved_by = actor.actor
    alert.resolved_at = datetime.now(UTC)
    alert.resolution_notes = resolution_notes.strip()
    _record_alert_action(db, alert, actor, "ALERT_RESOLVED", "ACKNOWLEDGED")
    db.commit()
    db.refresh(alert)
    return alert
