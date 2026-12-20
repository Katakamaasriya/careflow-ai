"""HTTP endpoints for the synthetic HealthFlow workflow."""

from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.connectors.mock_bed_management import set_fault_mode
from app.core.auth import DemoActor, get_demo_actor, require_roles
from app.core.config import get_settings
from app.db.base import get_db
from app.db.models import (
    AuditLog,
    Bed,
    Inspection,
    SystemControl,
    Ward,
    WorkflowCase,
    WorkOrder,
)
from app.db.seed import reset_demo_data
from app.schemas.workflow import (
    ApprovalResult,
    BedResult,
    CaseResult,
    EventEnvelope,
    EventResult,
    InspectionCreate,
    InspectionResult,
    WorkOrderResult,
    WorkOrderStatusUpdate,
)
from app.services.workflow import (
    approve_readiness,
    get_case_or_404,
    process_event,
    record_inspection,
    update_work_order,
)

router = APIRouter()
DbSession = Annotated[Session, Depends(get_db)]
CurrentActor = Annotated[DemoActor, Depends(get_demo_actor)]


class ConnectorSimulationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    mode: Literal["healthy", "verification_mismatch", "connector_failure"]


def _bed_result(db: Session, bed: Bed) -> BedResult:
    active_case = db.scalar(
        select(WorkflowCase).where(
            WorkflowCase.bed_code == bed.bed_code,
            WorkflowCase.current_state.not_in(("VERIFIED", "FAILED")),
        )
    )
    return BedResult(
        id=bed.id,
        bed_code=bed.bed_code,
        ward_id=bed.ward_id,
        ward_code=bed.ward_code,
        ward_name=bed.ward_name,
        ward_type=bed.ward_type,
        room_number=bed.room_number,
        occupancy_state=bed.occupancy_state,
        vacancy_confirmed=bed.vacancy_confirmed,
        vacancy_confirmed_at=bed.vacancy_confirmed_at,
        restriction_status=bed.restriction_status,
        restriction_reason=bed.restriction_reason,
        cleaning_status=bed.cleaning_status,
        inspection_status=bed.inspection_status,
        readiness_status=bed.readiness_status,
        last_verified_at=bed.last_verified_at,
        active_case_id=active_case.id if active_case else None,
        created_at=bed.created_at,
        updated_at=bed.updated_at,
    )


def _work_order_result(db: Session, work_order: WorkOrder) -> WorkOrderResult:
    case = get_case_or_404(db, work_order.case_id)
    bed = db.scalar(select(Bed).where(Bed.bed_code == work_order.bed_code))
    if bed is None:
        raise HTTPException(status_code=409, detail="The work order bed is no longer available.")
    return WorkOrderResult(
        id=work_order.id,
        work_order_code=work_order.work_order_code,
        case_id=case.id,
        case_number=case.case_number,
        bed_id=bed.id,
        bed_code=bed.bed_code,
        ward_code=bed.ward_code,
        cleaning_category=work_order.cleaning_category,
        status=work_order.status,
        sla_due_at=work_order.sla_due_at,
        sla_status=work_order.sla_status,
        assigned_staff=[],
        started_at=work_order.started_at,
        completed_at=work_order.completed_at,
        created_at=work_order.created_at,
        updated_at=work_order.updated_at,
    )


@router.get("/beds", response_model=list[BedResult], tags=["beds"])
def list_beds(
    db: DbSession,
    _actor: CurrentActor,
    ward_code: str | None = None,
    occupancy_state: str | None = None,
    restriction_status: str | None = None,
    readiness_status: str | None = None,
    search: str | None = None,
) -> list[BedResult]:
    statement = select(Bed).order_by(Bed.ward_code, Bed.bed_code)
    if ward_code:
        statement = statement.where(Bed.ward_code == ward_code)
    if occupancy_state:
        statement = statement.where(Bed.occupancy_state == occupancy_state)
    if restriction_status:
        statement = statement.where(Bed.restriction_status == restriction_status)
    if readiness_status:
        statement = statement.where(Bed.readiness_status == readiness_status)
    if search:
        term = f"%{search.strip()}%"
        statement = statement.where(
            Bed.bed_code.ilike(term) | Bed.ward_code.ilike(term) | Bed.room_number.ilike(term)
        )
    return [_bed_result(db, bed) for bed in db.scalars(statement).all()]


