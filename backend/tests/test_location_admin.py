import pytest
from fastapi import HTTPException
from sqlalchemy import select, text

from app.core import auth
from app.core.config import Settings
from app.db import seed
from app.db.models import AuditLog, Bed, Ward, WorkflowCase


def role_headers(role: str = "BED_COORDINATOR") -> dict[str, str]:
    actors = {
        "BED_COORDINATOR": "demo.coordinator@careflow.local",
        "HOUSEKEEPING_SUPERVISOR": "demo.housekeeping@careflow.local",
        "INSPECTOR": "demo.inspector@careflow.local",
        "OPERATIONS_ADMIN": "demo.admin@careflow.local",
        "AUDITOR": "demo.auditor@careflow.local",
    }
    return {"X-Demo-Actor": actors[role], "X-Demo-Role": role}


def create_ward(client, *, code: str = "MED-A", type_code: str = "GENERAL") -> dict:
    type_response = client.post(
        "/api/v1/ward-types",
        headers=role_headers("OPERATIONS_ADMIN"),
        json={"code": type_code, "name": f"{type_code.title()} Ward"},
    )
    assert type_response.status_code in (201, 409)
    ward_response = client.post(
        "/api/v1/wards",
        headers=role_headers("OPERATIONS_ADMIN"),
        json={
            "code": code,
            "name": f"Ward {code}",
            "ward_type": type_code,
            "floor": "2",
            "department": "Medicine",
            "building": "North",
            "restrictions": [],
            "bed_code_prefix": "BED",
            "bed_number_width": 3,
        },
    )
    assert ward_response.status_code == 201
    return ward_response.json()


def create_bed(client, ward_id: str, room: str = "101") -> dict:
    response = client.post(
        "/api/v1/beds",
        headers=role_headers("OPERATIONS_ADMIN"),
        json={"ward_id": ward_id, "room_number": room},
    )
    assert response.status_code == 201
    return response.json()


def test_ward_types_and_ward_configuration_are_persistent(client):
    ward = create_ward(client)
    ward_type = client.get("/api/v1/ward-types", headers=role_headers("OPERATIONS_ADMIN")).json()[0]
    renamed_type = client.patch(
        f"/api/v1/ward-types/{ward_type['id']}",
        headers=role_headers("OPERATIONS_ADMIN"),
        json={"name": "General Medical"},
    )
    assert renamed_type.status_code == 200
    assert renamed_type.json()["name"] == "General Medical"

    updated = client.patch(
        f"/api/v1/wards/{ward['id']}",
        headers=role_headers("OPERATIONS_ADMIN"),
        json={"building": "South", "floor": "3", "restrictions": ["Isolation"]},
    )
    assert updated.status_code == 200
    assert updated.json()["building"] == "South"
    assert updated.json()["restrictions"] == ["Isolation"]
    assert client.get("/api/v1/ward-types", headers=role_headers()).json()[0]["code"] == "GENERAL"


def test_generated_bed_ids_capacity_and_readiness_safety(client):
    ward = create_ward(client)
    bed = create_bed(client, ward["id"])

    assert bed["bed_code"] == "BED-MED-A-001"
    assert (
        client.get("/api/v1/beds", headers=role_headers()).json()[0]["readiness_status"]
        == "NOT_READY"
    )
    updated_ward = client.get("/api/v1/wards", headers=role_headers()).json()[0]
    assert updated_ward["total_beds"] == 1
    assert updated_ward["vacant_beds"] == 1
    assert updated_ward["occupied_beds"] == 0

    invalid = client.post(
        "/api/v1/beds",
        headers=role_headers("OPERATIONS_ADMIN"),
        json={"ward_id": ward["id"], "room_number": "102", "readiness_status": "READY"},
    )
    assert invalid.status_code == 422
    assert (
        client.get("/api/v1/beds", headers=role_headers()).json()[0]["readiness_status"]
        == "NOT_READY"
    )


def test_generated_duplicate_bed_id_is_rejected_without_changing_inventory(client):
    ward = create_ward(client)
    original = create_bed(client, ward["id"])
    with client.app.state.TestingSession.begin() as db:
        db.get(Ward, ward["id"]).next_bed_number = 1

    conflict = client.post(
        "/api/v1/beds",
        headers=role_headers("OPERATIONS_ADMIN"),
        json={"ward_id": ward["id"], "room_number": "102"},
    )
    assert conflict.status_code == 409
    beds = client.get("/api/v1/beds", headers=role_headers()).json()
    assert [bed["id"] for bed in beds if bed["ward_id"] == ward["id"]] == [original["id"]]


