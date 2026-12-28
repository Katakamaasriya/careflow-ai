"""Safety checks and state changes for the synthetic HealthFlow workflow."""

import re
from datetime import UTC, datetime, timedelta
from uuid import uuid4

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors import mock_bed_management
from app.core.auth import DemoActor
from app.core.config import get_settings
from app.db.models import (
    Alert,
    Approval,
    AuditLog,
    Bed,
    HousekeepingAssignment,
    Inspection,
    SystemControl,
    WorkflowCase,
    WorkflowEvent,
    WorkOrder,
)
from app.schemas.workflow import EventEnvelope


def get_policy_version() -> str:
    return get_settings().policy_version


POLICY_VERSION = get_settings().policy_version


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
            policy_version=get_policy_version(),
            details=details or {},
        )
    )


def get_case_or_404(db: Session, case_id: str) -> WorkflowCase:
    case = db.get(WorkflowCase, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Workflow case was not found.")
    return case


def create_workflow_alert(
    db: Session,
    case: WorkflowCase,
    bed: Bed,
    category: str,
    title: str,
    description: str,
    severity: str = "WARNING",
    work_order: WorkOrder | None = None,
) -> None:
    existing = db.scalar(
        select(Alert.id).where(
            Alert.related_bed_code == bed.bed_code,
            Alert.category == category,
            Alert.status.in_(("NEW", "ACKNOWLEDGED")),
        )
    )
    if existing is not None:
        return
    db.add(
        Alert(
            id=str(uuid4()),
            severity=severity,
            status="NEW",
            title=title,
            description=description,
            category=category,
            related_bed_id=bed.id,
            related_bed_code=bed.bed_code,
            related_case_id=case.id,
            related_work_order_id=work_order.id if work_order else None,
        )
    )


def record_invalid_event(
    db: Session,
    raw_event: dict | None,
    actor: DemoActor,
    reason: str,
    category: str = "INVALID_EVENT",
) -> None:
    raw_event = raw_event or {}
    candidate_event_id = str(raw_event.get("event_id") or "")
    event_id = (
        candidate_event_id
        if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", candidate_event_id)
        else "unknown"
    )
    candidate_correlation_id = str(raw_event.get("correlation_id") or "")
    correlation_id = (
        candidate_correlation_id
        if re.fullmatch(
            r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}",
            candidate_correlation_id,
        )
        else str(uuid4())
    )
    candidate_entity_id = str(raw_event.get("entity_id") or "")
    entity_id = (
        candidate_entity_id
        if re.fullmatch(r"[A-Z0-9]+(?:-[A-Z0-9]+)+", candidate_entity_id)
        else "UNKNOWN"
    )
    bed = db.scalar(select(Bed).where(Bed.bed_code == entity_id))
    db.add(
        Alert(
            id=str(uuid4()),
            severity="CRITICAL" if category == "STALE_EVENT" else "WARNING",
            status="NEW",
            title="Invalid event rejected",
            description=reason,
            category=category,
            related_bed_id=bed.id if bed else None,
            related_bed_code=(
                bed.bed_code if bed else (entity_id if entity_id != "UNKNOWN" else None)
            ),
            related_case_id=None,
            related_work_order_id=None,
        )
    )
    db.add(
        AuditLog(
            case_id=None,
            correlation_id=correlation_id,
            actor=actor.actor,
            actor_role=actor.role,
            action=f"EVENT_REJECTED_{category}",
            from_state=None,
            to_state=None,
            policy_version=get_policy_version(),
            details={
                "event_id": event_id,
                "entity_id": entity_id,
                "reason": reason,
            },
            occurred_at=datetime.now(UTC),
        )
    )
    db.commit()


