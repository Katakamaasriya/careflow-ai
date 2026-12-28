"""HTTP endpoints for the synthetic HealthFlow workflow."""

from datetime import UTC, datetime
from statistics import median
from typing import Annotated, Literal
from uuid import uuid4

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.connectors.mock_bed_management import set_fault_mode
from app.core.auth import DemoActor, get_demo_actor, require_roles
from app.core.config import get_settings
from app.db.base import get_db
from app.db.models import (
    AgentExecution,
    AuditLog,
    Bed,
    HousekeepingAssignment,
    Inspection,
    SystemControl,
    Ward,
    WorkflowCase,
    WorkOrder,
)
from app.db.seed import reset_demo_data
from app.schemas.workflow import (
    AgentExecutionResult,
    ApprovalResult,
    BedResult,
    CaseResult,
    EventEnvelope,
    EventResult,
    ExceptionResolution,
    InspectionCreate,
    InspectionResult,
    OccupancyUpdate,
    RestrictionUpdate,
    WorkOrderAssignmentCreate,
    WorkOrderCreate,
    WorkOrderResult,
    WorkOrderStatusUpdate,
)
from app.services.agent_orchestration import run_agent_graph
from app.services.workflow import get_case_or_404, get_policy_version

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
            WorkflowCase.current_state.not_in(("VERIFIED", "FAILED", "RESOLVED")),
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
        active=bed.active,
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
        assigned_staff=[
            {
                "staff_id": assignment.staff_id,
                "staff_name": assignment.staff_name,
                "role": assignment.role,
                "assigned_at": assignment.assigned_at,
                "active": assignment.active,
            }
            for assignment in db.scalars(
                select(HousekeepingAssignment)
                .where(HousekeepingAssignment.work_order_id == work_order.id)
                .order_by(HousekeepingAssignment.assigned_at.desc())
            ).all()
        ],
        started_at=work_order.started_at,
        completed_at=work_order.completed_at,
        created_at=work_order.created_at,
        updated_at=work_order.updated_at,
    )


@router.get("/beds", response_model=list[BedResult], tags=["beds"])
def list_beds(
    db: DbSession,
    actor: CurrentActor,
    ward_code: str | None = None,
    ward_id: str | None = None,
    ward_type: str | None = None,
    occupancy_state: str | None = None,
    restriction_status: str | None = None,
    cleaning_status: str | None = None,
    inspection_status: str | None = None,
    readiness_status: str | None = None,
    search: str | None = None,
    include_inactive: bool = False,
) -> list[BedResult]:
    statement = select(Bed).order_by(Bed.ward_code, Bed.bed_code)
    if include_inactive and actor.role != "OPERATIONS_ADMIN":
        raise HTTPException(status_code=403, detail="Only Operations Admin can view inactive beds.")
    if not include_inactive:
        statement = statement.where(Bed.active.is_(True))
    if ward_code:
        statement = statement.where(Bed.ward_code == ward_code)
    if ward_id:
        statement = statement.where(Bed.ward_id == ward_id)
    if ward_type:
        statement = statement.where(Bed.ward_type == ward_type)
    if occupancy_state:
        statement = statement.where(Bed.occupancy_state == occupancy_state)
    if restriction_status:
        statement = statement.where(Bed.restriction_status == restriction_status)
    if cleaning_status:
        statement = statement.where(Bed.cleaning_status == cleaning_status)
    if inspection_status:
        statement = statement.where(Bed.inspection_status == inspection_status)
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


@router.post("/work-orders", response_model=WorkOrderResult, tags=["work orders"])
def create_work_order(
    request: WorkOrderCreate,
    db: DbSession,
    actor: Annotated[
        DemoActor,
        Depends(require_roles("HOUSEKEEPING_SUPERVISOR", "OPERATIONS_ADMIN")),
    ],
) -> WorkOrderResult:
    _, result = run_agent_graph(
        db,
        "work_order_create",
        actor,
        args={
            "bed_id": request.bed_id,
            "cleaning_category": request.cleaning_category,
            "idempotency_key": request.idempotency_key,
        },
    )
    work_order = db.get(WorkOrder, result["work_order_id"])
    if work_order is None:
        raise HTTPException(status_code=500, detail="The created work order could not be loaded.")
    return _work_order_result(db, work_order)