def test_bed_transfer_is_audited_and_inactive_bed_is_retained(client):
    origin = create_ward(client, code="MED-A")
    destination = create_ward(client, code="SURG-B")
    bed = create_bed(client, origin["id"])

    transfer = client.patch(
        f"/api/v1/beds/{bed['id']}",
        headers=role_headers("OPERATIONS_ADMIN"),
        json={"ward_id": destination["id"]},
    )
    assert transfer.status_code == 200
    assert transfer.json()["ward_id"] == destination["id"]

    with client.app.state.TestingSession() as db:
        audit = db.scalar(select(AuditLog).where(AuditLog.action == "BED_TRANSFERRED"))
        assert audit is not None
        assert audit.details["from_ward_id"] == origin["id"]
        assert audit.details["to_ward_id"] == destination["id"]

    deactivated = client.post(
        f"/api/v1/beds/{bed['id']}/deactivate",
        headers=role_headers("OPERATIONS_ADMIN"),
    )
    assert deactivated.status_code == 200
    assert deactivated.json()["active"] is False
    active_beds = client.get("/api/v1/beds", headers=role_headers()).json()
    assert all(active["id"] != bed["id"] for active in active_beds)
    historical = client.get(
        "/api/v1/beds?include_inactive=true",
        headers=role_headers("OPERATIONS_ADMIN"),
    )
    assert historical.status_code == 200
    assert any(item["id"] == bed["id"] for item in historical.json())
    with client.app.state.TestingSession() as db:
        assert db.get(Bed, bed["id"]).active is False


def test_active_workflow_blocks_bed_deactivation(client):
    ward = create_ward(client)
    bed = create_bed(client, ward["id"])
    with client.app.state.TestingSession.begin() as db:
        db.add(
            WorkflowCase(
                id="case-admin-check",
                case_number="HF-ADMIN-CHECK",
                event_id="event-admin-check",
                correlation_id="correlation-admin-check",
                bed_code=bed["bed_code"],
                current_state="RECEIVED",
                policy_version="test-policy",
                source_facts={},
                agent_recommendations={},
            )
        )

    response = client.post(
        f"/api/v1/beds/{bed['id']}/deactivate",
        headers=role_headers("OPERATIONS_ADMIN"),
    )
    assert response.status_code == 409
    with client.app.state.TestingSession() as db:
        assert db.get(Bed, bed["id"]).active is True


def test_all_roles_can_view_wards_but_only_admin_can_manage_them(client):
    for role in (
        "OPERATIONS_ADMIN",
        "BED_COORDINATOR",
        "HOUSEKEEPING_SUPERVISOR",
        "INSPECTOR",
        "AUDITOR",
    ):
        assert client.get("/api/v1/wards", headers=role_headers(role)).status_code == 200

    denied = client.post(
        "/api/v1/ward-types",
        headers=role_headers("BED_COORDINATOR"),
        json={"code": "PAEDIATRIC", "name": "Paediatric"},
    )
    assert denied.status_code == 403
    hidden_types = client.get(
        "/api/v1/ward-types?include_inactive=true",
        headers=role_headers("BED_COORDINATOR"),
    )
    assert hidden_types.status_code == 403


def test_hospital_scoping_hides_records_owned_by_another_hospital(client):
    ward = create_ward(client)
    bed = create_bed(client, ward["id"])
    with client.app.state.TestingSession.begin() as db:
        db.execute(
            text(
                "INSERT INTO hospitals (id, code, name, active) "
                "VALUES ('hospital-other', 'OTHER', 'Other Hospital', 1)"
            )
        )
        db.execute(
            text(
                "INSERT INTO wards "
                "(id, hospital_id, code, name, ward_type, floor, department, building, "
                "restrictions, bed_code_prefix, next_bed_number, bed_number_width, active) "
                "VALUES ('ward-other', 'hospital-other', 'OTHER-A', 'Other Ward', "
                "'GENERAL', '1', 'Other', '', '[]', 'BED', 1, 3, 1)"
            )
        )

    wards = client.get("/api/v1/wards", headers=role_headers("OPERATIONS_ADMIN"))
    assert wards.status_code == 200
    assert all(ward["id"] != "ward-other" for ward in wards.json())
    cross_hospital_transfer = client.patch(
        f"/api/v1/beds/{bed['id']}",
        headers=role_headers("OPERATIONS_ADMIN"),
        json={"ward_id": "ward-other"},
    )
    assert cross_hospital_transfer.status_code == 422


def test_default_settings_do_not_enable_demo_authentication_or_controls():
    settings = Settings(_env_file=None)
    assert settings.debug is False
    assert settings.demo_auth_enabled is False


def test_demo_auth_and_seed_data_fail_closed_without_development_mode(monkeypatch):
    settings = Settings(_env_file=None)
    monkeypatch.setattr(auth, "get_settings", lambda: settings)
    monkeypatch.setattr(seed, "get_settings", lambda: settings)
    with pytest.raises(HTTPException) as auth_error:
        auth.get_demo_actor(
            actor="demo.admin@careflow.local",
            role="OPERATIONS_ADMIN",
        )
    assert auth_error.value.status_code == 503
    with pytest.raises(RuntimeError, match="development mode"):
        seed.seed_demo_beds()