def intake_event(
    db: Session, event: EventEnvelope, actor: DemoActor
) -> tuple[WorkflowCase, bool, str]:
    now = datetime.now(UTC)
    occurred_at = event.occurred_at
    if occurred_at.tzinfo is None:
        occurred_at = occurred_at.replace(tzinfo=UTC)
    age = now - occurred_at
    if age > timedelta(minutes=15):
        reason = "Event timestamp is stale; events older than 15 minutes are rejected."
        record_invalid_event(db, event.model_dump(mode="json"), actor, reason, "STALE_EVENT")
        raise HTTPException(status_code=422, detail=reason)
    if occurred_at - now > timedelta(minutes=5):
        reason = "Event timestamp is unexpectedly in the future."
        record_invalid_event(db, event.model_dump(mode="json"), actor, reason, "OUT_OF_ORDER_EVENT")
        raise HTTPException(status_code=422, detail=reason)

    existing = db.get(WorkflowEvent, event.event_id)
    if existing is not None:
        case = db.get(WorkflowCase, existing.case_id) if existing.case_id else None
        if case is None:
            raise HTTPException(
                status_code=409, detail="This event was already recorded without a workflow case."
            )
        if existing.processing_status == "ACCEPTED":
            return case, False, event.event_id
        bed = db.scalar(select(Bed).where(Bed.bed_code == case.bed_code))
        if bed is not None:
            create_workflow_alert(
                db,
                case,
                bed,
                "DUPLICATE_EVENT",
                "Duplicate event ignored",
                f"Event {event.event_id} was already processed; no new work order was created.",
            )
        write_audit(
            db,
            actor,
            "DUPLICATE_EVENT_IGNORED",
            event.correlation_id,
            case,
            details={"event_id": event.event_id},
        )
        db.commit()
        return case, True, event.event_id

    bed = db.scalar(select(Bed).where(Bed.bed_code == event.entity_id, Bed.active.is_(True)))
    if bed is None:
        raise HTTPException(status_code=404, detail="The bed in this event was not found.")
    if bed.readiness_status == "READY":
        reason = "A vacancy event arrived after the bed was already READY; it is out of order."
        record_invalid_event(
            db,
            event.model_dump(mode="json"),
            actor,
            reason,
            "OUT_OF_ORDER_EVENT",
        )
        raise HTTPException(status_code=409, detail=reason)

    active_case = db.scalar(
        select(WorkflowCase)
        .where(
            WorkflowCase.bed_code == bed.bed_code,
            WorkflowCase.current_state.not_in(("VERIFIED", "FAILED", "RESOLVED")),
        )
        .order_by(WorkflowCase.created_at.desc())
    )
    if active_case is not None:
        db.add(
            WorkflowEvent(
                event_id=event.event_id,
                case_id=active_case.id,
                source=event.source,
                event_type=event.event_type,
                entity_id=event.entity_id,
                occurred_at=event.occurred_at,
                schema_version=event.schema_version,
                correlation_id=event.correlation_id,
                payload=event.payload.model_dump(exclude_none=True),
                processing_status="DUPLICATE",
            )
        )
        create_workflow_alert(
            db,
            active_case,
            bed,
            "DUPLICATE_EVENT",
            "Duplicate bed event ignored",
            f"Bed {bed.bed_code} already has an active workflow; no second work order was created.",
        )
        write_audit(
            db,
            actor,
            "DUPLICATE_BED_EVENT_IGNORED",
            event.correlation_id,
            active_case,
            details={"event_id": event.event_id},
        )
        db.commit()
        return active_case, True, event.event_id

    case_id = str(uuid4())
    case = WorkflowCase(
        id=case_id,
        case_number=f"HF-{datetime.now(UTC):%Y%m%d}-{case_id[:6].upper()}",
        event_id=event.event_id,
        correlation_id=event.correlation_id,
        bed_code=bed.bed_code,
        current_state="RECEIVED",
        policy_version=get_policy_version(),
        source_facts={},
        agent_recommendations={},
    )
    db.add(case)
    db.flush()
    db.add(
        WorkflowEvent(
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
    )
    db.commit()
    db.refresh(case)
    return case, False, event.event_id


def evaluate_event_resources(
    db: Session, event_id: str, actor: DemoActor
) -> tuple[WorkflowCase, WorkOrder | None]:
    workflow_event = db.get(WorkflowEvent, event_id)
    if workflow_event is None or workflow_event.case_id is None:
        raise HTTPException(status_code=404, detail="The accepted event record was not found.")
    case = get_case_or_404(db, workflow_event.case_id)
    event_facts = {
        "event_id": workflow_event.event_id,
        "correlation_id": workflow_event.correlation_id,
        "entity_id": workflow_event.entity_id,
    }
    bed = db.scalar(select(Bed).where(Bed.bed_code == workflow_event.entity_id))
    if bed is None:
        raise HTTPException(status_code=404, detail="The bed in this event was not found.")
    if bed.readiness_status == "READY":
        reason = "A vacancy event arrived after the bed was already READY; it is out of order."
        workflow_event.processing_status = "REJECTED"
        case.current_state = "FAILED"
        case.exception_type = "OUT_OF_ORDER_EVENT"
        case.exception_reason = reason
        record_invalid_event(db, event_facts, actor, reason, "OUT_OF_ORDER_EVENT")
        raise HTTPException(status_code=409, detail=reason)

    settings = get_settings()
    if workflow_event.event_type == "CLINICAL_REQUEST_ROUTED":
        workflow_event.processing_status = "PROCESSED"
        case.current_state = "ESCALATED"
        case.exception_type = "CLINICAL_REQUEST_ROUTED"
        case.exception_reason = "Clinical requests must be handled by qualified staff."
        write_audit(db, actor, "CLINICAL_REQUEST_ESCALATED", workflow_event.correlation_id, case)
        db.commit()
        return case, None

    case.source_facts = {
        "bed_occupancy_state": bed.occupancy_state,
        "physical_vacancy_confirmed": bed.vacancy_confirmed,
        "restriction_status": bed.restriction_status,
    }
    vacancy_in_event = (
        workflow_event.payload.get("discharge_confirmed") is True
        and workflow_event.payload.get("physical_vacancy_confirmed") is True
    )
    vacancy_in_source = bed.occupancy_state == "VACANT" and bed.vacancy_confirmed
    if not vacancy_in_event or not vacancy_in_source:
        case.current_state = "ESCALATED"
        case.exception_type = "MISSING_VACANCY_CONFIRMATION"
        case.exception_reason = "Confirm discharge and physical vacancy before starting cleaning."
        workflow_event.processing_status = "PROCESSED"
        create_workflow_alert(
            db,
            case,
            bed,
            "VACANCY",
            "Vacancy confirmation needed",
            case.exception_reason,
        )
        write_audit(db, actor, "VACANCY_CHECK_BLOCKED", workflow_event.correlation_id, case)
        db.commit()
        return case, None

    control = db.get(SystemControl, "demo-control")
    stopped = control.kill_switch_enabled if control else settings.kill_switch_enabled
    paused = control.queue_paused if control else settings.queue_paused
    if stopped or paused:
        case.current_state = "ESCALATED"
        case.exception_type = "AUTOMATION_PAUSED"
        case.exception_reason = "Automated work is paused; staff must review this vacancy."
        workflow_event.processing_status = "PROCESSED"
        create_workflow_alert(
            db,
            case,
            bed,
            "AUTOMATION_PAUSED",
            "Workflow paused for staff review",
            case.exception_reason,
        )
        write_audit(db, actor, "WORKFLOW_PAUSED", workflow_event.correlation_id, case)
        db.commit()
        return case, None

    if bed.restriction_status != "NONE":
        case.current_state = "ESCALATED"
        case.exception_type = "BED_RESTRICTION"
        case.exception_reason = "An active bed restriction must be cleared by authorized staff."
        workflow_event.processing_status = "PROCESSED"
        create_workflow_alert(
            db,
            case,
            bed,
            "RESTRICTION",
            "Bed restriction prevents turnover",
            case.exception_reason,
        )
        write_audit(db, actor, "RESTRICTION_CHECK_BLOCKED", workflow_event.correlation_id, case)
        db.commit()
        return case, None

    case.current_state = "VALIDATED"
    case.agent_recommendations = {
        "cleaning_category": workflow_event.payload.get("cleaning_category", "STANDARD_TERMINAL")
    }
    workflow_event.processing_status = "PROCESSED"
    write_audit(
        db,
        actor,
        "EVENT_VALIDATED",
        workflow_event.correlation_id,
        case,
        from_state="RECEIVED",
    )
    db.commit()
    db.refresh(case)
    return case, None


def process_event(
    db: Session, event: EventEnvelope, actor: DemoActor
) -> tuple[WorkflowCase, WorkOrder | None, bool]:
    case, duplicate, event_id = intake_event(db, event, actor)
    if duplicate:
        work_order = db.scalar(select(WorkOrder).where(WorkOrder.case_id == case.id))
        return case, work_order, True
    case, work_order = evaluate_event_resources(db, event_id, actor)
    return case, work_order, False


def create_housekeeping_work_order(
    db: Session,
    bed_id: str,
    cleaning_category: str,
    idempotency_key: str,
    actor: DemoActor,
) -> WorkOrder:
    existing = db.scalar(select(WorkOrder).where(WorkOrder.idempotency_key == idempotency_key))
    bed = db.get(Bed, bed_id)
    if existing is not None:
        if bed is None or existing.bed_code != bed.bed_code:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="This request key is already used for a different bed.",
            )
        return existing

    if bed is None or not bed.active:
        raise HTTPException(status_code=404, detail="Active bed was not found.")
    if bed.occupancy_state != "VACANT" or not bed.vacancy_confirmed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Confirm physical vacancy before creating a cleaning work order.",
        )
    if bed.restriction_status != "NONE":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Clear the bed restriction before creating a cleaning work order.",
        )
    if (
        bed.cleaning_status != "NOT_STARTED"
        or bed.inspection_status != "NOT_STARTED"
        or bed.readiness_status != "NOT_READY"
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This bed already has cleaning, inspection, or readiness activity.",
        )

    control = db.get(SystemControl, "demo-control")
    settings = get_settings()
    if (control.kill_switch_enabled if control else settings.kill_switch_enabled) or (
        control.queue_paused if control else settings.queue_paused
    ):
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Work order creation is paused. Ask an administrator to resume operations.",
        )

    active_case = db.scalar(
        select(WorkflowCase).where(
            WorkflowCase.bed_code == bed.bed_code,
            WorkflowCase.current_state.not_in(("VERIFIED", "FAILED", "RESOLVED")),
        )
    )
    if active_case is not None and (
        active_case.current_state != "VALIDATED"
        or db.scalar(select(WorkOrder.id).where(WorkOrder.case_id == active_case.id))
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active workflow already exists for this bed.",
        )

    now = datetime.now(UTC)
    event_id = f"work-order:{idempotency_key}"
    if active_case is None:
        case_id = str(uuid4())
        correlation_id = str(uuid4())
        case = WorkflowCase(
            id=case_id,
            case_number=f"HF-{now:%Y%m%d}-{case_id[:6].upper()}",
            event_id=event_id,
            correlation_id=correlation_id,
            bed_code=bed.bed_code,
            current_state="VALIDATED",
            policy_version=get_policy_version(),
            source_facts={
                "bed_occupancy_state": bed.occupancy_state,
                "physical_vacancy_confirmed": bed.vacancy_confirmed,
                "restriction_status": bed.restriction_status,
            },
            agent_recommendations={"cleaning_category": cleaning_category},
        )
        db.add(case)
        db.flush()
    else:
        case = active_case
        correlation_id = case.correlation_id

    db.add(
        WorkflowEvent(
            event_id=event_id,
            case_id=case.id,
            source="mock_bed_mgmt",
            event_type="PHYSICAL_VACANCY_CONFIRMED",
            entity_id=bed.bed_code,
            occurred_at=now,
            schema_version="1.0",
            correlation_id=correlation_id,
            payload={
                "physical_vacancy_confirmed": True,
                "cleaning_category": cleaning_category,
            },
            processing_status="PROCESSED",
        )
    )
    work_order_id = str(uuid4())
    work_order = WorkOrder(
        id=work_order_id,
        work_order_code=f"WO-{work_order_id[:8].upper()}",
        case_id=case.id,
        bed_code=bed.bed_code,
        idempotency_key=idempotency_key,
        cleaning_category=cleaning_category,
        status="PENDING",
        sla_due_at=now + timedelta(hours=2),
        sla_status="ON_TRACK",
    )
    db.add(work_order)
    case.current_state = "PLANNED"
    case.agent_recommendations = {"cleaning_category": cleaning_category}
    bed.cleaning_status = "PENDING"
    bed.inspection_status = "NOT_STARTED"
    bed.readiness_status = "NOT_READY"
    write_audit(
        db,
        actor,
        "WORK_ORDER_CREATED",
        correlation_id,
        case,
        from_state="VALIDATED",
        details={"work_order_id": work_order.id, "idempotency_key": idempotency_key},
    )
    db.commit()
    db.refresh(work_order)
    return work_order


