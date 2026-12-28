from sqlalchemy import select

from app.db.models import (
    Alert,
    Bed,
    HousekeepingAssignment,
    Inspection,
    SystemControl,
    Ward,
    WorkflowCase,
    WorkOrder,
)
from tests.conftest import role_headers


def test_wards_dashboard_and_connector_controls_are_available(client) -> None:
    wards = client.get("/api/v1/wards", headers=role_headers("AUDITOR"))
    dashboard = client.get("/api/v1/dashboard/summary", headers=role_headers("AUDITOR"))
    system = client.get("/api/v1/system/controls", headers=role_headers("AUDITOR"))
    agents = client.get("/api/v1/agents", headers=role_headers("AUDITOR"))

    assert wards.status_code == dashboard.status_code == system.status_code == 200
    assert dashboard.status_code == 200
    assert agents.status_code == 200
    assert dashboard.json()["kpis"]["total_beds"] >= 3
    assert dashboard.json()["data_source_mode"] == "live_api"


def test_vacancy_confirmation_requires_bed_coordinator_and_blocks_restrictions(client) -> None:
    occupied = client.get(
        "/api/v1/beds",
        params={"occupancy_state": "OCCUPIED"},
        headers=role_headers("OPERATIONS_ADMIN"),
    )
    assert occupied.status_code == 200
    target = next(bed for bed in occupied.json() if bed["restriction_status"] == "NONE")

    unauthorized = client.patch(
        f"/api/v1/beds/{target['id']}/confirm-vacancy",
        json={"confirmed": True},
        headers=role_headers("AUDITOR"),
    )
    confirmed = client.patch(
        f"/api/v1/beds/{target['id']}/confirm-vacancy",
        json={"confirmed": True},
        headers=role_headers("BED_COORDINATOR"),
    )

    assert unauthorized.status_code == 403
    assert confirmed.status_code == 200
    assert confirmed.json()["occupancy_state"] == "VACANT"
    assert confirmed.json()["vacancy_confirmed"] is True

    restricted = next(
        bed
        for bed in client.get("/api/v1/beds", headers=role_headers()).json()
        if bed["restriction_status"] != "NONE"
    )
    blocked = client.patch(
        f"/api/v1/beds/{restricted['id']}/confirm-vacancy",
        json={"confirmed": True},
        headers=role_headers("OPERATIONS_ADMIN"),
    )
    assert blocked.status_code == 409


def test_bed_status_corrections_are_role_checked(client) -> None:
    bed = client.get("/api/v1/beds", headers=role_headers("OPERATIONS_ADMIN")).json()[3]

    unauthorized_restriction = client.patch(
        f"/api/v1/beds/{bed['id']}/restriction",
        json={"restriction_status": "MAINTENANCE", "restriction_reason": "Synthetic maintenance"},
        headers=role_headers("AUDITOR"),
    )
    updated_restriction = client.patch(
        f"/api/v1/beds/{bed['id']}/restriction",
        json={"restriction_status": "MAINTENANCE", "restriction_reason": "Synthetic maintenance"},
        headers=role_headers("BED_COORDINATOR"),
    )
    cleared_restriction = client.patch(
        f"/api/v1/beds/{bed['id']}/restriction",
        json={"restriction_status": "NONE", "restriction_reason": None},
        headers=role_headers("OPERATIONS_ADMIN"),
    )
    unauthorized_occupancy = client.patch(
        f"/api/v1/beds/{bed['id']}/occupancy",
        json={"occupancy_state": "RESERVED", "vacancy_confirmed": False},
        headers=role_headers("HOUSEKEEPING_SUPERVISOR"),
    )

    assert unauthorized_restriction.status_code == 403
    assert updated_restriction.status_code == 200
    assert updated_restriction.json()["restriction_status"] == "MAINTENANCE"
    assert cleared_restriction.status_code == 200
    assert unauthorized_occupancy.status_code == 403


def test_operations_admin_controls_queue_and_reset_demo_data(client) -> None:
    with client.app.state.TestingSession.begin() as db:
        db.add(
            Ward(
                id="ward-custom",
                code="CUSTOM",
                name="Custom Ward",
                ward_type="GENERAL",
                floor="8",
                department="Custom Services",
            )
        )
        db.flush()
        db.add(
            Bed(
                id="bed-custom",
                bed_code="BED-CUSTOM-001",
                ward_id="ward-custom",
                ward_code="CUSTOM",
                ward_name="Custom Ward",
                room_number="001",
            )
        )
    unauthorized = client.patch(
        "/api/v1/system/controls",
        json={"queue_paused": True},
        headers=role_headers("AUDITOR"),
    )
    updated = client.patch(
        "/api/v1/system/controls",
        json={"kill_switch_enabled": True, "queue_paused": True},
        headers=role_headers("OPERATIONS_ADMIN"),
    )
    reset = client.post("/api/v1/demo/reset", headers=role_headers("OPERATIONS_ADMIN"))

    assert unauthorized.status_code == 403
    assert updated.status_code == 200
    assert updated.json()["kill_switch_enabled"] is True
    assert updated.json()["queue_paused"] is True
    assert reset.status_code == 200
    assert reset.json() == {"reset": True, "beds": 16, "wards": 4}
    with client.app.state.TestingSession() as db:
        beds = db.scalars(select(Bed)).all()
        control = db.get(SystemControl, "demo-control")
        assert len(beds) == 17
        assert sum(bed.id.startswith("bed-demo-") for bed in beds) == 16
        assert db.get(Bed, "bed-custom") is not None
        assert db.get(Ward, "ward-custom") is not None
        assert len(db.scalars(select(Ward)).all()) == 5
        assert len(db.scalars(select(WorkflowCase)).all()) == 5
        assert len(db.scalars(select(WorkOrder)).all()) == 5
        assert len(db.scalars(select(HousekeepingAssignment)).all()) == 4
        assert len(db.scalars(select(Inspection)).all()) == 2
        assert len(db.scalars(select(Alert)).all()) == 3
        assert control.kill_switch_enabled is False
        assert control.queue_paused is False