def test_step1_fixes_ward_sync_custom_prefix_policy_and_dashboard(client, monkeypatch):
    from datetime import UTC, datetime
    from uuid import uuid4

    from app.core.config import Settings, get_settings

    custom_settings = Settings(
        _env_file=None,
        app_env="test",
        debug=True,
        demo_auth_enabled=True,
        database_url="sqlite://",
        policy_version="test-policy-v2.0.0",
    )
    get_settings.cache_clear()
    monkeypatch.setenv("POLICY_VERSION", "test-policy-v2.0.0")

    # Seed includes default WardTypes idempotently
    with client.app.state.TestingSession.begin() as db:
        seed.seed_demo_beds_in_session(db)
        seed.seed_demo_beds_in_session(db)
    ward_types = client.get("/api/v1/ward-types", headers=role_headers()).json()
    assert {"GENERAL", "SPECIAL", "ICU", "SEMI_PRIVATE"} <= {wt["code"] for wt in ward_types}

    # Custom bed prefix ward + bed creation
    ward_resp = client.post(
        "/api/v1/wards",
        headers=role_headers("OPERATIONS_ADMIN"),
        json={
            "code": "CRD-1",
            "name": "Cardiology One",
            "ward_type": "SPECIAL",
            "floor": "1",
            "department": "Cardiology",
            "building": "East",
            "restrictions": [],
            "bed_code_prefix": "ICU",
            "bed_number_width": 2,
        },
    )
    assert ward_resp.status_code == 201
    ward = ward_resp.json()
    bed = create_bed(client, ward["id"], room="10")
    assert bed["bed_code"] == "ICU-CRD-1-01"

    # Ward edit syncs Bed.ward_name and ward_type
    patch_ward = client.patch(
        f"/api/v1/wards/{ward['id']}",
        headers=role_headers("OPERATIONS_ADMIN"),
        json={"name": "Cardiology East", "ward_type": "ICU"},
    )
    assert patch_ward.status_code == 200
    beds_after = client.get("/api/v1/beds", headers=role_headers()).json()
    synced = next(b for b in beds_after if b["id"] == bed["id"])
    assert synced["ward_name"] == "Cardiology East"
    assert synced["ward_type"] == "ICU"

    # Custom-prefix bed code accepted by /events and CaseResult includes ward_code + policy_version
    evt_resp = client.post(
        "/api/v1/events",
        headers=role_headers("BED_COORDINATOR"),
        json={
            "event_id": f"evt-custom-{uuid4()}",
            "source": "mock_bed_mgmt",
            "event_type": "PATIENT_DISCHARGE_CONFIRMED",
            "entity_id": bed["bed_code"],
            "occurred_at": datetime.now(UTC).isoformat(),
            "schema_version": "1.0",
            "correlation_id": str(uuid4()),
            "payload": {
                "discharge_confirmed": True,
                "physical_vacancy_confirmed": True,
                "cleaning_category": "STANDARD_TERMINAL",
            },
        },
    )
    assert evt_resp.status_code == 200
    cases = client.get("/api/v1/cases", headers=role_headers()).json()
    created_case = next(c for c in cases if c["bed_code"] == bed["bed_code"])
    assert created_case["ward_code"] == "CRD-1"

    # Restriction toggle syncs authoritative_readiness_status
    r1 = client.patch(
        f"/api/v1/beds/{bed['id']}/restriction",
        headers=role_headers("BED_COORDINATOR"),
        json={"restriction_status": "MAINTENANCE", "restriction_reason": "Check"},
    )
    assert r1.status_code == 200
    with client.app.state.TestingSession() as db:
        assert db.get(Bed, bed["id"]).authoritative_readiness_status == "BLOCKED"
    r2 = client.patch(
        f"/api/v1/beds/{bed['id']}/restriction",
        headers=role_headers("BED_COORDINATOR"),
        json={"restriction_status": "NONE"},
    )
    assert r2.status_code == 200
    with client.app.state.TestingSession() as db:
        assert db.get(Bed, bed["id"]).authoritative_readiness_status == "NOT_READY"

    # Inactive beds excluded from dashboard summary + new KPIs + policy_version
    summary_before = client.get("/api/v1/dashboard/summary", headers=role_headers()).json()
    assert summary_before["policy_version"] == custom_settings.policy_version
    assert "median_work_order_latency_minutes" in summary_before["kpis"]
    assert summary_before["kpis"]["bed_state_consistency_pct"] == 100.0
    assert isinstance(summary_before["kpis"]["active_wards"], int)

    with client.app.state.TestingSession.begin() as db:
        db.get(Bed, bed["id"]).active = False
    summary_after = client.get("/api/v1/dashboard/summary", headers=role_headers()).json()
    assert summary_after["kpis"]["total_beds"] == summary_before["kpis"]["total_beds"] - 1
    get_settings.cache_clear()