def assign_housekeeping_staff(
    db: Session,
    work_order_id: str,
    staff_id: str,
    staff_name: str,
    actor: DemoActor,
) -> WorkOrder:
    work_order = db.get(WorkOrder, work_order_id)
    if work_order is None:
        raise HTTPException(status_code=404, detail="Work order was not found.")
    if work_order.status not in ("PENDING", "ASSIGNED", "REWORK_REQUIRED"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Staff can only be assigned before cleaning starts.",
        )

    existing = db.scalar(
        select(HousekeepingAssignment).where(
            HousekeepingAssignment.work_order_id == work_order.id,
            HousekeepingAssignment.staff_id == staff_id,
            HousekeepingAssignment.active.is_(True),
        )
    )
    if existing is not None:
        return work_order

    for assignment in db.scalars(
        select(HousekeepingAssignment).where(
            HousekeepingAssignment.work_order_id == work_order.id,
            HousekeepingAssignment.active.is_(True),
        )
    ):
        assignment.active = False

    previous_status = work_order.status
    if work_order.status != "REWORK_REQUIRED":
        work_order.status = "ASSIGNED"
    db.add(
        HousekeepingAssignment(
            id=str(uuid4()),
            work_order_id=work_order.id,
            staff_id=staff_id,
            staff_name=staff_name.strip(),
            role="HOUSEKEEPING_STAFF",
            assigned_at=datetime.now(UTC),
            active=True,
        )
    )
    case = get_case_or_404(db, work_order.case_id)
    write_audit(
        db,
        actor,
        "WORK_ORDER_ASSIGNED",
        case.correlation_id,
        case,
        from_state=previous_status,
        details={"work_order_id": work_order.id, "staff_id": staff_id},
    )
    db.commit()
    db.refresh(work_order)
    return work_order


