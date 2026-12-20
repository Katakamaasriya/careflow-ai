"""Insert a small synthetic bed set for local workflow demonstrations."""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.base import SessionLocal
from app.db.models import (
    Alert,
    Approval,
    AuditLog,
    Bed,
    Inspection,
    SystemControl,
    Ward,
    WorkflowCase,
    WorkflowEvent,
    WorkOrder,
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
                "NOT_STARTED",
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
)


def seed_demo_beds() -> None:
    with SessionLocal.begin() as db:
        for ward_data in DEMO_WARDS:
            ward = db.get(Ward, ward_data["id"])
            if ward is None:
                db.add(Ward(**ward_data))
        for bed_data in DEMO_BEDS:
            bed = db.scalar(select(Bed).where(Bed.bed_code == bed_data["bed_code"]))
            if bed is None:
                db.add(Bed(**bed_data))
            else:
                bed.ward_id = bed_data["ward_id"]
                bed.ward_code = bed_data["ward_code"]
                bed.ward_name = bed_data["ward_name"]
                bed.ward_type = bed_data.get("ward_type", "GENERAL")
        for alert_data in DEMO_ALERTS:
            alert = db.get(Alert, alert_data["id"])
            if alert is None:
                db.add(Alert(**alert_data))
        control = db.get(SystemControl, "demo-control")
        if control is None:
            db.add(SystemControl(id="demo-control", kill_switch_enabled=False, queue_paused=False))


def reset_demo_data(db: Session) -> None:
    for model in (
        Approval,
        Inspection,
        WorkOrder,
        AuditLog,
        Alert,
        WorkflowEvent,
        WorkflowCase,
        Bed,
        Ward,
        SystemControl,
    ):
        db.execute(delete(model))
    db.flush()
    for ward_data in DEMO_WARDS:
        db.add(Ward(**ward_data))
    for bed_data in DEMO_BEDS:
        db.add(Bed(**bed_data))
    for alert_data in DEMO_ALERTS:
        db.add(Alert(**alert_data))
    db.add(SystemControl(id="demo-control", kill_switch_enabled=False, queue_paused=False))
    db.commit()


if __name__ == "__main__":
    seed_demo_beds()
