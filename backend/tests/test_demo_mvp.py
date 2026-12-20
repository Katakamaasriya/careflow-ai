from sqlalchemy import select

from app.db.models import Bed, SystemControl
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


def test_operations_admin_controls_queue_and_reset_demo_data(client) -> None:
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
        assert len(beds) == 16
        assert control.kill_switch_enabled is False
        assert control.queue_paused is False
