"""Insert a small synthetic bed set for local workflow demonstrations."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import SessionLocal
from app.db.models import (
    DEFAULT_HOSPITAL_ID,
    AgentExecution,
    Alert,
    Approval,
    AuditLog,
    Bed,
    DemoScenarioExecution,
    HousekeepingAssignment,
    Inspection,
    SystemControl,
    Ward,
    WardType,
    WorkflowCase,
    WorkflowEvent,
    WorkOrder,
)

DEMO_WARD_TYPES = (
    {"id": "ward-type-general", "code": "GENERAL", "name": "General"},
    {"id": "ward-type-special", "code": "SPECIAL", "name": "Special"},
    {"id": "ward-type-icu", "code": "ICU", "name": "ICU"},
    {"id": "ward-type-semi-private", "code": "SEMI_PRIVATE", "name": "Semi-Private"},
)

DEMO_BEDS = (
    {
        "id": "bed-demo-1",
        "bed_code": "BED-4A-102",
        "ward_id": "ward-demo-1",
        "ward_code": "MED-4A",
        "ward_name": "Medical Ward 4A",
        "ward_type": "GENERAL",
        "room_number": "102",
        "occupancy_state": "VACANT",
        "vacancy_confirmed": True,
        "restriction_status": "NONE",
    },
    {
        "id": "bed-demo-2",
        "bed_code": "BED-5D-502",
        "ward_id": "ward-demo-2",
        "ward_code": "ISO-5D",
        "ward_name": "Isolation Ward 5D",
        "ward_type": "SPECIAL",
        "room_number": "502",
        "occupancy_state": "VACANT",
        "vacancy_confirmed": True,
        "restriction_status": "ISOLATION",
        "restriction_reason": "Synthetic isolation restriction for safety demonstration.",
        "readiness_status": "BLOCKED",
        "authoritative_readiness_status": "BLOCKED",
    },
    {
        "id": "bed-demo-3",
        "bed_code": "BED-4A-107",
        "ward_id": "ward-demo-1",
        "ward_code": "MED-4A",
        "ward_name": "Medical Ward 4A",
        "ward_type": "GENERAL",
        "room_number": "107",
        "occupancy_state": "VACANT",
        "vacancy_confirmed": False,
        "restriction_status": "NONE",
    },
)

DEMO_BEDS = DEMO_BEDS + tuple(
    {
        "id": f"bed-demo-{index}",
        "bed_code": bed_code,
        "ward_id": ward_id,
        "ward_code": ward_code,
        "ward_name": ward_name,
        "ward_type": ward_type,
        "room_number": room_number,
        "occupancy_state": occupancy,
        "vacancy_confirmed": vacancy_confirmed,
        "vacancy_confirmed_at": None,
        "restriction_status": restriction,
        "restriction_reason": restriction_reason,
        "cleaning_status": cleaning,
        "inspection_status": inspection,
        "readiness_status": readiness,
        "authoritative_readiness_status": readiness,
    }
    for index, (
        bed_code,
        ward_id,
        ward_code,
        ward_name,
        ward_type,
        room_number,
        occupancy,
        vacancy_confirmed,
        restriction,
        restriction_reason,
        cleaning,
        inspection,
        readiness,
    ) in enumerate(
        (
            (
                "BED-MED-201",
                "ward-demo-1",
                "MED-4A",
                "Medical Ward 4A",
                "GENERAL",
                "201",
                "OCCUPIED",
                False,
                "NONE",
                None,
                "NOT_STARTED",
                "NOT_STARTED",
                "NOT_READY",
            ),
            (
                "BED-MED-202",
                "ward-demo-1",
                "MED-4A",
                "Medical Ward 4A",
                "GENERAL",
                "202",
                "VACANT",
                True,
                "NONE",
                None,
                "PENDING",
                "NOT_STARTED",
                "NOT_READY",
            ),
            (
                "BED-MED-203",
                "ward-demo-1",
                "MED-4A",
                "Medical Ward 4A",
                "GENERAL",
                "203",
                "VACANT",
                True,
                "NONE",
                None,
                "IN_PROGRESS",
                "NOT_STARTED",
                "NOT_READY",
            ),
            (
                "BED-MED-204",
                "ward-demo-1",
                "MED-4A",
                "Medical Ward 4A",
                "GENERAL",
                "204",
                "VACANT",
                True,
                "NONE",
                None,
                "COMPLETED",
                "APPROVED",
                "READY",
            ),
            (
                "BED-ISO-501",
                "ward-demo-2",
                "ISO-5D",
                "Isolation Ward 5D",
                "SPECIAL",
                "501",
                "OCCUPIED",
                False,
                "ISOLATION",
                "Synthetic isolation restriction.",
                "NOT_STARTED",
                "NOT_STARTED",
                "BLOCKED",
            ),
            (
                "BED-ISO-503",
                "ward-demo-2",
                "ISO-5D",
                "Isolation Ward 5D",
                "SPECIAL",
                "503",
                "VACANT",
                True,
                "MAINTENANCE",
                "Synthetic maintenance hold.",
                "NOT_STARTED",
                "NOT_STARTED",
                "BLOCKED",
            ),
            (
                "BED-ICU-301",
                "ward-demo-3",
                "ICU-3A",
                "Intensive Care Unit 3A",
                "ICU",
                "301",
                "OCCUPIED",
                False,
                "NONE",
                None,
                "NOT_STARTED",
                "NOT_STARTED",
                "NOT_READY",
            ),
            (
                "BED-ICU-302",
                "ward-demo-3",
                "ICU-3A",
                "Intensive Care Unit 3A",
                "ICU",
                "302",
                "VACANT",
                True,
                "NONE",
                None,
                "COMPLETED",
                "PENDING",
                "NOT_READY",
            ),
            (
                "BED-ICU-303",
                "ward-demo-3",
                "ICU-3A",
                "Intensive Care Unit 3A",
                "ICU",
                "303",
                "VACANT",
                True,
                "NONE",
                None,
                "COMPLETED",
                "APPROVED",
                "READY",
            ),
            (
                "BED-SEMI-211",
                "ward-demo-4",
                "SEMI-2B",
                "Semi-Private Ward 2B",
                "SEMI_PRIVATE",
                "211",
                "OCCUPIED",
                False,
                "NONE",
                None,
                "NOT_STARTED",
                "NOT_STARTED",
                "NOT_READY",
            ),
            (
                "BED-SEMI-212",
                "ward-demo-4",
                "SEMI-2B",
                "Semi-Private Ward 2B",
                "SEMI_PRIVATE",
                "212",
                "VACANT",
                True,
                "NONE",
                None,
                "PENDING",
                "REJECTED",
                "NOT_READY",
            ),
            (
                "BED-SEMI-213",
                "ward-demo-4",
                "SEMI-2B",
                "Semi-Private Ward 2B",
                "SEMI_PRIVATE",
                "213",
                "RESERVED",
                False,
                "CLINICAL_HOLD",
                "Synthetic clinical hold.",
                "NOT_STARTED",
                "NOT_STARTED",
                "BLOCKED",
            ),
            (
                "BED-SEMI-214",
                "ward-demo-4",
                "SEMI-2B",
                "Semi-Private Ward 2B",
                "SEMI_PRIVATE",
                "214",
                "VACANT",
                True,
                "NONE",
                None,
                "COMPLETED",
                "APPROVED",
                "READY",
            ),
        ),
        start=4,
    )
)

DEMO_WARDS = (
    {
        "id": "ward-demo-1",
        "code": "MED-4A",
        "name": "Medical Ward 4A",
        "ward_type": "GENERAL",
        "floor": "4",
        "department": "General Medicine",
    },
    {
        "id": "ward-demo-2",
        "code": "ISO-5D",
        "name": "Isolation Ward 5D",
        "ward_type": "SPECIAL",
        "floor": "5",
        "department": "Infection Control",
    },
    {
        "id": "ward-demo-3",
        "code": "ICU-3A",
        "name": "Intensive Care Unit 3A",
        "ward_type": "ICU",
        "floor": "3",
        "department": "Critical Care",
    },
    {
        "id": "ward-demo-4",
        "code": "SEMI-2B",
        "name": "Semi-Private Ward 2B",
        "ward_type": "SEMI_PRIVATE",
        "floor": "2",
        "department": "General Surgery",
    },
)

DEMO_ALERTS = (
    {
        "id": "alert-demo-restriction",
        "severity": "WARNING",
        "status": "NEW",
        "title": "Bed restriction active",
        "description": (
            "BED-5D-502 has an active isolation restriction. Do not start cleaning "
            "until authorized staff clear the restriction."
        ),
        "category": "RESTRICTION",
        "related_bed_id": "bed-demo-2",
        "related_bed_code": "BED-5D-502",
    },
    {
        "id": "alert-demo-vacancy",
        "severity": "WARNING",
        "status": "NEW",
        "title": "Vacancy confirmation needed",
        "description": (
            "BED-4A-107 does not have confirmed physical vacancy. Do not start "
            "cleaning until the bed system confirms it."
        ),
        "category": "VACANCY",
        "related_bed_id": "bed-demo-3",
        "related_bed_code": "BED-4A-107",
    },
    {
        "id": "alert-demo-failed-inspection",
        "severity": "WARNING",
        "status": "NEW",
        "title": "Failed inspection requires corrective cleaning",
        "description": (
            "BED-SEMI-212 failed its synthetic inspection. Complete corrective cleaning "
            "and request another inspection before readiness verification."
        ),
        "category": "FAILED_INSPECTION",
        "related_bed_id": "bed-demo-14",
        "related_bed_code": "BED-SEMI-212",
        "related_case_id": "case-demo-rework",
        "related_work_order_id": "work-order-demo-rework",
    },
)


def _seed_demo_workflow(db: Session) -> None:
    now = datetime.now(UTC)
    scenarios = (
        {
            "case_id": "case-demo-pending",
            "case_number": "HF-DEMO-001",
            "bed_id": "bed-demo-5",
            "bed_code": "BED-MED-202",
            "state": "PLANNED",
            "order_id": "work-order-demo-pending",
            "order_code": "WO-DEMO-001",
            "order_status": "PENDING",
            "age_hours": 1,
            "assigned": False,
            "inspection": None,
            "exception_type": None,
            "exception_reason": None,
        },
        {
            "case_id": "case-demo-cleaning",
            "case_number": "HF-DEMO-002",
            "bed_id": "bed-demo-6",
            "bed_code": "BED-MED-203",
            "state": "PLANNED",
            "order_id": "work-order-demo-cleaning",
            "order_code": "WO-DEMO-002",
            "order_status": "IN_PROGRESS",
            "age_hours": 2,
            "assigned": True,
            "inspection": None,
            "exception_type": None,
            "exception_reason": None,
        },
        {
            "case_id": "case-demo-inspection",
            "case_number": "HF-DEMO-003",
            "bed_id": "bed-demo-11",
            "bed_code": "BED-ICU-302",
            "state": "AWAITING_APPROVAL",
            "order_id": "work-order-demo-inspection",
            "order_code": "WO-DEMO-003",
            "order_status": "COMPLETED",
            "age_hours": 4,
            "assigned": True,
            "inspection": None,
            "exception_type": None,
            "exception_reason": None,
        },
        {
            "case_id": "case-demo-ready",
            "case_number": "HF-DEMO-004",
            "bed_id": "bed-demo-7",
            "bed_code": "BED-MED-204",
            "state": "VERIFIED",
            "order_id": "work-order-demo-ready",
            "order_code": "WO-DEMO-004",
            "order_status": "COMPLETED",
            "age_hours": 8,
            "assigned": True,
            "inspection": True,
            "exception_type": None,
            "exception_reason": None,
        },
        {
            "case_id": "case-demo-rework",
            "case_number": "HF-DEMO-005",
            "bed_id": "bed-demo-14",
            "bed_code": "BED-SEMI-212",
            "state": "ESCALATED",
            "order_id": "work-order-demo-rework",
            "order_code": "WO-DEMO-005",
            "order_status": "REWORK_REQUIRED",
            "age_hours": 3,
            "assigned": True,
            "inspection": False,
            "exception_type": "FAILED_INSPECTION",
            "exception_reason": "Inspection failed; corrective cleaning is required.",
        },
    )

    for scenario in scenarios:
        if db.get(WorkflowCase, scenario["case_id"]) is not None:
            continue
        bed = db.get(Bed, scenario["bed_id"])
        if bed is None:
            raise RuntimeError(f"Demo bed {scenario['bed_id']} is missing.")
        created_at = now - timedelta(hours=scenario["age_hours"])
        correlation_id = str(uuid4())
        event_id = f"evt-{scenario['case_id']}"
        case = WorkflowCase(
            id=scenario["case_id"],
            case_number=scenario["case_number"],
            event_id=event_id,
            correlation_id=correlation_id,
            bed_code=scenario["bed_code"],
            current_state=scenario["state"],
            policy_version=get_settings().policy_version,
            exception_type=scenario["exception_type"],
            exception_reason=scenario["exception_reason"],
            source_facts={
                "bed_occupancy_state": bed.occupancy_state,
                "physical_vacancy_confirmed": bed.vacancy_confirmed,
                "restriction_status": bed.restriction_status,
            },
            agent_recommendations={"cleaning_category": "STANDARD_TERMINAL"},
            created_at=created_at,
            updated_at=now,
        )
        db.add(case)
        db.flush()
        db.add(
            WorkflowEvent(
                event_id=event_id,
                case_id=case.id,
                source="mock_bed_mgmt",
                event_type="PHYSICAL_VACANCY_CONFIRMED",
                entity_id=bed.bed_code,
                occurred_at=created_at,
                schema_version="1.0",
                correlation_id=correlation_id,
                payload={"physical_vacancy_confirmed": True},
                processing_status="PROCESSED",
            )
        )
        work_order = WorkOrder(
            id=scenario["order_id"],
            work_order_code=scenario["order_code"],
            case_id=case.id,
            bed_code=bed.bed_code,
            idempotency_key=f"careflow:demo:{scenario['case_id']}",
            cleaning_category="STANDARD_TERMINAL",
            status=scenario["order_status"],
            sla_due_at=created_at + timedelta(hours=2),
            sla_status="ON_TRACK",
            started_at=created_at if scenario["order_status"] != "PENDING" else None,
            completed_at=created_at + timedelta(minutes=45)
            if scenario["order_status"] in ("COMPLETED", "REWORK_REQUIRED")
            else None,
            created_at=created_at,
            updated_at=now,
        )
        db.add(work_order)
        db.flush()
        if scenario["assigned"]:
            db.add(
                HousekeepingAssignment(
                    id=str(uuid4()),
                    work_order_id=work_order.id,
                    staff_id="hk-demo-001",
                    staff_name="Aisha Khan",
                    role="HOUSEKEEPING_STAFF",
                    assigned_at=created_at,
                    active=scenario["order_status"] in ("IN_PROGRESS", "REWORK_REQUIRED"),
                )
            )

        inspection_id = None
        if scenario["inspection"] is not None:
            inspection_id = str(uuid4())
            passed = scenario["inspection"]
            db.add(
                Inspection(
                    id=inspection_id,
                    case_id=case.id,
                    work_order_id=work_order.id,
                    inspector_id="demo.inspector@careflow.local",
                    checklist_passed=passed,
                    evidence_notes=(
                        "Synthetic checklist passed."
                        if passed
                        else "Synthetic inspection failed; corrective cleaning required."
                    ),
                    inspected_at=created_at + timedelta(minutes=60),
                )
            )
            db.flush()
            if passed:
                db.add(
                    Approval(
                        id=str(uuid4()),
                        case_id=case.id,
                        inspection_id=inspection_id,
                        action_scope="MARK_BED_READY",
                        status="APPROVED",
                        approver_id="demo.inspector@careflow.local",
                        approver_role="INSPECTOR",
                        expires_at=now + timedelta(days=1),
                        decided_at=created_at + timedelta(minutes=75),
                    )
                )

        actor_role = "HOUSEKEEPING_SUPERVISOR"
        actor = "demo.housekeeping@careflow.local"
        db.add(
            AuditLog(
                case_id=case.id,
                correlation_id=correlation_id,
                actor=actor,
                actor_role=actor_role,
                action="WORK_ORDER_CREATED",
                from_state="VALIDATED",
                to_state="PLANNED",
                policy_version=get_settings().policy_version,
                details={"work_order_id": work_order.id, "synthetic_seed": True},
                occurred_at=created_at,
            )
        )
        db.add(
            AuditLog(
                case_id=case.id,
                correlation_id=correlation_id,
                actor="demo.inspector@careflow.local"
                if scenario["inspection"] is not None
                else actor,
                actor_role="INSPECTOR" if scenario["inspection"] is not None else actor_role,
                action="INSPECTION_RECORDED"
                if scenario["inspection"] is not None
                else "WORK_ORDER_PROGRESS_RECORDED",
                from_state="AWAITING_APPROVAL" if scenario["inspection"] is not None else "PLANNED",
                to_state=scenario["state"],
                policy_version=get_settings().policy_version,
                details={
                    "inspection_id": inspection_id,
                    "work_order_id": work_order.id,
                    "synthetic_seed": True,
                },
                occurred_at=created_at + timedelta(minutes=60),
            )
        )


def _initial_bed_values(bed_data: dict, now: datetime) -> dict:
    values = dict(bed_data)
    if values.get("vacancy_confirmed"):
        values["vacancy_confirmed_at"] = now - timedelta(hours=8)
    if values.get("readiness_status") == "READY":
        values["last_verified_at"] = now - timedelta(hours=4)
    return values


def _ensure_demo_ward_types(db: Session) -> None:
    for ward_type_data in DEMO_WARD_TYPES:
        existing = db.scalar(
            select(WardType).where(WardType.code == ward_type_data["code"])
        )
        if existing is None:
            db.add(WardType(**ward_type_data, active=True))
    db.flush()


def seed_demo_beds_in_session(db: Session) -> None:
    now = datetime.now(UTC)
    _ensure_demo_ward_types(db)
    for ward_data in DEMO_WARDS:
        ward = db.get(Ward, ward_data["id"])
        if ward is None:
            db.add(Ward(**ward_data))
    db.flush()
    for bed_data in DEMO_BEDS:
        bed = db.scalar(select(Bed).where(Bed.bed_code == bed_data["bed_code"]))
        if bed is None:
            db.add(Bed(**_initial_bed_values(bed_data, now)))
        else:
            bed.ward_id = bed_data["ward_id"]
            bed.ward_code = bed_data["ward_code"]
            bed.ward_name = bed_data["ward_name"]
            bed.ward_type = bed_data.get("ward_type", "GENERAL")
    db.flush()
    for alert_data in DEMO_ALERTS:
        alert = db.get(Alert, alert_data["id"])
        if alert is None:
            db.add(Alert(**alert_data))
    control = db.get(SystemControl, "demo-control")
    if control is None:
        db.add(SystemControl(id="demo-control", kill_switch_enabled=False, queue_paused=False))
    _seed_demo_workflow(db)


def seed_demo_beds() -> None:
    if not get_settings().debug:
        raise RuntimeError("Synthetic seed data is available only in development mode.")
    with SessionLocal.begin() as db:
        seed_demo_beds_in_session(db)


def reset_demo_data(db: Session) -> None:
    if not get_settings().debug:
        raise RuntimeError("Synthetic seed data reset is available only in development mode.")
    demo_bed_codes = [bed["bed_code"] for bed in DEMO_BEDS]
    demo_case_ids = select(WorkflowCase.id).where(WorkflowCase.bed_code.in_(demo_bed_codes))
    demo_work_order_ids = select(WorkOrder.id).where(WorkOrder.bed_code.in_(demo_bed_codes))
    db.execute(
        delete(DemoScenarioExecution).where(
            DemoScenarioExecution.hospital_id == DEFAULT_HOSPITAL_ID
        )
    )
    db.execute(
        delete(AgentExecution).where(
            AgentExecution.hospital_id == DEFAULT_HOSPITAL_ID,
            or_(
                AgentExecution.bed_code.in_(demo_bed_codes),
                AgentExecution.case_id.in_(demo_case_ids),
                AgentExecution.work_order_id.in_(demo_work_order_ids),
            ),
        )
    )
    db.execute(
        delete(AuditLog).where(
            AuditLog.hospital_id == DEFAULT_HOSPITAL_ID,
            AuditLog.action.in_(("DEMO_SCENARIO_EXECUTED", "UNAUTHORIZED_ACTION_REJECTED")),
        )
    )
    db.execute(
        delete(Approval).where(
            Approval.hospital_id == DEFAULT_HOSPITAL_ID,
            Approval.case_id.in_(demo_case_ids),
        )
    )
    db.execute(
        delete(Inspection).where(
            Inspection.hospital_id == DEFAULT_HOSPITAL_ID,
            Inspection.case_id.in_(demo_case_ids),
        )
    )
    db.execute(
        delete(HousekeepingAssignment).where(
            HousekeepingAssignment.hospital_id == DEFAULT_HOSPITAL_ID,
            HousekeepingAssignment.work_order_id.in_(demo_work_order_ids),
        )
    )
    db.execute(
        delete(WorkOrder).where(
            WorkOrder.hospital_id == DEFAULT_HOSPITAL_ID,
            WorkOrder.id.in_(demo_work_order_ids),
        )
    )
    db.execute(
        delete(AuditLog).where(
            AuditLog.hospital_id == DEFAULT_HOSPITAL_ID,
            AuditLog.case_id.in_(demo_case_ids),
        )
    )
    db.execute(
        delete(WorkflowEvent).where(
            WorkflowEvent.hospital_id == DEFAULT_HOSPITAL_ID,
            WorkflowEvent.case_id.in_(demo_case_ids),
        )
    )
    db.execute(
        delete(WorkflowCase).where(
            WorkflowCase.hospital_id == DEFAULT_HOSPITAL_ID,
            WorkflowCase.id.in_(demo_case_ids),
        )
    )
    db.execute(
        delete(Alert).where(
            Alert.hospital_id == DEFAULT_HOSPITAL_ID,
            Alert.related_bed_code.in_(demo_bed_codes),
        )
    )
    db.execute(
        delete(Bed).where(
            Bed.hospital_id == DEFAULT_HOSPITAL_ID,
            Bed.bed_code.in_(demo_bed_codes),
        )
    )
    db.flush()
    _ensure_demo_ward_types(db)
    for ward_data in DEMO_WARDS:
        ward = db.get(Ward, ward_data["id"])
        if ward is None:
            db.add(Ward(**ward_data))
        else:
            for key, value in ward_data.items():
                setattr(ward, key, value)
    db.flush()
    now = datetime.now(UTC)
    for bed_data in DEMO_BEDS:
        db.add(Bed(**_initial_bed_values(bed_data, now)))
    db.flush()
    for alert_data in DEMO_ALERTS:
        db.add(Alert(**alert_data))
    control = db.get(SystemControl, "demo-control")
    if control is None:
        db.add(SystemControl(id="demo-control", kill_switch_enabled=False, queue_paused=False))
    else:
        control.kill_switch_enabled = False
        control.queue_paused = False
        control.updated_by = None
    _seed_demo_workflow(db)
    db.commit()


if __name__ == "__main__":
    seed_demo_beds()
