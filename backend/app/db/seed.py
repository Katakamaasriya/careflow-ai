"""Insert a small synthetic bed set for local workflow demonstrations."""

from sqlalchemy import select

from app.db.base import SessionLocal
from app.db.models import Alert, Bed

DEMO_BEDS = (
    {
        "id": "bed-demo-1",
        "bed_code": "BED-4A-102",
        "ward_id": "ward-demo-1",
        "ward_code": "MED-4A",
        "ward_name": "Medical Ward 4A",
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
        "room_number": "107",
        "occupancy_state": "VACANT",
        "vacancy_confirmed": False,
        "restriction_status": "NONE",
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
        for bed_data in DEMO_BEDS:
            bed = db.scalar(select(Bed).where(Bed.bed_code == bed_data["bed_code"]))
            if bed is None:
                db.add(Bed(**bed_data))
        for alert_data in DEMO_ALERTS:
            alert = db.get(Alert, alert_data["id"])
            if alert is None:
                db.add(Alert(**alert_data))


if __name__ == "__main__":
    seed_demo_beds()