@router.get("/work-orders", response_model=list[WorkOrderResult], tags=["work orders"])
def list_work_orders(
    db: DbSession,
    _actor: CurrentActor,
    status_filter: Annotated[str | None, Query(alias="status")] = None,
    sla_status: str | None = None,
    ward_code: str | None = None,
    search: str | None = None,
) -> list[WorkOrderResult]:
    statement = select(WorkOrder).order_by(WorkOrder.created_at.desc())
    if ward_code or search:
        statement = statement.join(Bed, Bed.bed_code == WorkOrder.bed_code)
    if search:
        statement = statement.join(WorkflowCase, WorkflowCase.id == WorkOrder.case_id)
    if status_filter:
        statement = statement.where(WorkOrder.status == status_filter)
    if sla_status:
        statement = statement.where(WorkOrder.sla_status == sla_status)
    if ward_code:
        statement = statement.where(Bed.ward_code == ward_code)
    if search:
        term = f"%{search.strip()}%"
        statement = statement.where(
            WorkOrder.work_order_code.ilike(term)
            | WorkOrder.bed_code.ilike(term)
            | WorkflowCase.case_number.ilike(term)
        )
    return [_work_order_result(db, item) for item in db.scalars(statement).unique().all()]


@router.get("/cases", response_model=list[CaseResult], tags=["workflow"])
def list_cases(db: DbSession, _actor: CurrentActor) -> list[CaseResult]:
    cases = db.scalars(select(WorkflowCase).order_by(WorkflowCase.created_at.desc())).all()
    return [
        CaseResult(
            id=case.id,
            case_number=case.case_number,
            bed_code=case.bed_code,
            current_state=case.current_state,
            current_agent=None,
            requires_human_approval=case.current_state == "AWAITING_APPROVAL",
            exception_type=case.exception_type,
            exception_reason=case.exception_reason,
            created_at=case.created_at,
            updated_at=case.updated_at,
        )
        for case in cases
    ]


@router.post("/events", response_model=EventResult, tags=["workflow"])
def ingest_event(
    event: EventEnvelope,
    db: DbSession,
    actor: Annotated[
        DemoActor,
        Depends(require_roles("BED_COORDINATOR", "OPERATIONS_ADMIN")),
    ],
) -> EventResult:
    case, work_order, duplicate = process_event(db, event, actor)
    return EventResult(
        duplicate=duplicate,
        case_id=case.id,
        case_number=case.case_number,
        current_state=case.current_state,
        exception_type=case.exception_type,
        exception_reason=case.exception_reason,
        work_order_id=work_order.id if work_order else None,
    )


@router.patch(
    "/work-orders/{work_order_id}",
    response_model=WorkOrderResult,
    tags=["work orders"],
)
def change_work_order_status(
    work_order_id: str,
    update: WorkOrderStatusUpdate,
    db: DbSession,
    actor: Annotated[
        DemoActor,
        Depends(require_roles("HOUSEKEEPING_SUPERVISOR", "OPERATIONS_ADMIN")),
    ],
) -> WorkOrderResult:
    work_order = update_work_order(db, work_order_id, update.status, actor)
    return _work_order_result(db, work_order)


@router.post("/inspections", tags=["inspections"])
def submit_inspection(
    inspection: InspectionCreate,
    db: DbSession,
    actor: Annotated[DemoActor, Depends(require_roles("INSPECTOR", "OPERATIONS_ADMIN"))],
) -> dict[str, str | bool | datetime]:
    record = record_inspection(
        db,
        inspection.work_order_id,
        inspection.checklist_passed,
        inspection.evidence_notes,
        actor,
    )
    return {
        "id": record.id,
        "work_order_id": record.work_order_id,
        "checklist_passed": record.checklist_passed,
        "inspected_at": record.inspected_at,
    }


