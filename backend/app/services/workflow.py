"""Safety checks and state changes for the synthetic HealthFlow workflow."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors import mock_bed_management
from app.core.auth import DemoActor
from app.core.config import get_settings
from app.db.models import (
    Approval,
    AuditLog,
    Bed,
    Inspection,
    SystemControl,
    WorkflowCase,
    WorkflowEvent,
    WorkOrder,
)
from app.schemas.workflow import EventEnvelope

POLICY_VERSION = "healthflow-policy-v1.0.0"


def write_audit(
    db: Session,
    actor: DemoActor,
    action: str,
    correlation_id: str,
    case: WorkflowCase | None = None,
    from_state: str | None = None,
    details: dict | None = None,
) -> None:
    db.add(
        AuditLog(
            case_id=case.id if case else None,
            correlation_id=correlation_id,
            actor=actor.actor,
            actor_role=actor.role,
            action=action,
            from_state=from_state,
            to_state=case.current_state if case else None,
            policy_version=POLICY_VERSION,
            details=details or {},
        )
    )


def get_case_or_404(db: Session, case_id: str) -> WorkflowCase:
    case = db.get(WorkflowCase, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Workflow case was not found.")
    return case


def process_event(
    db: Session, event: EventEnvelope, actor: DemoActor
) -> tuple[WorkflowCase, WorkOrder | None, bool]:
    existing = db.scalar(select(WorkflowEvent).where(WorkflowEvent.event_id == event.event_id))
    if existing is not None:
        case = db.get(WorkflowCase, existing.case_id) if existing.case_id else None
        work_order = (
            db.scalar(select(WorkOrder).where(WorkOrder.case_id == case.id)) if case else None
        )
        if case is None:
            raise HTTPException(
                status_code=409, detail="This event was already recorded without a workflow case."
            )
        return case, work_order, True

    bed = db.scalar(select(Bed).where(Bed.bed_code == event.entity_id))
    if bed is None:
        raise HTTPException(status_code=404, detail="The bed in this event was not found.")

    case_id = str(uuid4())
    case = WorkflowCase(
        id=case_id,
        case_number=f"HF-{datetime.now(UTC):%Y%m%d}-{case_id[:6].upper()}",
        event_id=event.event_id,
        correlation_id=event.correlation_id,
        bed_code=bed.bed_code,
        current_state="RECEIVED",
        policy_version=POLICY_VERSION,
        source_facts={},
        agent_recommendations={},
    )
    db.add(case)
    db.flush()

    workflow_event = WorkflowEvent(
        event_id=event.event_id,
        case_id=case.id,
        source=event.source,
        event_type=event.event_type,
        entity_id=event.entity_id,
        occurred_at=event.occurred_at,
        schema_version=event.schema_version,
        correlation_id=event.correlation_id,
        payload=event.payload.model_dump(exclude_none=True),
        processing_status="ACCEPTED",
    )
    db.add(workflow_event)

    settings = get_settings()
    if event.event_type == "CLINICAL_REQUEST_ROUTED":
        workflow_event.processing_status = "PROCESSED"
        case.current_state = "ESCALATED"
        case.exception_type = "CLINICAL_REQUEST_ROUTED"
        case.exception_reason = "Clinical requests must be handled by qualified staff."
        write_audit(db, actor, "CLINICAL_REQUEST_ESCALATED", event.correlation_id, case)
        db.commit()
        return case, None, False

    case.source_facts = {
        "bed_occupancy_state": bed.occupancy_state,
        "physical_vacancy_confirmed": bed.vacancy_confirmed,
        "restriction_status": bed.restriction_status,
    }

    vacancy_in_event = (
        event.payload.discharge_confirmed is True
        and event.payload.physical_vacancy_confirmed is True
    )
    vacancy_in_source = bed.occupancy_state == "VACANT" and bed.vacancy_confirmed
    if not vacancy_in_event or not vacancy_in_source:
        case.current_state = "ESCALATED"
        case.exception_type = "MISSING_VACANCY_CONFIRMATION"
        case.exception_reason = "Confirm discharge and physical vacancy before starting cleaning."
        workflow_event.processing_status = "PROCESSED"
        write_audit(db, actor, "VACANCY_CHECK_BLOCKED", event.correlation_id, case)
        db.commit()
        return case, None, False

    control = db.get(SystemControl, "demo-control")
    stopped = control.kill_switch_enabled if control else settings.kill_switch_enabled
    paused = control.queue_paused if control else settings.queue_paused
    if stopped or paused:
        case.current_state = "ESCALATED"
        case.exception_type = "AUTOMATION_PAUSED"
        case.exception_reason = "Automated work is paused; staff must review this vacancy."
        workflow_event.processing_status = "PROCESSED"
        write_audit(db, actor, "WORKFLOW_PAUSED", event.correlation_id, case)
        db.commit()
        return case, None, False

    if bed.restriction_status != "NONE":
        case.current_state = "ESCALATED"
        case.exception_type = "BED_RESTRICTION"
        case.exception_reason = "An active bed restriction must be cleared by authorized staff."
        workflow_event.processing_status = "PROCESSED"
        write_audit(db, actor, "RESTRICTION_CHECK_BLOCKED", event.correlation_id, case)
        db.commit()
        return case, None, False

    case.current_state = "VALIDATED"
    write_audit(db, actor, "EVENT_VALIDATED", event.correlation_id, case, from_state="RECEIVED")
    case.current_state = "PLANNED"
    work_order_id = str(uuid4())
    cleaning_category = event.payload.cleaning_category
    work_order = WorkOrder(
        id=work_order_id,
        work_order_code=f"WO-{work_order_id[:8].upper()}",
        case_id=case.id,
        bed_code=bed.bed_code,
        idempotency_key=f"careflow:{event.event_id}:housekeeping",
        cleaning_category=cleaning_category,
        status="PENDING",
        sla_due_at=datetime.now(UTC) + timedelta(hours=2),
        sla_status="ON_TRACK",
    )
    db.add(work_order)
    bed.cleaning_status = "PENDING"
    case.agent_recommendations = {"cleaning_category": work_order.cleaning_category}
    workflow_event.processing_status = "PROCESSED"
    write_audit(
        db,
        actor,
        "WORK_ORDER_CREATED",
        event.correlation_id,
        case,
        from_state="VALIDATED",
        details={"work_order_id": work_order.id, "idempotency_key": work_order.idempotency_key},
    )
    db.commit()
    db.refresh(case)
    db.refresh(work_order)
    return case, work_order, False


def update_work_order(
    db: Session, work_order_id: str, new_status: str, actor: DemoActor
) -> WorkOrder:
    work_order = db.get(WorkOrder, work_order_id)
    if work_order is None:
        raise HTTPException(status_code=404, detail="Work order was not found.")
    allowed = {"PENDING": "IN_PROGRESS", "IN_PROGRESS": "COMPLETED"}
    if allowed.get(work_order.status) != new_status:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This work order cannot move from {work_order.status} to {new_status}.",
        )

    case = get_case_or_404(db, work_order.case_id)
    bed = db.scalar(select(Bed).where(Bed.bed_code == work_order.bed_code))
    if bed is None:
        raise HTTPException(status_code=409, detail="The work order bed is no longer available.")
    previous_status = work_order.status
    work_order.status = new_status
    if new_status == "IN_PROGRESS":
        work_order.started_at = datetime.now(UTC)
        bed.cleaning_status = "IN_PROGRESS"
    else:
        work_order.completed_at = datetime.now(UTC)
        bed.cleaning_status = "COMPLETED"
        case.current_state = "AWAITING_APPROVAL"
    write_audit(
        db,
        actor,
        f"WORK_ORDER_{new_status}",
        case.correlation_id,
        case,
        from_state=previous_status,
        details={"work_order_id": work_order.id},
    )
    db.commit()
    db.refresh(work_order)
    return work_order


def record_inspection(
    db: Session, work_order_id: str, checklist_passed: bool, evidence_notes: str, actor: DemoActor
) -> Inspection:
    work_order = db.get(WorkOrder, work_order_id)
    if work_order is None:
        raise HTTPException(status_code=404, detail="Work order was not found.")
    if work_order.status != "COMPLETED":
        raise HTTPException(
            status_code=409, detail="Complete cleaning before recording an inspection."
        )
    if db.scalar(select(Inspection).where(Inspection.work_order_id == work_order_id)):
        raise HTTPException(
            status_code=409, detail="An inspection is already recorded for this work order."
        )

    case = get_case_or_404(db, work_order.case_id)
    bed = db.scalar(select(Bed).where(Bed.bed_code == work_order.bed_code))
    if bed is None:
        raise HTTPException(status_code=409, detail="The work order bed is no longer available.")
    inspection = Inspection(
        id=str(uuid4()),
        case_id=case.id,
        work_order_id=work_order.id,
        inspector_id=actor.actor,
        checklist_passed=checklist_passed,
        evidence_notes=evidence_notes.strip(),
        inspected_at=datetime.now(UTC),
    )
    db.add(inspection)
    db.flush()
    bed.inspection_status = "PENDING" if checklist_passed else "REJECTED"
    if checklist_passed:
        db.add(
            Approval(
                id=str(uuid4()),
                case_id=case.id,
                inspection_id=inspection.id,
                action_scope="MARK_BED_READY",
                status="PENDING",
                expires_at=datetime.now(UTC) + timedelta(minutes=30),
            )
        )
    if not checklist_passed:
        case.current_state = "ESCALATED"
        case.exception_type = "MISSING_INSPECTION"
        case.exception_reason = "Inspection did not pass; staff must review and arrange rework."
    write_audit(
        db,
        actor,
        "INSPECTION_RECORDED",
        case.correlation_id,
        case,
        from_state="AWAITING_APPROVAL",
        details={"inspection_id": inspection.id, "checklist_passed": checklist_passed},
    )
    db.commit()
    db.refresh(inspection)
    return inspection


def approve_readiness(
    db: Session, case_id: str, actor: DemoActor
) -> tuple[WorkflowCase, Bed, bool]:
    case = get_case_or_404(db, case_id)
    if case.current_state != "AWAITING_APPROVAL":
        raise HTTPException(
            status_code=409, detail="This case is not waiting for inspection approval."
        )
    work_order = db.scalar(select(WorkOrder).where(WorkOrder.case_id == case.id))
    inspection = (
        db.scalar(select(Inspection).where(Inspection.work_order_id == work_order.id))
        if work_order
        else None
    )
    if (
        inspection is None
        or not inspection.checklist_passed
        or not inspection.evidence_notes.strip()
    ):
        raise HTTPException(
            status_code=409, detail="A passed inspection with evidence is required."
        )
    approval = db.scalar(select(Approval).where(Approval.case_id == case.id))
    if approval is None or approval.status != "PENDING":
        raise HTTPException(status_code=409, detail="A current bed-readiness approval is required.")
    expires_at = approval.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)
    now = datetime.now(UTC)
    if expires_at <= now:
        approval.status = "EXPIRED"
        write_audit(
            db,
            actor,
            "READINESS_APPROVAL_EXPIRED",
            case.correlation_id,
            case,
        )
        db.commit()
        raise HTTPException(
            status_code=409, detail="The approval expired. Record a new inspection."
        )

    bed = db.scalar(select(Bed).where(Bed.bed_code == case.bed_code))
    if bed is None:
        raise HTTPException(status_code=409, detail="The case bed is no longer available.")
    if bed.restriction_status != "NONE":
        case.current_state = "ESCALATED"
        case.exception_type = "BED_RESTRICTION"
        case.exception_reason = "A bed restriction became active before the readiness update."
        write_audit(db, actor, "READINESS_BLOCKED_BY_RESTRICTION", case.correlation_id, case)
        db.commit()
        return case, bed, False

    settings = get_settings()
    control = db.get(SystemControl, "demo-control")
    paused = control.queue_paused if control else settings.queue_paused
    stopped = control.kill_switch_enabled if control else settings.kill_switch_enabled
    if stopped or paused:
        raise HTTPException(
            status_code=423,
            detail="Bed updates are paused. Ask an administrator to resume automation.",
        )

    approval.status = "APPROVED"
    approval.approver_id = actor.actor
    approval.approver_role = actor.role
    approval.decided_at = now
    case.current_state = "EXECUTING"
    write_audit(
        db, actor, "READINESS_APPROVED", case.correlation_id, case, from_state="AWAITING_APPROVAL"
    )
    receipt = None
    connector_error = None
    for _attempt in range(max(1, settings.max_connector_retries)):
        try:
            receipt = mock_bed_management.mark_bed_ready(
                db, bed, idempotency_key=f"careflow:{case.event_id}:mark-ready"
            )
            break
        except mock_bed_management.ConnectorUnavailable as exc:
            connector_error = exc
    if receipt is None:
        case.current_state = "FAILED"
        case.exception_type = "CONNECTOR_FAILURE"
        case.exception_reason = str(connector_error)
        write_audit(
            db,
            actor,
            "READINESS_WRITE_FAILED",
            case.correlation_id,
            case,
            details={"attempts": max(1, settings.max_connector_retries)},
        )
        db.commit()
        raise HTTPException(
            status_code=503, detail="The bed system is unavailable; the case was stopped safely."
        ) from connector_error

    if mock_bed_management.read_bed_readiness(bed) != "READY":
        case.current_state = "ESCALATED"
        case.exception_type = "VERIFICATION_MISMATCH"
        case.exception_reason = "The bed system did not confirm the requested ready status."
        write_audit(
            db,
            actor,
            "READINESS_VERIFICATION_FAILED",
            case.correlation_id,
            case,
            from_state="EXECUTING",
            details={"action_receipt": receipt, "read_back": bed.authoritative_readiness_status},
        )
        db.commit()
        return case, bed, False

    now = datetime.now(UTC)
    bed.readiness_status = "READY"
    bed.inspection_status = "APPROVED"
    bed.last_verified_at = now
    case.current_state = "VERIFIED"
    write_audit(
        db,
        actor,
        "READINESS_VERIFIED",
        case.correlation_id,
        case,
        from_state="EXECUTING",
        details={"action_receipt": receipt, "read_back": bed.authoritative_readiness_status},
    )
    db.commit()
    db.refresh(case)
    db.refresh(bed)
    return case, bed, True