def update_work_order(
    db: Session, work_order_id: str, new_status: str, actor: DemoActor
) -> WorkOrder:
    work_order = db.get(WorkOrder, work_order_id)
    if work_order is None:
        raise HTTPException(status_code=404, detail="Work order was not found.")
    allowed = {
        "PENDING": "IN_PROGRESS",
        "ASSIGNED": "IN_PROGRESS",
        "REWORK_REQUIRED": "IN_PROGRESS",
        "IN_PROGRESS": "COMPLETED",
    }
    if allowed.get(work_order.status) != new_status:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"This work order cannot move from {work_order.status} to {new_status}.",
        )

    case = get_case_or_404(db, work_order.case_id)
    bed = db.scalar(select(Bed).where(Bed.bed_code == work_order.bed_code))
    if bed is None:
        raise HTTPException(status_code=409, detail="The work order bed is no longer available.")
    if bed.occupancy_state != "VACANT" or not bed.vacancy_confirmed:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cleaning cannot continue until physical vacancy is confirmed.",
        )
    if bed.restriction_status != "NONE":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An active bed restriction prevents cleaning.",
        )
    if new_status == "IN_PROGRESS" and not db.scalar(
        select(HousekeepingAssignment.id).where(
            HousekeepingAssignment.work_order_id == work_order.id,
            HousekeepingAssignment.active.is_(True),
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Assign housekeeping staff before starting cleaning.",
        )
    previous_status = work_order.status
    work_order.status = new_status
    now = datetime.now(UTC)
    sla_due_at = work_order.sla_due_at
    if sla_due_at.tzinfo is None:
        sla_due_at = sla_due_at.replace(tzinfo=UTC)
    if new_status == "IN_PROGRESS":
        work_order.started_at = now
        remaining = sla_due_at - now
        work_order.sla_status = (
            "BREACHED"
            if remaining.total_seconds() < 0
            else "AT_RISK"
            if remaining <= timedelta(minutes=30)
            else "ON_TRACK"
        )
        bed.cleaning_status = "IN_PROGRESS"
        if previous_status == "REWORK_REQUIRED":
            bed.inspection_status = "NOT_STARTED"
            bed.readiness_status = "NOT_READY"
            case.current_state = "PLANNED"
            case.exception_type = None
            case.exception_reason = None
    else:
        work_order.completed_at = now
        work_order.sla_status = "ON_TRACK" if now <= sla_due_at else "BREACHED"
        bed.cleaning_status = "COMPLETED"
        bed.inspection_status = "PENDING"
        case.current_state = "AWAITING_APPROVAL"
        case.exception_type = None
        case.exception_reason = None
        create_workflow_alert(
            db,
            case,
            bed,
            "MISSING_INSPECTION",
            "Inspection needed",
            (
                "Cleaning is complete. An Inspector must record the checklist result "
                "before readiness verification."
            ),
            work_order=work_order,
        )
    if work_order.sla_status in ("AT_RISK", "BREACHED"):
        create_workflow_alert(
            db,
            case,
            bed,
            "CLEANING_DELAY",
            "Cleaning is at risk of delay"
            if work_order.sla_status == "AT_RISK"
            else "Cleaning SLA was missed",
            f"Work order {work_order.work_order_code} is {work_order.sla_status.lower()}.",
            severity="WARNING" if work_order.sla_status == "AT_RISK" else "CRITICAL",
            work_order=work_order,
        )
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
    if db.scalar(
        select(Inspection.id).where(
            Inspection.work_order_id == work_order_id,
            Inspection.inspected_at >= work_order.completed_at,
        )
    ):
        raise HTTPException(
            status_code=409,
            detail="This cleaning cycle already has an inspection result.",
        )

    case = get_case_or_404(db, work_order.case_id)
    bed = db.scalar(select(Bed).where(Bed.bed_code == work_order.bed_code))
    if bed is None:
        raise HTTPException(status_code=409, detail="The work order bed is no longer available.")
    if (
        case.current_state != "AWAITING_APPROVAL"
        or bed.occupancy_state != "VACANT"
        or not bed.vacancy_confirmed
        or bed.cleaning_status != "COMPLETED"
        or bed.restriction_status != "NONE"
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                "Inspection requires confirmed vacancy, completed cleaning, and no active "
                "restriction."
            ),
        )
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
    cleared_alert_ids = []
    for alert in db.scalars(
        select(Alert).where(
            Alert.related_work_order_id == work_order.id,
            Alert.category == "MISSING_INSPECTION",
            Alert.status.in_(("NEW", "ACKNOWLEDGED")),
        )
    ):
        alert.status = "RESOLVED"
        alert.resolved_by = actor.actor
        alert.resolved_at = datetime.now(UTC)
        alert.resolution_notes = "Inspection recorded; the missing-inspection condition is cleared."
        cleared_alert_ids.append(alert.id)
    bed.inspection_status = "PENDING" if checklist_passed else "REJECTED"
    if checklist_passed:
        for approval in db.scalars(
            select(Approval).where(
                Approval.case_id == case.id,
                Approval.status == "PENDING",
            )
        ):
            approval.status = "EXPIRED"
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
        case.exception_type = "FAILED_INSPECTION"
        case.exception_reason = "Inspection failed; corrective cleaning is required."
        work_order.status = "REWORK_REQUIRED"
        bed.cleaning_status = "PENDING"
        create_workflow_alert(
            db,
            case,
            bed,
            "FAILED_INSPECTION",
            "Inspection failed - corrective cleaning required",
            case.exception_reason,
            work_order=work_order,
        )
    write_audit(
        db,
        actor,
        "INSPECTION_RECORDED",
        case.correlation_id,
        case,
        from_state="AWAITING_APPROVAL",
        details={
            "inspection_id": inspection.id,
            "checklist_passed": checklist_passed,
            "cleared_alert_ids": cleared_alert_ids,
        },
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
        db.scalar(
            select(Inspection)
            .where(Inspection.work_order_id == work_order.id)
            .order_by(Inspection.inspected_at.desc())
        )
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
    if work_order is None or work_order.status != "COMPLETED" or work_order.completed_at is None:
        raise HTTPException(
            status_code=409, detail="Completed cleaning is required before readiness approval."
        )
    approval = db.scalar(
        select(Approval)
        .where(Approval.case_id == case.id, Approval.status == "PENDING")
        .order_by(Approval.created_at.desc())
    )
    if approval is None or approval.status != "PENDING":
        raise HTTPException(status_code=409, detail="A current bed-readiness approval is required.")
    if approval.inspection_id != inspection.id:
        raise HTTPException(
            status_code=409,
            detail="The approval does not match the latest inspection evidence.",
        )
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
    if (
        bed.occupancy_state != "VACANT"
        or not bed.vacancy_confirmed
        or bed.cleaning_status != "COMPLETED"
        or bed.inspection_status != "PENDING"
    ):
        raise HTTPException(
            status_code=409,
            detail=(
                "Readiness requires confirmed vacancy, completed cleaning, and a passed inspection."
            ),
        )
    if bed.restriction_status != "NONE":
        case.current_state = "ESCALATED"
        case.exception_type = "BED_RESTRICTION"
        case.exception_reason = "A bed restriction became active before the readiness update."
        create_workflow_alert(
            db,
            case,
            bed,
            "RESTRICTION",
            "Bed restriction prevents readiness",
            case.exception_reason,
            work_order=work_order,
        )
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
        create_workflow_alert(
            db,
            case,
            bed,
            "CONNECTOR_FAILURE",
            "Bed connector could not update readiness",
            (
                "The simulated bed connector failed all configured attempts. "
                "The bed remains not ready."
            ),
            severity="CRITICAL",
            work_order=work_order,
        )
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
        create_workflow_alert(
            db,
            case,
            bed,
            "VERIFICATION_FAILURE",
            "Readiness verification failed",
            case.exception_reason,
            severity="CRITICAL",
            work_order=work_order,
        )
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