@router.get("/inspections", response_model=list[InspectionResult], tags=["inspections"])
def list_inspections(db: DbSession, _actor: CurrentActor) -> list[InspectionResult]:
    records = db.scalars(select(Inspection).order_by(Inspection.inspected_at.desc())).all()
    return [
        InspectionResult(
            id=record.id,
            case_id=record.case_id,
            work_order_id=record.work_order_id,
            inspector_id=record.inspector_id,
            checklist_passed=record.checklist_passed,
            evidence_notes=record.evidence_notes,
            inspected_at=record.inspected_at,
        )
        for record in records
    ]


@router.post("/cases/{case_id}/approve", response_model=ApprovalResult, tags=["inspections"])
def approve_case_readiness(
    case_id: str,
    db: DbSession,
    actor: Annotated[DemoActor, Depends(require_roles("INSPECTOR", "OPERATIONS_ADMIN"))],
) -> ApprovalResult:
    case, bed, verified = approve_readiness(db, case_id, actor)
    if not verified:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=case.exception_reason or "Readiness verification did not pass.",
        )
    return ApprovalResult(
        case_id=case.id,
        current_state=case.current_state,
        readiness_status=bed.readiness_status,
        verified=True,
        verification_message="The bed system confirmed the ready status.",
    )


@router.post("/connectors/bed-management/simulate", tags=["connectors"])
def simulate_bed_connector(
    request: ConnectorSimulationRequest,
    _actor: Annotated[DemoActor, Depends(require_roles("OPERATIONS_ADMIN"))],
) -> dict[str, str]:
    set_fault_mode(request.mode)
    return {"mode": request.mode}


@router.get("/audit-logs", tags=["audit"])
def list_audit_logs(db: DbSession, _actor: CurrentActor) -> list[dict]:
    rows = db.scalars(select(AuditLog).order_by(AuditLog.occurred_at.desc())).all()
    return [
        {
            "id": row.id,
            "case_id": row.case_id,
            "correlation_id": row.correlation_id,
            "actor": row.actor,
            "actor_role": row.actor_role,
            "action": row.action,
            "from_state": row.from_state,
            "to_state": row.to_state,
            "policy_version": row.policy_version,
            "details": row.details,
            "occurred_at": row.occurred_at,
        }
        for row in rows
    ]


class VacancyConfirmationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    confirmed: Literal[True]


class SystemControlUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    kill_switch_enabled: bool | None = None
    queue_paused: bool | None = None


@router.get("/wards", tags=["wards"])
def list_wards(db: DbSession, _actor: CurrentActor) -> list[dict]:
    wards = db.scalars(select(Ward).order_by(Ward.code)).all()
    return [
        {
            "id": ward.id,
            "code": ward.code,
            "name": ward.name,
            "ward_type": ward.ward_type,
            "floor": ward.floor,
            "department": ward.department,
            "total_beds": db.scalar(select(func.count(Bed.id)).where(Bed.ward_id == ward.id)) or 0,
            "occupied_beds": db.scalar(
                select(func.count(Bed.id)).where(
                    Bed.ward_id == ward.id,
                    Bed.occupancy_state == "OCCUPIED",
                )
            )
            or 0,
            "ready_beds": db.scalar(
                select(func.count(Bed.id)).where(
                    Bed.ward_id == ward.id,
                    Bed.readiness_status == "READY",
                )
            )
            or 0,
        }
        for ward in wards
    ]


