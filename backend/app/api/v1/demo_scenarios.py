"""Repeatable, database-backed synthetic operational scenarios."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.api.v1 import workflow as operations
from app.api.v1.health import get_health
from app.api.v1.workflow import VacancyConfirmationRequest
from app.connectors import mock_bed_management
from app.connectors.mock_bed_management import ConnectorUnavailable
from app.core.auth import DemoActor, DemoRole, get_demo_actor, require_roles
from app.core.config import get_settings
from app.db.base import get_db
from app.db.models import (
    AgentExecution,
    Alert,
    AuditLog,
    Bed,
    DemoScenarioExecution,
    Inspection,
    Ward,
    WorkflowCase,
    WorkOrder,
)
from app.schemas.workflow import (
    InspectionCreate,
    RestrictionUpdate,
    WorkOrderAssignmentCreate,
    WorkOrderCreate,
    WorkOrderStatusUpdate,
)
from app.services.alerts import acknowledge_alert, resolve_alert
from app.services.workflow import get_policy_version

router = APIRouter(tags=["demo scenarios"])
DbSession = Annotated[Session, Depends(get_db)]
CurrentActor = Annotated[DemoActor, Depends(get_demo_actor)]
ALL_ROLES: list[DemoRole] = [
    "OPERATIONS_ADMIN",
    "BED_COORDINATOR",
    "HOUSEKEEPING_SUPERVISOR",
    "INSPECTOR",
    "AUDITOR",
]
ADMIN: list[DemoRole] = ["OPERATIONS_ADMIN"]
BED_COORDINATORS: list[DemoRole] = ["BED_COORDINATOR", "OPERATIONS_ADMIN"]
HOUSEKEEPING: list[DemoRole] = ["HOUSEKEEPING_SUPERVISOR", "OPERATIONS_ADMIN"]
INSPECTORS: list[DemoRole] = ["INSPECTOR", "OPERATIONS_ADMIN"]

SCENARIOS: tuple[dict, ...] = (
    {
        "key": "login.authorized",
        "module": "Login and Role Management",
        "title": "Authorized role access",
        "kind": "success",
        "roles": ALL_ROLES,
        "starting_conditions": "Use any valid CareFlow demo role.",
        "expected_result": (
            "The selected role is authenticated and remains subject to its own permissions."
        ),
    },
    {
        "key": "login.denied",
        "module": "Login and Role Management",
        "title": "Read-only role blocked from admin action",
        "kind": "exception",
        "roles": ["AUDITOR"],
        "starting_conditions": "Sign in as Auditor.",
        "expected_result": (
            "The admin-only permission check returns HTTP 403 and records the denied attempt."
        ),
    },
    {
        "key": "beds.vacancy.success",
        "module": "Bed Management",
        "title": "Confirm physical vacancy",
        "kind": "success",
        "roles": BED_COORDINATORS,
        "starting_conditions": "BED-MED-201 is occupied and has no active turnover case.",
        "expected_result": "The Bed Coordinator confirms vacancy and the action is audited.",
    },
    {
        "key": "beds.vacancy.unauthorized",
        "module": "Bed Management",
        "title": "Block unauthorized vacancy confirmation",
        "kind": "exception",
        "roles": ["HOUSEKEEPING_SUPERVISOR", "INSPECTOR", "AUDITOR"],
        "starting_conditions": "Sign in as Housekeeping Supervisor, Inspector, or Auditor.",
        "expected_result": (
            "The vacancy action is rejected with HTTP 403 and bed data remains unchanged."
        ),
    },
    {
        "key": "wards.general",
        "module": "Ward Management",
        "title": "General ward classification",
        "kind": "success",
        "roles": ALL_ROLES,
        "starting_conditions": "The synthetic MED-4A ward and its bed relationships are seeded.",
        "expected_result": "General ward classification is separate from bed workflow status.",
    },
    {
        "key": "wards.special.restriction",
        "module": "Ward Management",
        "title": "Special ward restriction blocks cleaning",
        "kind": "exception",
        "roles": HOUSEKEEPING,
        "starting_conditions": "BED-5D-502 has a synthetic isolation restriction.",
        "expected_result": "Work-order creation is rejected with HTTP 409; no work order is added.",
    },
    {
        "key": "housekeeping.complete",
        "module": "Housekeeping",
        "title": "Assign and complete cleaning",
        "kind": "success",
        "roles": HOUSEKEEPING,
        "starting_conditions": "WO-DEMO-001 is pending and unassigned.",
        "expected_result": (
            "Assignment, cleaning start, and completion persist through "
            "LangGraph-backed operations."
        ),
    },
    {
        "key": "housekeeping.out-of-order",
        "module": "Housekeeping",
        "title": "Block out-of-order cleaning completion",
        "kind": "exception",
        "roles": HOUSEKEEPING,
        "starting_conditions": "WO-DEMO-001 is pending and has not started.",
        "expected_result": "Completion is rejected with HTTP 409 and the work order stays pending.",
    },
    {
        "key": "inspection.pass",
        "module": "Inspection",
        "title": "Record a passing inspection",
        "kind": "success",
        "roles": INSPECTORS,
        "starting_conditions": "WO-DEMO-003 is clean and awaiting inspection.",
        "expected_result": (
            "Inspection evidence and its approval requirement are persisted; "
            "inspection alone does not set READY."
        ),
    },
    {
        "key": "inspection.rework",
        "module": "Inspection",
        "title": "Fail, re-clean, and reinspect",
        "kind": "exception",
        "roles": ADMIN,
        "starting_conditions": (
            "BED-ICU-301 is occupied and available for a synthetic end-to-end turnover."
        ),
        "expected_result": (
            "A failed inspection requires corrective cleaning, a passing "
            "reinspection, and final verification."
        ),
    },
    {
        "key": "readiness.ready",
        "module": "Readiness Verification",
        "title": "Verify a bed as ready",
        "kind": "success",
        "roles": ADMIN,
        "starting_conditions": "BED-SEMI-211 is occupied and available for the synthetic workflow.",
        "expected_result": (
            "READY is written only after vacancy, cleaning, passing inspection, "
            "and authoritative verification."
        ),
    },
    {
        "key": "readiness.blocked",
        "module": "Readiness Verification",
        "title": "Block readiness without inspection",
        "kind": "exception",
        "roles": ADMIN,
        "starting_conditions": "BED-MED-201 is occupied and available for the synthetic workflow.",
        "expected_result": (
            "Readiness approval is rejected before inspection and the bed remains not ready."
        ),
    },
    {
        "key": "agents.four-node",
        "module": "AI Agent Control Center",
        "title": "Run the four-node workflow",
        "kind": "success",
        "roles": ADMIN,
        "starting_conditions": "BED-SEMI-211 is occupied and the demo connector is healthy.",
        "expected_result": (
            "Persisted execution history includes intake, bed/resource, "
            "housekeeping, and safety nodes."
        ),
    },
    {
        "key": "agents.exception-recovery",
        "module": "AI Agent Control Center",
        "title": "Handle a restriction and recover",
        "kind": "exception",
        "roles": ADMIN,
        "starting_conditions": "BED-5D-502 has a synthetic isolation restriction.",
        "expected_result": (
            "The graph escalates the restriction; after authorized clearance, "
            "a new event is accepted."
        ),
    },
    {
        "key": "events.accept-duplicate",
        "module": "Event Management",
        "title": "Accept an event and reject its duplicate",
        "kind": "success",
        "roles": BED_COORDINATORS,
        "starting_conditions": "BED-MED-201 is occupied and has no active workflow.",
        "expected_result": (
            "The first event is processed and replaying its event ID creates no "
            "duplicate case or work order."
        ),
    },
    {
        "key": "events.stale",
        "module": "Event Management",
        "title": "Reject a stale event",
        "kind": "exception",
        "roles": BED_COORDINATORS,
        "starting_conditions": "Use a fresh demo reset so the target bed state is unchanged.",
        "expected_result": (
            "A stale event is rejected, recorded in alerts and audit history, "
            "and does not change the bed."
        ),
    },
    {
        "key": "alerts.resolve",
        "module": "Alerts and Exceptions",
        "title": "Acknowledge and resolve an alert",
        "kind": "success",
        "roles": INSPECTORS,
        "starting_conditions": "The synthetic vacancy alert is new.",
        "expected_result": "The alert is acknowledged and resolved with explanatory notes.",
    },
    {
        "key": "alerts.critical",
        "module": "Alerts and Exceptions",
        "title": "Keep a critical alert unresolved",
        "kind": "exception",
        "roles": INSPECTORS,
        "starting_conditions": "The scenario creates a synthetic critical alert.",
        "expected_result": (
            "Acknowledgement changes the alert to ACKNOWLEDGED but does not resolve it."
        ),
    },
    {
        "key": "audit.authorized",
        "module": "Audit Logs",
        "title": "Record an authorized admin action",
        "kind": "success",
        "roles": ADMIN,
        "starting_conditions": "The demo system controls record is available.",
        "expected_result": (
            "An authorized settings action creates an audit record with actor, role, and timestamp."
        ),
    },
    {
        "key": "audit.denied",
        "module": "Audit Logs",
        "title": "Record an unauthorized attempt",
        "kind": "exception",
        "roles": ["AUDITOR"],
        "starting_conditions": "Sign in as Auditor.",
        "expected_result": (
            "The admin-only check returns HTTP 403 and the denied attempt is "
            "written to audit history."
        ),
    },
    {
        "key": "connectors.healthy",
        "module": "Connector Health",
        "title": "Verify simulated connector recovery",
        "kind": "success",
        "roles": ADMIN,
        "starting_conditions": "The local simulated bed connector can be set to healthy.",
        "expected_result": (
            "Health reports real API/database status separately from the healthy "
            "simulated connector."
        ),
    },
    {
        "key": "connectors.failure-recovery",
        "module": "Connector Health",
        "title": "Detect simulated connector failure and recovery",
        "kind": "exception",
        "roles": ADMIN,
        "starting_conditions": "The local simulated bed connector is available.",
        "expected_result": (
            "A simulated connector error is detected and the connector is returned to healthy mode."
        ),
    },
    {
        "key": "postgres.fresh-session",
        "module": "PostgreSQL Persistence",
        "title": "Read a committed change from a fresh session",
        "kind": "success",
        "roles": ADMIN,
        "starting_conditions": "The configured database is reachable.",
        "expected_result": "A committed admin setting is visible from a separate database session.",
    },
    {
        "key": "postgres.failed-write",
        "module": "PostgreSQL Persistence",
        "title": "Keep persisted data unchanged after a blocked action",
        "kind": "exception",
        "roles": HOUSEKEEPING,
        "starting_conditions": "WO-DEMO-001 is pending and cleaning has not started.",
        "expected_result": (
            "An out-of-order completion is blocked and a fresh session still reads PENDING."
        ),
    },
)

SCENARIO_BY_KEY = {scenario["key"]: scenario for scenario in SCENARIOS}


def _call_as[ResultT](
    actor: DemoActor,
    roles: list[DemoRole],
    operation: Callable[..., ResultT],
    *args: object,
) -> ResultT:
    require_roles(*roles)(actor)
    return operation(*args, actor)


def _record_denied_attempt(db: Session, actor: DemoActor, scenario_key: str) -> None:
    db.add(
        AuditLog(
            case_id=None,
            correlation_id=str(uuid4()),
            actor=actor.actor,
            actor_role=actor.role,
            action="UNAUTHORIZED_ACTION_REJECTED",
            from_state=None,
            to_state=None,
            policy_version=get_policy_version(),
            details={"scenario_key": scenario_key},
        )
    )
    db.flush()


def _expect_http_error(operation: Callable[[], object], expected_status: int) -> dict[str, object]:
    try:
        operation()
    except HTTPException as exc:
        if exc.status_code == expected_status:
            return {
                "blocked": True,
                "status_code": exc.status_code,
                "detail": str(exc.detail),
            }
        return {
            "blocked": False,
            "status_code": exc.status_code,
            "detail": str(exc.detail),
        }
    return {"blocked": False, "status_code": 200, "detail": "Action was not blocked."}


def _event_payload(bed_code: str, event_id: str, occurred_at: datetime | None = None) -> dict:
    return {
        "event_id": event_id,
        "source": "mock_bed_mgmt",
        "event_type": "PATIENT_DISCHARGE_CONFIRMED",
        "entity_id": bed_code,
        "occurred_at": (occurred_at or datetime.now(UTC)).isoformat(),
        "schema_version": "1.0",
        "correlation_id": str(uuid4()),
        "payload": {
            "discharge_confirmed": True,
            "physical_vacancy_confirmed": True,
            "cleaning_category": "STANDARD_TERMINAL",
        },
    }


def _run_turnover(
    db: Session,
    actor: DemoActor,
    scenario_key: str,
    bed_id: str,
    fail_then_rework: bool = False,
    stop_before_inspection: bool = False,
) -> dict[str, object]:
    bed = db.get(Bed, bed_id)
    if bed is None:
        raise HTTPException(status_code=404, detail="Scenario bed was not found.")
    _call_as(
        actor,
        ["BED_COORDINATOR", "OPERATIONS_ADMIN"],
        operations.confirm_vacancy,
        bed_id,
        VacancyConfirmationRequest(confirmed=True),
        db,
    )
    event = _event_payload(bed.bed_code, f"scenario-{scenario_key}-{uuid4()}")
    event_result = _call_as(
        actor,
        ["BED_COORDINATOR", "OPERATIONS_ADMIN"],
        operations.ingest_event,
        event,
        db,
    )
    case_id = event_result.case_id
    if case_id is None:
        raise HTTPException(status_code=409, detail="The scenario event did not create a case.")
    work_order = _call_as(
        actor,
        ["HOUSEKEEPING_SUPERVISOR", "OPERATIONS_ADMIN"],
        operations.create_work_order,
        WorkOrderCreate(
            bed_id=bed_id,
            cleaning_category="STANDARD_TERMINAL",
            idempotency_key=f"scenario-{uuid4()}",
        ),
        db,
    )
    work_order_id = work_order.id
    assignment = WorkOrderAssignmentCreate(staff_id="hk-demo-001", staff_name="Aisha Khan")
    _call_as(
        actor,
        ["HOUSEKEEPING_SUPERVISOR", "OPERATIONS_ADMIN"],
        operations.assign_work_order,
        work_order_id,
        assignment,
        db,
    )
    _call_as(
        actor,
        ["HOUSEKEEPING_SUPERVISOR", "OPERATIONS_ADMIN"],
        operations.change_work_order_status,
        work_order_id,
        WorkOrderStatusUpdate(status="IN_PROGRESS"),
        db,
    )
    _call_as(
        actor,
        ["HOUSEKEEPING_SUPERVISOR", "OPERATIONS_ADMIN"],
        operations.change_work_order_status,
        work_order_id,
        WorkOrderStatusUpdate(status="COMPLETED"),
        db,
    )
    if stop_before_inspection:
        blocked = _expect_http_error(
            lambda: _call_as(
                actor,
                ["INSPECTOR", "OPERATIONS_ADMIN"],
                operations.approve_case_readiness,
                case_id,
                db,
            ),
            status.HTTP_409_CONFLICT,
        )
        current_bed = db.get(Bed, bed_id)
        return {
            "passed": blocked["blocked"]
            and current_bed is not None
            and current_bed.readiness_status != "READY",
            "bed_code": bed.bed_code,
            "case_id": case_id,
            "work_order_id": work_order_id,
            "readiness_block": blocked,
            "readiness_status": current_bed.readiness_status if current_bed else None,
        }

    if fail_then_rework:
        _call_as(
            actor,
            ["INSPECTOR", "OPERATIONS_ADMIN"],
            operations.submit_inspection,
            InspectionCreate(
                work_order_id=work_order_id,
                checklist_passed=False,
                evidence_notes="Synthetic failed inspection; corrective cleaning required.",
            ),
            db,
        )
        _call_as(
            actor,
            ["HOUSEKEEPING_SUPERVISOR", "OPERATIONS_ADMIN"],
            operations.change_work_order_status,
            work_order_id,
            WorkOrderStatusUpdate(status="IN_PROGRESS"),
            db,
        )
        _call_as(
            actor,
            ["HOUSEKEEPING_SUPERVISOR", "OPERATIONS_ADMIN"],
            operations.change_work_order_status,
            work_order_id,
            WorkOrderStatusUpdate(status="COMPLETED"),
            db,
        )

    _call_as(
        actor,
        ["INSPECTOR", "OPERATIONS_ADMIN"],
        operations.submit_inspection,
        InspectionCreate(
            work_order_id=work_order_id,
            checklist_passed=True,
            evidence_notes="Synthetic checklist passed after room and bed checks.",
        ),
        db,
    )
    approval = _call_as(
        actor,
        ["INSPECTOR", "OPERATIONS_ADMIN"],
        operations.approve_case_readiness,
        case_id,
        db,
    )
    return {
        "passed": approval.verified,
        "bed_code": bed.bed_code,
        "case_id": case_id,
        "work_order_id": work_order_id,
        "current_state": approval.current_state,
        "readiness_status": approval.readiness_status,
        "failed_inspection_reworked": fail_then_rework,
    }


def _run_scenario(db: Session, actor: DemoActor, key: str) -> dict[str, object]:
    if key == "login.authorized":
        return {"passed": True, "actor": actor.actor, "role": actor.role}

    if key in {"login.denied", "audit.denied"}:
        denied = _expect_http_error(
            lambda: require_roles("OPERATIONS_ADMIN")(actor),
            status.HTTP_403_FORBIDDEN,
        )
        _record_denied_attempt(db, actor, key)
        return {"passed": denied["blocked"], "authorization": denied}

    if key == "beds.vacancy.success":
        bed = _call_as(
            actor,
            ["BED_COORDINATOR", "OPERATIONS_ADMIN"],
            operations.confirm_vacancy,
            "bed-demo-4",
            VacancyConfirmationRequest(confirmed=True),
            db,
        )
        return {"passed": bed.vacancy_confirmed, "bed_code": bed.bed_code, "bed_id": bed.id}

    if key == "beds.vacancy.unauthorized":
        bed = db.get(Bed, "bed-demo-4")
        if bed is None:
            raise HTTPException(status_code=404, detail="Scenario bed was not found.")
        before = (bed.occupancy_state, bed.vacancy_confirmed)
        denied = _expect_http_error(
            lambda: require_roles("BED_COORDINATOR", "OPERATIONS_ADMIN")(actor),
            status.HTTP_403_FORBIDDEN,
        )
        _record_denied_attempt(db, actor, key)
        refreshed = db.get(Bed, "bed-demo-4")
        if refreshed is None:
            raise HTTPException(status_code=404, detail="Scenario bed was not found.")
        unchanged = before == (refreshed.occupancy_state, refreshed.vacancy_confirmed)
        return {
            "passed": denied["blocked"] and unchanged,
            "authorization": denied,
            "bed_code": refreshed.bed_code,
            "state_unchanged": unchanged,
        }

    if key == "wards.general":
        ward = db.get(Ward, "ward-demo-1")
        beds = list(db.scalars(select(Bed).where(Bed.ward_id == "ward-demo-1")).all())
        passed = ward is not None and ward.ward_type == "GENERAL" and len(beds) > 0
        return {
            "passed": passed,
            "ward_code": ward.code if ward else None,
            "ward_type": ward.ward_type if ward else None,
            "bed_count": len(beds),
        }

    if key == "wards.special.restriction":
        prior_orders = len(
            db.scalars(select(WorkOrder).where(WorkOrder.bed_code == "BED-5D-502")).all()
        )
        attempt = _expect_http_error(
            lambda: _call_as(
                actor,
                ["HOUSEKEEPING_SUPERVISOR", "OPERATIONS_ADMIN"],
                operations.create_work_order,
                WorkOrderCreate(
                    bed_id="bed-demo-2",
                    cleaning_category="ISOLATION_DEEP_CLEAN",
                    idempotency_key=f"scenario-ward-{uuid4()}",
                ),
                db,
            ),
            status.HTTP_409_CONFLICT,
        )
        current_orders = len(
            db.scalars(select(WorkOrder).where(WorkOrder.bed_code == "BED-5D-502")).all()
        )
        return {
            "passed": attempt["blocked"] and prior_orders == current_orders,
            "restriction_result": attempt,
            "work_orders_unchanged": prior_orders == current_orders,
        }

    if key == "housekeeping.complete":
        work_order_id = "work-order-demo-pending"
        _call_as(
            actor,
            ["HOUSEKEEPING_SUPERVISOR", "OPERATIONS_ADMIN"],
            operations.assign_work_order,
            work_order_id,
            WorkOrderAssignmentCreate(staff_id="hk-demo-001", staff_name="Aisha Khan"),
            db,
        )
        _call_as(
            actor,
            ["HOUSEKEEPING_SUPERVISOR", "OPERATIONS_ADMIN"],
            operations.change_work_order_status,
            work_order_id,
            WorkOrderStatusUpdate(status="IN_PROGRESS"),
            db,
        )
        work_order = _call_as(
            actor,
            ["HOUSEKEEPING_SUPERVISOR", "OPERATIONS_ADMIN"],
            operations.change_work_order_status,
            work_order_id,
            WorkOrderStatusUpdate(status="COMPLETED"),
            db,
        )
        return {
            "passed": work_order.status == "COMPLETED",
            "work_order_id": work_order_id,
            "status": work_order.status,
        }

    if key in {"housekeeping.out-of-order", "postgres.failed-write"}:
        work_order_id = "work-order-demo-pending"
        attempt = _expect_http_error(
            lambda: _call_as(
                actor,
                ["HOUSEKEEPING_SUPERVISOR", "OPERATIONS_ADMIN"],
                operations.change_work_order_status,
                work_order_id,
                WorkOrderStatusUpdate(status="COMPLETED"),
                db,
            ),
            status.HTTP_409_CONFLICT,
        )
        db.rollback()
        with sessionmaker(bind=db.get_bind())() as verification_db:
            persisted_work_order = verification_db.get(WorkOrder, work_order_id)
        if persisted_work_order is None:
            raise HTTPException(status_code=404, detail="Scenario work order was not found.")
        persisted_status = persisted_work_order.status
        return {
            "passed": attempt["blocked"] and persisted_status == "PENDING",
            "work_order_id": work_order_id,
            "blocked": attempt,
            "persisted_status": persisted_status,
        }

    if key == "inspection.pass":
        inspection = _call_as(
            actor,
            ["INSPECTOR", "OPERATIONS_ADMIN"],
            operations.submit_inspection,
            InspectionCreate(
                work_order_id="work-order-demo-inspection",
                checklist_passed=True,
                evidence_notes="Synthetic passing inspection for scenario verification.",
            ),
            db,
        )
        bed = db.get(Bed, "bed-demo-11")
        if bed is None:
            raise HTTPException(status_code=404, detail="Scenario bed was not found.")
        return {
            "passed": inspection["checklist_passed"] and bed.readiness_status != "READY",
            "inspection_id": inspection["id"],
            "work_order_id": inspection["work_order_id"],
            "readiness_status": bed.readiness_status,
        }

    if key == "inspection.rework":
        result = _run_turnover(db, actor, key, "bed-demo-10", fail_then_rework=True)
        work_order_id = result.get("work_order_id")
        inspections = (
            db.scalars(select(Inspection).where(Inspection.work_order_id == work_order_id)).all()
            if isinstance(work_order_id, str)
            else []
        )
        rework_proved = len(inspections) == 2 and {
            inspection.checklist_passed for inspection in inspections
        } == {False, True}
        result["passed"] = result["passed"] is True and rework_proved
        result["inspection_results"] = [inspection.checklist_passed for inspection in inspections]
        return result

    if key == "readiness.ready":
        return _run_turnover(db, actor, key, "bed-demo-13")

    if key == "agents.four-node":
        result = _run_turnover(db, actor, key, "bed-demo-13")
        executions = db.scalars(
            select(AgentExecution).where(AgentExecution.bed_code == "BED-SEMI-211")
        ).all()
        completed_nodes = {node for execution in executions for node in execution.completed_nodes}
        required_nodes = {
            "intake_validation",
            "bed_resource",
            "housekeeping",
            "safety_verification",
        }
        result["passed"] = result["passed"] is True and required_nodes <= completed_nodes
        result["completed_nodes"] = sorted(completed_nodes)
        return result

    if key == "readiness.blocked":
        return _run_turnover(db, actor, key, "bed-demo-4", stop_before_inspection=True)

    if key == "agents.exception-recovery":
        event = _event_payload("BED-5D-502", f"scenario-restricted-{uuid4()}")
        restricted = _call_as(
            actor,
            ["BED_COORDINATOR", "OPERATIONS_ADMIN"],
            operations.ingest_event,
            event,
            db,
        )
        if restricted.case_id is None:
            raise HTTPException(status_code=409, detail="Restricted event did not create a case.")
        if restricted.exception_type != "BED_RESTRICTION":
            return {"passed": False, "exception_type": restricted.exception_type}
        _call_as(
            actor,
            ["BED_COORDINATOR", "OPERATIONS_ADMIN"],
            operations.update_bed_restriction,
            "bed-demo-2",
            RestrictionUpdate(restriction_status="NONE"),
            db,
        )
        _call_as(
            actor,
            ["OPERATIONS_ADMIN", "INSPECTOR"],
            operations.resolve_exception,
            restricted.case_id,
            operations.ExceptionResolution(resolution_notes="Restriction reviewed and cleared."),
            db,
        )
        recovered = _call_as(
            actor,
            ["BED_COORDINATOR", "OPERATIONS_ADMIN"],
            operations.ingest_event,
            _event_payload("BED-5D-502", f"scenario-recovered-{uuid4()}"),
            db,
        )
        return {
            "passed": recovered.current_state == "VALIDATED",
            "blocked_case_id": restricted.case_id,
            "recovered_case_id": recovered.case_id,
            "recovered_state": recovered.current_state,
        }

    if key == "events.accept-duplicate":
        _call_as(
            actor,
            ["BED_COORDINATOR", "OPERATIONS_ADMIN"],
            operations.confirm_vacancy,
            "bed-demo-4",
            VacancyConfirmationRequest(confirmed=True),
            db,
        )
        event = _event_payload("BED-MED-201", f"scenario-duplicate-{uuid4()}")
        accepted = _call_as(
            actor,
            ["BED_COORDINATOR", "OPERATIONS_ADMIN"],
            operations.ingest_event,
            event,
            db,
        )
        case_count_before_replay = len(
            db.scalars(select(WorkflowCase).where(WorkflowCase.bed_code == "BED-MED-201")).all()
        )
        replay = _call_as(
            actor,
            ["BED_COORDINATOR", "OPERATIONS_ADMIN"],
            operations.ingest_event,
            event,
            db,
        )
        case_count_after_replay = len(
            db.scalars(select(WorkflowCase).where(WorkflowCase.bed_code == "BED-MED-201")).all()
        )
        work_order_count = len(
            db.scalars(select(WorkOrder).where(WorkOrder.bed_code == "BED-MED-201")).all()
        )
        return {
            "passed": not accepted.duplicate
            and replay.duplicate
            and accepted.case_id == replay.case_id
            and case_count_before_replay == case_count_after_replay == 1
            and work_order_count == 0,
            "case_id": accepted.case_id,
            "first_duplicate": accepted.duplicate,
            "replay_duplicate": replay.duplicate,
            "single_case": case_count_before_replay == case_count_after_replay == 1,
            "work_order_count": work_order_count,
        }

    if key == "events.stale":
        bed_before = db.get(Bed, "bed-demo-4")
        if bed_before is None:
            raise HTTPException(status_code=404, detail="Scenario bed was not found.")
        before = (bed_before.occupancy_state, bed_before.vacancy_confirmed)
        payload = _event_payload(
            bed_before.bed_code,
            f"scenario-stale-{uuid4()}",
            datetime.now(UTC) - timedelta(hours=1),
        )
        attempt = _expect_http_error(
            lambda: _call_as(
                actor,
                ["BED_COORDINATOR", "OPERATIONS_ADMIN"],
                operations.ingest_event,
                payload,
                db,
            ),
            422,
        )
        db.rollback()
        refreshed = db.get(Bed, "bed-demo-4")
        if refreshed is None:
            raise HTTPException(status_code=404, detail="Scenario bed was not found.")
        unchanged = before == (refreshed.occupancy_state, refreshed.vacancy_confirmed)
        alert = db.scalar(
            select(Alert).where(Alert.category == "STALE_EVENT").order_by(Alert.created_at.desc())
        )
        audit = db.scalar(
            select(AuditLog)
            .where(AuditLog.action == "EVENT_REJECTED_STALE_EVENT")
            .order_by(AuditLog.occurred_at.desc())
        )
        return {
            "passed": attempt["blocked"] and unchanged and alert is not None and audit is not None,
            "rejection": attempt,
            "state_unchanged": unchanged,
            "alert_recorded": alert is not None,
            "audit_recorded": audit is not None,
        }

    if key == "alerts.resolve":
        acknowledged = _call_as(
            actor,
            ["BED_COORDINATOR", "HOUSEKEEPING_SUPERVISOR", "INSPECTOR", "OPERATIONS_ADMIN"],
            acknowledge_alert,
            db,
            "alert-demo-vacancy",
        )
        resolved = _call_as(
            actor,
            ["INSPECTOR", "OPERATIONS_ADMIN"],
            resolve_alert,
            db,
            acknowledged.id,
            "Synthetic condition reviewed and safely resolved.",
        )
        return {
            "passed": resolved.status == "RESOLVED",
            "alert_id": resolved.id,
            "status": resolved.status,
        }

    if key == "alerts.critical":
        alert = Alert(
            id=str(uuid4()),
            severity="CRITICAL",
            status="NEW",
            title="Scenario critical alert",
            description="Synthetic critical alert for acknowledgement behavior.",
            category="SCENARIO_CRITICAL",
            related_bed_id="bed-demo-2",
            related_bed_code="BED-5D-502",
        )
        db.add(alert)
        db.commit()
        acknowledged = _call_as(
            actor,
            ["BED_COORDINATOR", "HOUSEKEEPING_SUPERVISOR", "INSPECTOR", "OPERATIONS_ADMIN"],
            acknowledge_alert,
            db,
            alert.id,
        )
        return {
            "passed": acknowledged.status == "ACKNOWLEDGED" and acknowledged.resolved_at is None,
            "alert_id": acknowledged.id,
            "status": acknowledged.status,
            "resolved_at": None,
        }

    if key in {"audit.authorized", "postgres.fresh-session"}:
        _call_as(
            actor,
            ["OPERATIONS_ADMIN"],
            operations.update_system_controls,
            operations.SystemControlUpdate(queue_paused=False),
            db,
        )
        with sessionmaker(bind=db.get_bind())() as verification_db:
            persisted_controls = operations.get_system_controls(verification_db, actor)
            audit = verification_db.scalar(
                select(AuditLog)
                .where(
                    AuditLog.actor == actor.actor,
                    AuditLog.action == "SYSTEM_CONTROLS_UPDATED",
                )
                .order_by(AuditLog.occurred_at.desc())
            )
        if key == "audit.authorized":
            return {"passed": audit is not None, "audit_action": audit.action if audit else None}
        return {
            "passed": persisted_controls["updated_by"] == actor.actor,
            "database_dialect": db.get_bind().dialect.name,
            "fresh_session_read_back": persisted_controls["updated_by"] == actor.actor,
        }

    if key == "connectors.healthy":
        mock_bed_management.set_fault_mode("healthy")
        health = get_health(get_settings(), db)
        connector = health.simulated_connectors["mock_bed_management"]
        return {
            "passed": connector["status"] == "healthy",
            "api_status": health.infrastructure["api"]["status"],
            "database_status": health.infrastructure["database"]["status"],
            "simulated_connector_status": connector["status"],
        }

    if key == "connectors.failure-recovery":
        mock_bed_management.set_fault_mode("connector_failure")
        try:
            health = get_health(get_settings(), db)
            bed = db.get(Bed, "bed-demo-1")
            if bed is None:
                raise HTTPException(status_code=404, detail="Scenario bed was not found.")
            failure_detected = (
                health.simulated_connectors["mock_bed_management"]["status"] == "degraded"
            )
            try:
                mock_bed_management.mark_bed_ready(db, bed, f"scenario-{uuid4()}")
            except ConnectorUnavailable:
                connector_error_detected = True
            else:
                connector_error_detected = False
        finally:
            mock_bed_management.set_fault_mode("healthy")
        recovered = get_health(get_settings(), db)
        recovered_status = recovered.simulated_connectors["mock_bed_management"]["status"]
        return {
            "passed": failure_detected
            and connector_error_detected
            and recovered_status == "healthy",
            "failure_detected": failure_detected,
            "connector_error_detected": connector_error_detected,
            "recovery_status": recovered_status,
        }

    raise HTTPException(status_code=404, detail="Scenario is not implemented.")


def _execution_result(execution: DemoScenarioExecution) -> dict:
    return {
        "id": execution.id,
        "scenario_key": execution.scenario_key,
        "module": execution.module,
        "title": execution.title,
        "outcome": execution.outcome,
        "actor": execution.actor,
        "actor_role": execution.actor_role,
        "expected_result": execution.expected_result,
        "actual_result": execution.actual_result,
        "bed_code": execution.bed_code,
        "case_id": execution.case_id,
        "work_order_id": execution.work_order_id,
        "created_at": execution.created_at,
    }


@router.get("/demo/scenarios")
def list_demo_scenarios(db: DbSession, _actor: CurrentActor) -> dict:
    if not get_settings().debug:
        raise HTTPException(status_code=404, detail="Development scenarios are disabled.")
    _ = _actor
    executions = db.scalars(
        select(DemoScenarioExecution).order_by(DemoScenarioExecution.created_at.desc()).limit(100)
    ).all()
    latest_by_key: dict[str, DemoScenarioExecution] = {}
    for execution in executions:
        latest_by_key.setdefault(execution.scenario_key, execution)
    return {
        "scenarios": [
            {
                **scenario,
                "last_execution": (
                    _execution_result(latest_by_key[scenario["key"]])
                    if scenario["key"] in latest_by_key
                    else None
                ),
            }
            for scenario in SCENARIOS
        ],
        "executions": [_execution_result(execution) for execution in executions],
    }


@router.post("/demo/scenarios/{scenario_key}/run")
def run_demo_scenario(
    scenario_key: str,
    db: DbSession,
    actor: CurrentActor,
) -> dict:
    if not get_settings().debug:
        raise HTTPException(status_code=404, detail="Development scenarios are disabled.")
    scenario = SCENARIO_BY_KEY.get(scenario_key)
    if scenario is None:
        raise HTTPException(status_code=404, detail="Scenario was not found.")
    if actor.role not in scenario["roles"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your current role cannot run this scenario. Sign in with an authorized role.",
        )
    previous = db.scalar(select(DemoScenarioExecution.id).limit(1))
    if previous:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Reset synthetic demo data before running another scenario.",
        )

    db.rollback()
    actual: dict[str, object]
    outcome = "FAILED"
    try:
        actual = _run_scenario(db, actor, scenario_key)
        outcome = "PASSED" if actual.get("passed") is True else "FAILED"
    except HTTPException as exc:
        db.rollback()
        actual = {
            "passed": False,
            "status_code": exc.status_code,
            "detail": str(exc.detail),
        }

    case_id = (
        actual.get("case_id") or actual.get("recovered_case_id") or actual.get("blocked_case_id")
    )
    work_order_id = actual.get("work_order_id")
    bed_code = actual.get("bed_code")
    if isinstance(case_id, str):
        case = db.get(WorkflowCase, case_id)
        if case is not None:
            bed_code = bed_code or case.bed_code
    if isinstance(work_order_id, str):
        work_order = db.get(WorkOrder, work_order_id)
        if work_order is not None:
            bed_code = bed_code or work_order.bed_code

    execution = DemoScenarioExecution(
        id=str(uuid4()),
        scenario_key=scenario_key,
        module=scenario["module"],
        title=scenario["title"],
        outcome=outcome,
        actor=actor.actor,
        actor_role=actor.role,
        expected_result=scenario["expected_result"],
        actual_result=actual,
        bed_code=bed_code if isinstance(bed_code, str) else None,
        case_id=case_id if isinstance(case_id, str) else None,
        work_order_id=work_order_id if isinstance(work_order_id, str) else None,
    )
    db.add(execution)
    db.add(
        AuditLog(
            case_id=case_id if isinstance(case_id, str) else None,
            correlation_id=str(uuid4()),
            actor=actor.actor,
            actor_role=actor.role,
            action="DEMO_SCENARIO_EXECUTED",
            from_state=None,
            to_state=outcome,
            policy_version=get_policy_version(),
            details={"scenario_key": scenario_key, "actual_result": actual},
        )
    )
    db.commit()
    db.refresh(execution)
    return _execution_result(execution)