@router.post(
    "/work-orders/{work_order_id}/assign",
    response_model=WorkOrderResult,
    tags=["work orders"],
)
def assign_work_order(
    work_order_id: str,
    request: WorkOrderAssignmentCreate,
    db: DbSession,
    actor: Annotated[
        DemoActor,
        Depends(require_roles("HOUSEKEEPING_SUPERVISOR", "OPERATIONS_ADMIN")),
    ],
) -> WorkOrderResult:
    _, result = run_agent_graph(
        db,
        "work_order_assign",
        actor,
        args={
            "work_order_id": work_order_id,
            "staff_id": request.staff_id,
            "staff_name": request.staff_name,
        },
    )
    work_order = db.get(WorkOrder, result["work_order_id"])
    if work_order is None:
        raise HTTPException(status_code=500, detail="The assigned work order could not be loaded.")
    return _work_order_result(db, work_order)


@router.get("/cases", response_model=list[CaseResult], tags=["workflow"])
def list_cases(db: DbSession, _actor: CurrentActor) -> list[CaseResult]:
    cases = db.scalars(select(WorkflowCase).order_by(WorkflowCase.created_at.desc())).all()
    bed_codes = {case.bed_code for case in cases}
    ward_code_by_bed = (
        dict(
            db.execute(
                select(Bed.bed_code, Bed.ward_code).where(Bed.bed_code.in_(bed_codes))
            ).all()
        )
        if bed_codes
        else {}
    )
    current_agent_by_state = {
        "RECEIVED": "INTAKE_VALIDATION",
        "VALIDATED": "HOUSEKEEPING",
        "PLANNED": "HOUSEKEEPING",
        "AWAITING_APPROVAL": "SAFETY_VERIFICATION",
        "EXECUTING": "SAFETY_VERIFICATION",
    }
    return [
        CaseResult(
            id=case.id,
            case_number=case.case_number,
            bed_code=case.bed_code,
            ward_code=ward_code_by_bed.get(case.bed_code, ""),
            current_state=case.current_state,
            current_agent=current_agent_by_state.get(case.current_state),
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
    raw_event: Annotated[object, Body()],
    db: DbSession,
    actor: Annotated[
        DemoActor,
        Depends(require_roles("BED_COORDINATOR", "OPERATIONS_ADMIN")),
    ],
) -> EventResult:
    if not isinstance(raw_event, dict):
        run_agent_graph(
            db,
            "invalid_event",
            actor,
            validation_error="Event body must be a JSON object.",
        )
        raise HTTPException(status_code=422, detail="Event body must be a JSON object.")
    try:
        event = EventEnvelope.model_validate(raw_event)
    except ValidationError as exc:
        reasons = "; ".join(error["msg"] for error in exc.errors())
        metadata = {
            key: str(raw_event[key])
            for key in ("event_id", "correlation_id", "entity_id")
            if isinstance(raw_event.get(key), (str, int))
        }
        run_agent_graph(
            db,
            "invalid_event",
            actor,
            validation_error=f"Event validation failed: {reasons}",
            invalid_event_metadata=metadata,
        )
        raise HTTPException(status_code=422, detail=f"Event validation failed: {reasons}") from exc
    _, result = run_agent_graph(db, "event", actor, event=event)
    case = get_case_or_404(db, result["case_id"] or "")
    work_order = db.scalar(select(WorkOrder).where(WorkOrder.case_id == case.id))
    return EventResult(
        duplicate=result.get("duplicate", False),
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
    _, result = run_agent_graph(
        db,
        "work_order_update",
        actor,
        args={"work_order_id": work_order_id, "status": update.status},
    )
    work_order = db.get(WorkOrder, result["work_order_id"])
    if work_order is None:
        raise HTTPException(status_code=500, detail="The updated work order could not be loaded.")
    return _work_order_result(db, work_order)


@router.post("/inspections", tags=["inspections"])
def submit_inspection(
    inspection: InspectionCreate,
    db: DbSession,
    actor: Annotated[DemoActor, Depends(require_roles("INSPECTOR", "OPERATIONS_ADMIN"))],
) -> dict[str, str | bool | datetime]:
    _, result = run_agent_graph(
        db,
        "inspection",
        actor,
        args={
            "work_order_id": inspection.work_order_id,
            "checklist_passed": inspection.checklist_passed,
            "evidence_notes": inspection.evidence_notes,
        },
    )
    record = db.scalars(
        select(Inspection)
        .where(Inspection.work_order_id == result["work_order_id"])
        .order_by(Inspection.inspected_at.desc())
    ).first()
    if record is None:
        raise HTTPException(status_code=500, detail="The inspection record could not be loaded.")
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
    _, result = run_agent_graph(db, "readiness", actor, args={"case_id": case_id})
    case = get_case_or_404(db, result["case_id"] or case_id)
    bed = db.scalar(select(Bed).where(Bed.bed_code == case.bed_code))
    if bed is None:
        raise HTTPException(status_code=409, detail="The case bed is no longer available.")
    return ApprovalResult(
        case_id=case.id,
        current_state=case.current_state,
        readiness_status=bed.readiness_status,
        verified=bed.readiness_status == "READY",
        verification_message="The bed system confirmed the ready status.",
    )


@router.post("/connectors/bed-management/simulate", tags=["connectors"])
def simulate_bed_connector(
    request: ConnectorSimulationRequest,
    _actor: Annotated[DemoActor, Depends(require_roles("OPERATIONS_ADMIN"))],
) -> dict[str, str]:
    if not get_settings().debug:
        raise HTTPException(status_code=404, detail="Development connector controls are disabled.")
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
def list_wards(
    db: DbSession,
    actor: CurrentActor,
    include_inactive: bool = False,
) -> list[dict]:
    if include_inactive and actor.role != "OPERATIONS_ADMIN":
        raise HTTPException(
            status_code=403, detail="Only Operations Admin can view inactive wards."
        )
    statement = select(Ward).order_by(Ward.code)
    if not include_inactive:
        statement = statement.where(Ward.active.is_(True))
    wards = db.scalars(statement).all()
    return [
        {
            "id": ward.id,
            "code": ward.code,
            "name": ward.name,
            "ward_type": ward.ward_type,
            "floor": ward.floor,
            "department": ward.department,
            "building": ward.building,
            "restrictions": ward.restrictions,
            "bed_code_prefix": ward.bed_code_prefix,
            "bed_number_width": ward.bed_number_width,
            "active": ward.active,
            "total_beds": db.scalar(
                select(func.count(Bed.id)).where(
                    Bed.ward_id == ward.id,
                    Bed.active.is_(True),
                )
            )
            or 0,
            "occupied_beds": db.scalar(
                select(func.count(Bed.id)).where(
                    Bed.ward_id == ward.id,
                    Bed.active.is_(True),
                    Bed.occupancy_state == "OCCUPIED",
                )
            )
            or 0,
            "vacant_beds": db.scalar(
                select(func.count(Bed.id)).where(
                    Bed.ward_id == ward.id,
                    Bed.active.is_(True),
                    Bed.occupancy_state == "VACANT",
                    Bed.restriction_status == "NONE",
                )
            )
            or 0,
            "unavailable_beds": db.scalar(
                select(func.count(Bed.id)).where(
                    Bed.ward_id == ward.id,
                    Bed.active.is_(True),
                    (Bed.restriction_status != "NONE") | (Bed.occupancy_state == "RESERVED"),
                )
            )
            or 0,
            "ready_beds": db.scalar(
                select(func.count(Bed.id)).where(
                    Bed.ward_id == ward.id,
                    Bed.active.is_(True),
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
    if bed is None or not bed.active:
        raise HTTPException(status_code=404, detail="Active bed was not found.")
    active_case = db.scalar(
        select(WorkflowCase).where(
            WorkflowCase.bed_code == bed.bed_code,
            WorkflowCase.current_state.not_in(("VERIFIED", "FAILED", "RESOLVED")),
        )
    )
    if active_case is not None:
        raise HTTPException(
            status_code=409,
            detail="Occupancy cannot be corrected while a bed-turnover case is active.",
        )
    if bed.restriction_status != "NONE":
        raise HTTPException(
            status_code=409,
            detail="A bed restriction must be cleared before vacancy is confirmed.",
        )
    if bed.occupancy_state != "OCCUPIED" or bed.vacancy_confirmed:
        raise HTTPException(
            status_code=409,
            detail="Only an occupied bed awaiting physical vacancy confirmation can be updated.",
        )
    previous_occupancy = bed.occupancy_state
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
            from_state=previous_occupancy,
            to_state="VACANT",
            policy_version=get_policy_version(),
            details={"bed_code": bed.bed_code, "confirmed": True},
        )
    )
    db.commit()
    db.refresh(bed)
    return _bed_result(db, bed)


@router.patch("/beds/{bed_id}/restriction", tags=["beds"])
def update_bed_restriction(
    bed_id: str,
    request: RestrictionUpdate,
    db: DbSession,
    actor: Annotated[
        DemoActor,
        Depends(require_roles("BED_COORDINATOR", "OPERATIONS_ADMIN")),
    ],
) -> BedResult:
    bed = db.get(Bed, bed_id)
    if bed is None or not bed.active:
        raise HTTPException(status_code=404, detail="Active bed was not found.")
    previous = bed.restriction_status
    bed.restriction_status = request.restriction_status
    bed.restriction_reason = (
        request.restriction_reason.strip()
        if request.restriction_status != "NONE" and request.restriction_reason
        else None
    )
    if request.restriction_status != "NONE":
        bed.readiness_status = "BLOCKED"
        bed.authoritative_readiness_status = "BLOCKED"
    elif bed.readiness_status == "BLOCKED":
        bed.readiness_status = "NOT_READY"
        bed.authoritative_readiness_status = "NOT_READY"
    db.add(
        AuditLog(
            case_id=None,
            correlation_id=str(uuid4()),
            actor=actor.actor,
            actor_role=actor.role,
            action="BED_RESTRICTION_UPDATED",
            from_state=previous,
            to_state=request.restriction_status,
            policy_version=get_policy_version(),
            details={
                "bed_code": bed.bed_code,
                "restriction_reason": bed.restriction_reason,
            },
        )
    )
    db.commit()
    db.refresh(bed)
    return _bed_result(db, bed)


@router.patch("/beds/{bed_id}/occupancy", tags=["beds"])
def update_bed_occupancy(
    bed_id: str,
    request: OccupancyUpdate,
    db: DbSession,
    actor: Annotated[
        DemoActor,
        Depends(require_roles("BED_COORDINATOR", "OPERATIONS_ADMIN")),
    ],
) -> BedResult:
    bed = db.get(Bed, bed_id)
    if bed is None or not bed.active:
        raise HTTPException(status_code=404, detail="Active bed was not found.")
    active_case = db.scalar(
        select(WorkflowCase).where(
            WorkflowCase.bed_code == bed.bed_code,
            WorkflowCase.current_state.not_in(("VERIFIED", "FAILED", "RESOLVED")),
        )
    )
    if active_case is not None:
        raise HTTPException(
            status_code=409,
            detail="Occupancy cannot be corrected while a bed-turnover case is active.",
        )
    if request.occupancy_state == "VACANT" and not request.vacancy_confirmed:
        raise HTTPException(
            status_code=409,
            detail="A vacant bed must be marked with confirmed physical vacancy.",
        )
    if request.occupancy_state != "VACANT" and request.vacancy_confirmed:
        raise HTTPException(
            status_code=409,
            detail="Vacancy confirmation can only be used for a vacant bed.",
        )
    previous = bed.occupancy_state
    bed.occupancy_state = request.occupancy_state
    bed.vacancy_confirmed = (
        request.vacancy_confirmed if request.occupancy_state == "VACANT" else False
    )
    bed.vacancy_confirmed_at = (
        datetime.now(UTC)
        if request.occupancy_state == "VACANT" and request.vacancy_confirmed
        else None
    )
    db.add(
        AuditLog(
            case_id=None,
            correlation_id=str(uuid4()),
            actor=actor.actor,
            actor_role=actor.role,
            action="BED_OCCUPANCY_UPDATED",
            from_state=previous,
            to_state=request.occupancy_state,
            policy_version=get_policy_version(),
            details={
                "bed_code": bed.bed_code,
                "vacancy_confirmed": bed.vacancy_confirmed,
            },
        )
    )
    db.commit()
    db.refresh(bed)
    return _bed_result(db, bed)


def _as_utc(value: datetime) -> datetime:
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


@router.get("/dashboard/summary", tags=["dashboard"])
def dashboard_summary(db: DbSession, _actor: CurrentActor) -> dict:
    beds = db.scalars(select(Bed).where(Bed.active.is_(True))).all()
    total = len(beds)
    occupied = sum(bed.occupancy_state == "OCCUPIED" for bed in beds)
    confirmed = sum(bed.vacancy_confirmed for bed in beds)
    pending = sum(bed.cleaning_status == "PENDING" for bed in beds)
    cleaning = sum(bed.cleaning_status == "IN_PROGRESS" for bed in beds)
    awaiting = sum(bed.inspection_status == "PENDING" for bed in beds)
    ready = sum(bed.readiness_status == "READY" for bed in beds)
    active_wards = db.scalar(select(func.count(Ward.id)).where(Ward.active.is_(True))) or 0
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
    turnover_minutes = []
    for bed in beds:
        if (
            bed.readiness_status == "READY"
            and bed.vacancy_confirmed_at is not None
            and bed.last_verified_at is not None
        ):
            elapsed = (
                _as_utc(bed.last_verified_at) - _as_utc(bed.vacancy_confirmed_at)
            ).total_seconds() / 60
            if elapsed >= 0:
                turnover_minutes.append(elapsed)
    all_work_orders = db.scalars(select(WorkOrder)).all()
    case_created_by_id = {
        row.id: row.created_at
        for row in db.execute(select(WorkflowCase.id, WorkflowCase.created_at)).all()
    }
    work_order_latencies = []
    for wo in all_work_orders:
        case_created_at = case_created_by_id.get(wo.case_id)
        if case_created_at is not None and wo.created_at is not None:
            latency = (_as_utc(wo.created_at) - _as_utc(case_created_at)).total_seconds() / 60
            if latency >= 0:
                work_order_latencies.append(latency)
    median_work_order_latency = (
        round(median(work_order_latencies), 1) if work_order_latencies else None
    )
    consistent_beds = sum(
        bed.readiness_status == bed.authoritative_readiness_status for bed in beds
    )
    bed_state_consistency = round(consistent_beds / total * 100, 1) if total > 0 else None
    completed_with_sla = [
        item
        for item in all_work_orders
        if item.status == "COMPLETED"
        and item.completed_at is not None
        and item.sla_due_at is not None
    ]
    sla_compliance = (
        round(
            sum(
                _as_utc(item.completed_at) <= _as_utc(item.sla_due_at)
                for item in completed_with_sla
            )
            / len(completed_with_sla)
            * 100,
            1,
        )
        if completed_with_sla
        else None
    )
    median_turnover = round(median(turnover_minutes), 1) if turnover_minutes else None
    ward_code_by_bed = {bed.bed_code: bed.ward_code for bed in beds}
    recent = [
        {
            "case_id": case.id,
            "case_number": case.case_number,
            "bed_code": case.bed_code,
            "ward_code": ward_code_by_bed.get(case.bed_code)
            or db.scalar(select(Bed.ward_code).where(Bed.bed_code == case.bed_code))
            or "",
            "current_state": case.current_state,
            "current_agent": (
                "Safety & Verification"
                if case.current_state in ("AWAITING_APPROVAL", "EXECUTING")
                else "Housekeeping Coordination"
                if case.current_state in ("VALIDATED", "PLANNED")
                else "Bed & Resource"
            ),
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
        "policy_version": get_policy_version(),
        "kpis": {
            "total_beds": total,
            "active_wards": active_wards,
            "occupied_beds": occupied,
            "confirmed_vacant_beds": confirmed,
            "cleaning_pending": pending,
            "cleaning_in_progress": cleaning,
            "awaiting_inspection": awaiting,
            "verified_ready_beds": ready,
            "open_exceptions": exceptions,
            "median_vacancy_to_ready_minutes": median_turnover,
            "median_work_order_latency_minutes": median_work_order_latency,
            "housekeeping_sla_compliance_pct": sla_compliance,
            "bed_state_consistency_pct": bed_state_consistency,
        },
        "pipeline_stages": [
            {"stage": "Occupied", "count": occupied},
            {"stage": "Cleaning Pending", "count": pending},
            {"stage": "In Progress", "count": cleaning},
            {"stage": "Awaiting Inspection", "count": awaiting},
            {"stage": "Verified Ready", "count": ready},
            {"stage": "Escalated / Blocked", "count": exceptions},
        ],
        "turnover_trends": (
            [
                {
                    "window": "Since demo reset",
                    "median_minutes": median_turnover,
                    "sla_compliance_pct": sla_compliance,
                    "verified_turnovers": len(turnover_minutes),
                }
            ]
            if turnover_minutes and sla_compliance is not None
            else []
        ),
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
    resolution: ExceptionResolution,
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
    case.current_state = "RESOLVED"
    db.add(
        AuditLog(
            case_id=case.id,
            correlation_id=case.correlation_id,
            actor=actor.actor,
            actor_role=actor.role,
            action="EXCEPTION_RESOLVED",
            from_state=previous,
            to_state=case.current_state,
            policy_version=get_policy_version(),
            details={
                "manual_reconciliation": "human_reviewed",
                "resolution_notes": resolution.resolution_notes.strip(),
            },
        )
    )
    db.commit()
    db.refresh(case)
    return {
        "id": case.id,
        "case_number": case.case_number,
        "current_state": case.current_state,
        "exception_reason": case.exception_reason,
        "resolution_notes": resolution.resolution_notes.strip(),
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
            policy_version=get_policy_version(),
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
    if not get_settings().debug:
        raise HTTPException(status_code=404, detail="Development data reset is disabled.")
    reset_demo_data(db)
    set_fault_mode("healthy")
    db.add(
        AuditLog(
            case_id=None,
            correlation_id=str(uuid4()),
            actor=actor.actor,
            actor_role=actor.role,
            action="DEMO_DATA_RESET",
            from_state=None,
            to_state=None,
            policy_version=get_policy_version(),
            details={"beds": 16, "wards": 4},
        )
    )
    db.commit()
    return {"reset": True, "beds": 16, "wards": 4}


@router.get("/agents", tags=["agents"])
def list_agents(db: DbSession, _actor: CurrentActor) -> list[dict]:
    executions = db.scalars(
        select(AgentExecution).order_by(AgentExecution.started_at.desc()).limit(100)
    ).all()
    nodes = (
        ("intake_validation", "Event Intake"),
        ("bed_resource", "Bed & Resource Check"),
        ("housekeeping", "Housekeeping Coordination"),
        ("safety_verification", "Safety & Readiness Verification"),
    )
    results = []
    for node, display_name in nodes:
        related = [
            execution
            for execution in executions
            if node in execution.completed_nodes or execution.current_node == node
        ]
        latest = related[0] if related else None
        status_value = (
            "PROCESSING"
            if latest and latest.status == "RUNNING" and latest.current_node == node
            else "FAILED"
            if latest and latest.status == "FAILED" and latest.current_node == node
            else "ESCALATED"
            if latest and latest.status == "ESCALATED"
            else "WAITING_APPROVAL"
            if latest and latest.status == "WAITING_APPROVAL" and node == "safety_verification"
            else "WAITING_HOUSEKEEPING"
            if latest and latest.status == "WAITING_HOUSEKEEPING" and node == "housekeeping"
            else "COMPLETED"
            if latest
            else "IDLE"
        )
        results.append(
            {
                "name": node.upper(),
                "display_name": display_name,
                "status": status_value,
                "cases_processed": sum(node in execution.completed_nodes for execution in related),
                "cases_escalated": sum(
                    execution.status in ("FAILED", "ESCALATED", "WAITING_HOUSEKEEPING")
                    for execution in related
                ),
                "last_active_at": latest.updated_at if latest else None,
            }
        )
    return results


@router.get("/agents/activity", tags=["agents"])
def agent_activity(db: DbSession, _actor: CurrentActor) -> list[dict]:
    executions = db.scalars(
        select(AgentExecution).order_by(AgentExecution.started_at.desc()).limit(50)
    ).all()
    activity = []
    for execution in executions:
        for index, decision in reversed(list(enumerate(execution.decisions))):
            node = decision.get("node", "agent")
            activity.append(
                {
                    "id": f"{execution.id}:{node}:{index}",
                    "agent_name": node.upper(),
                    "action": decision.get("decision", "Node completed."),
                    "status": "FAILED"
                    if execution.status == "FAILED" and execution.current_node == node
                    else "WAITING_APPROVAL"
                    if execution.status == "WAITING_APPROVAL"
                    else "COMPLETED",
                    "case_number": db.scalar(
                        select(WorkflowCase.case_number).where(WorkflowCase.id == execution.case_id)
                    )
                    if execution.case_id
                    else None,
                    "case_id": execution.case_id,
                    "error_message": execution.error_message
                    if execution.status == "FAILED" and execution.current_node == node
                    else None,
                    "timestamp": decision.get("timestamp", execution.started_at.isoformat()),
                }
            )
            if len(activity) == 50:
                return activity
    return activity


@router.get(
    "/agents/executions",
    response_model=list[AgentExecutionResult],
    tags=["agents"],
)
def agent_executions(
    db: DbSession,
    _actor: CurrentActor,
    limit: int = Query(default=50, ge=1, le=100),
) -> list[AgentExecution]:
    return db.scalars(
        select(AgentExecution).order_by(AgentExecution.started_at.desc()).limit(limit)
    ).all()