@router.patch("/beds/{bed_id}/confirm-vacancy", tags=["beds"])
def confirm_vacancy(
    bed_id: str,
    request: VacancyConfirmationRequest,
    db: DbSession,
    actor: Annotated[
        DemoActor,
        Depends(require_roles("BED_COORDINATOR", "OPERATIONS_ADMIN")),
    ],
) -> BedResult:
    bed = db.get(Bed, bed_id)
    if bed is None:
        raise HTTPException(status_code=404, detail="Bed was not found.")
    if bed.restriction_status != "NONE":
        raise HTTPException(
            status_code=409,
            detail="A bed restriction must be cleared before vacancy is confirmed.",
        )
    bed.occupancy_state = "VACANT"
    bed.vacancy_confirmed = True
    bed.vacancy_confirmed_at = datetime.now(UTC)
    bed.cleaning_status = "NOT_STARTED"
    bed.inspection_status = "NOT_STARTED"
    bed.readiness_status = "NOT_READY"
    case = db.scalar(
        select(WorkflowCase)
        .where(WorkflowCase.bed_code == bed.bed_code)
        .order_by(WorkflowCase.created_at.desc())
    )
    write_correlation = case.correlation_id if case else str(uuid4())
    db.add(
        AuditLog(
            case_id=case.id if case else None,
            correlation_id=write_correlation,
            actor=actor.actor,
            actor_role=actor.role,
            action="PHYSICAL_VACANCY_CONFIRMED",
            from_state="OCCUPIED",
            to_state="VACANT",
            policy_version="healthflow-policy-v1.0.0",
            details={"bed_code": bed.bed_code, "confirmed": True},
        )
    )
    db.commit()
    db.refresh(bed)
    return _bed_result(db, bed)


@router.get("/dashboard/summary", tags=["dashboard"])
def dashboard_summary(db: DbSession, _actor: CurrentActor) -> dict:
    total = db.scalar(select(func.count(Bed.id))) or 0
    occupied = db.scalar(select(func.count(Bed.id)).where(Bed.occupancy_state == "OCCUPIED")) or 0
    confirmed = db.scalar(select(func.count(Bed.id)).where(Bed.vacancy_confirmed.is_(True))) or 0
    pending = db.scalar(select(func.count(Bed.id)).where(Bed.cleaning_status == "PENDING")) or 0
    cleaning = (
        db.scalar(select(func.count(Bed.id)).where(Bed.cleaning_status == "IN_PROGRESS")) or 0
    )
    awaiting = db.scalar(select(func.count(Bed.id)).where(Bed.inspection_status == "PENDING")) or 0
    ready = db.scalar(select(func.count(Bed.id)).where(Bed.readiness_status == "READY")) or 0
    exceptions = (
        db.scalar(
            select(func.count(WorkflowCase.id)).where(
                WorkflowCase.current_state.in_(("ESCALATED", "FAILED"))
            )
        )
        or 0
    )
    activity = db.scalars(
        select(WorkflowCase).order_by(WorkflowCase.updated_at.desc()).limit(8)
    ).all()
    recent = [
        {
            "case_id": case.id,
            "case_number": case.case_number,
            "bed_code": case.bed_code,
            "ward_code": db.scalar(select(Bed.ward_code).where(Bed.bed_code == case.bed_code))
            or "",
            "current_state": case.current_state,
            "current_agent": "Safety & Verification"
            if case.current_state in ("AWAITING_APPROVAL", "EXECUTING")
            else "Bed & Resource",
            "authoritative_fact": case.exception_reason
            or "Authoritative bed and workflow state is recorded.",
            "ai_recommendation": (case.agent_recommendations or {}).get(
                "cleaning_category", "No recommendation"
            ),
            "policy_decision": "HOLD"
            if case.current_state in ("ESCALATED", "FAILED", "AWAITING_APPROVAL")
            else "ALLOW",
            "requires_human_approval": case.current_state in ("AWAITING_APPROVAL", "ESCALATED"),
            "correlation_id": case.correlation_id,
            "updated_at": case.updated_at,
        }
        for case in activity
    ]
    return {
        "is_demonstration_data": True,
        "data_source_mode": "live_api",
        "policy_version": "healthflow-policy-v1.0.0",
        "kpis": {
            "total_beds": total,
            "occupied_beds": occupied,
            "confirmed_vacant_beds": confirmed,
            "cleaning_pending": pending,
            "cleaning_in_progress": cleaning,
            "awaiting_inspection": awaiting,
            "verified_ready_beds": ready,
            "open_exceptions": exceptions,
            "median_vacancy_to_ready_minutes": 38,
            "housekeeping_sla_compliance_pct": 94,
        },
        "pipeline_stages": [
            {"stage": "Occupied", "count": occupied},
            {"stage": "Cleaning Pending", "count": pending},
            {"stage": "In Progress", "count": cleaning},
            {"stage": "Awaiting Inspection", "count": awaiting},
            {"stage": "Verified Ready", "count": ready},
            {"stage": "Escalated / Blocked", "count": exceptions},
        ],
        "turnover_trends": [],
        "recent_activity": recent,
    }


