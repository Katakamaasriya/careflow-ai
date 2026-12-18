"""HTTP endpoints for the synthetic HealthFlow workflow."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.connectors.mock_bed_management import set_fault_mode
from app.core.auth import DemoActor, get_demo_actor, require_roles
from app.db.base import get_db
from app.db.models import AuditLog, Bed, Inspection, WorkflowCase, WorkOrder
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