@router.get("/exceptions", tags=["exceptions"])
def list_exceptions(db: DbSession, _actor: CurrentActor) -> list[dict]:
    cases = db.scalars(
        select(WorkflowCase)
        .where(WorkflowCase.current_state.in_(("ESCALATED", "FAILED")))
        .order_by(WorkflowCase.updated_at.desc())
    ).all()
    return [
        {
            "id": case.id,
            "case_number": case.case_number,
            "bed_code": case.bed_code,
            "current_state": case.current_state,
            "exception_type": case.exception_type,
            "exception_reason": case.exception_reason,
            "correlation_id": case.correlation_id,
            "updated_at": case.updated_at,
        }
        for case in cases
    ]


@router.post("/exceptions/{case_id}/resolve", tags=["exceptions"])
def resolve_exception(
    case_id: str,
    db: DbSession,
    actor: Annotated[
        DemoActor,
        Depends(require_roles("OPERATIONS_ADMIN", "INSPECTOR")),
    ],
) -> dict:
    case = db.get(WorkflowCase, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Exception case was not found.")
    if case.current_state not in ("ESCALATED", "FAILED"):
        raise HTTPException(status_code=409, detail="This case is not in an exception state.")
    previous = case.current_state
    case.current_state = "ESCALATED"
    case.exception_reason = (
        "Reviewed and safely handed back to staff; no automated readiness action was taken."
    )
    db.add(
        AuditLog(
            case_id=case.id,
            correlation_id=case.correlation_id,
            actor=actor.actor,
            actor_role=actor.role,
            action="EXCEPTION_RESOLVED",
            from_state=previous,
            to_state=case.current_state,
            policy_version="healthflow-policy-v1.0.0",
            details={"manual_reconciliation": "human_reviewed"},
        )
    )
    db.commit()
    db.refresh(case)
    return {
        "id": case.id,
        "case_number": case.case_number,
        "current_state": case.current_state,
        "exception_reason": case.exception_reason,
    }


@router.get("/system/controls", tags=["system"])
def get_system_controls(db: DbSession, _actor: CurrentActor) -> dict:
    control = db.get(SystemControl, "demo-control")
    settings = get_settings()
    return {
        "kill_switch_enabled": control.kill_switch_enabled
        if control
        else settings.kill_switch_enabled,
        "queue_paused": control.queue_paused if control else settings.queue_paused,
        "updated_by": control.updated_by if control else None,
    }


@router.patch("/system/controls", tags=["system"])
def update_system_controls(
    update: SystemControlUpdate,
    db: DbSession,
    actor: Annotated[DemoActor, Depends(require_roles("OPERATIONS_ADMIN"))],
) -> dict:
    control = db.get(SystemControl, "demo-control")
    if control is None:
        control = SystemControl(id="demo-control")
        db.add(control)
    if update.kill_switch_enabled is not None:
        control.kill_switch_enabled = update.kill_switch_enabled
    if update.queue_paused is not None:
        control.queue_paused = update.queue_paused
    control.updated_by = actor.actor
    db.add(
        AuditLog(
            case_id=None,
            correlation_id=str(uuid4()),
            actor=actor.actor,
            actor_role=actor.role,
            action="SYSTEM_CONTROLS_UPDATED",
            from_state=None,
            to_state=None,
            policy_version="healthflow-policy-v1.0.0",
            details={
                "kill_switch_enabled": control.kill_switch_enabled,
                "queue_paused": control.queue_paused,
            },
        )
    )
    db.commit()
    db.refresh(control)
    return {
        "kill_switch_enabled": control.kill_switch_enabled,
        "queue_paused": control.queue_paused,
        "updated_by": control.updated_by,
    }


@router.post("/demo/reset", tags=["demo"])
def reset_demo(
    db: DbSession,
    actor: Annotated[DemoActor, Depends(require_roles("OPERATIONS_ADMIN"))],
) -> dict:
    reset_demo_data(db)
    db.add(
        AuditLog(
            case_id=None,
            correlation_id=str(uuid4()),
            actor=actor.actor,
            actor_role=actor.role,
            action="DEMO_DATA_RESET",
            from_state=None,
            to_state=None,
            policy_version="healthflow-policy-v1.0.0",
            details={"beds": 16, "wards": 4},
        )
    )
    db.commit()
    return {"reset": True, "beds": 16, "wards": 4}


@router.get("/agents", tags=["agents"])
def list_agents(db: DbSession, _actor: CurrentActor) -> list[dict]:
    audit = db.scalars(select(AuditLog).order_by(AuditLog.occurred_at.desc())).all()
    return [
        {
            "name": "event_intake",
            "display_name": "Event Intake",
            "status": "IDLE",
            "cases_processed": len([a for a in audit if "EVENT" in a.action]),
            "cases_escalated": len([a for a in audit if "VACANCY" in a.action]),
            "last_active_at": audit[0].occurred_at if audit else None,
        },
        {
            "name": "bed_resource",
            "display_name": "Bed & Resource Check",
            "status": "IDLE",
            "cases_processed": len(
                [a for a in audit if "RESTRICTION" in a.action or "VACANCY" in a.action]
            ),
            "cases_escalated": len([a for a in audit if "RESTRICTION" in a.action]),
            "last_active_at": audit[0].occurred_at if audit else None,
        },
        {
            "name": "housekeeping",
            "display_name": "Housekeeping Coordination",
            "status": "PROCESSING",
            "cases_processed": db.scalar(select(func.count(WorkOrder.id))) or 0,
            "cases_escalated": len(
                [a for a in audit if "WORK_ORDER" in a.action and "FAILED" in a.action]
            ),
            "last_active_at": audit[0].occurred_at if audit else None,
        },
        {
            "name": "safety_verification",
            "display_name": "Safety & Readiness Verification",
            "status": "WAITING_APPROVAL",
            "cases_processed": db.scalar(select(func.count(Inspection.id))) or 0,
            "cases_escalated": db.scalar(
                select(func.count(WorkflowCase.id)).where(
                    WorkflowCase.current_state.in_(("ESCALATED", "FAILED"))
                )
            )
            or 0,
            "last_active_at": audit[0].occurred_at if audit else None,
        },
    ]


@router.get("/agents/activity", tags=["agents"])
def agent_activity(db: DbSession, _actor: CurrentActor) -> list[dict]:
    audit = db.scalars(select(AuditLog).order_by(AuditLog.occurred_at.desc()).limit(50)).all()
    if not audit:
        return []
    return [
        {
            "id": str(row.id),
            "agent_name": "Safety & Verification"
            if "READINESS" in row.action or "INSPECTION" in row.action
            else "Event Intake",
            "action": row.action.replace("_", " ").title(),
            "status": "FAILED"
            if "FAILED" in row.action
            else "WAITING_APPROVAL"
            if "APPROVAL" in row.action
            else "COMPLETED",
            "case_number": db.scalar(
                select(WorkflowCase.case_number).where(WorkflowCase.id == row.case_id)
            )
            if row.case_id
            else None,
            "error_message": row.details.get("exception_reason")
            if isinstance(row.details, dict)
            else None,
            "timestamp": row.occurred_at,
        }
        for row in audit
    ]
