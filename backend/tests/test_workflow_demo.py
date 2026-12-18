from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import select

from app.connectors.mock_bed_management import set_fault_mode
from app.db.models import Approval, AuditLog, Bed, WorkflowCase, WorkOrder
from tests.conftest import role_headers


def event_payload(bed_code: str = "BED-4A-102", **payload_overrides: object) -> dict:
    payload = {
        "discharge_confirmed": True,
        "physical_vacancy_confirmed": True,
        "cleaning_category": "STANDARD_TERMINAL",
    }
    payload.update(payload_overrides)
    return {
        "event_id": f"evt-{uuid4()}",
        "source": "mock_bed_mgmt",
        "event_type": "PATIENT_DISCHARGE_CONFIRMED",
        "entity_id": bed_code,
        "occurred_at": "2026-12-17T10:00:00Z",
        "schema_version": "1.0",
        "correlation_id": str(uuid4()),
        "payload": payload,
    }


def start_work_order(client) -> tuple[dict, str]:
    response = client.post(
        "/api/v1/events",
        json=event_payload(),
        headers=role_headers("BED_COORDINATOR"),
    )
    assert response.status_code == 200
    result = response.json()
    assert result["current_state"] == "PLANNED"
    return result, result["work_order_id"]


def complete_cleaning(client, work_order_id: str) -> None:
    response = client.patch(
        f"/api/v1/work-orders/{work_order_id}",
        json={"status": "IN_PROGRESS"},
        headers=role_headers("HOUSEKEEPING_SUPERVISOR"),
    )
    assert response.status_code == 200
    response = client.patch(
        f"/api/v1/work-orders/{work_order_id}",
        json={"status": "COMPLETED"},
        headers=role_headers("HOUSEKEEPING_SUPERVISOR"),
    )
    assert response.status_code == 200


def test_confirmed_vacancy_to_verified_ready_with_audit(client) -> None:
    started, work_order_id = start_work_order(client)
    complete_cleaning(client, work_order_id)

    missing_approval = client.post(
        f"/api/v1/cases/{started['case_id']}/approve",
        headers=role_headers("INSPECTOR"),
    )
    assert missing_approval.status_code == 409

    inspection = client.post(
        "/api/v1/inspections",
        json={
            "work_order_id": work_order_id,
            "checklist_passed": True,
            "evidence_notes": "Synthetic checklist passed; room and bed checked.",
        },
        headers=role_headers("INSPECTOR"),
    )
    assert inspection.status_code == 200

    approved = client.post(
        f"/api/v1/cases/{started['case_id']}/approve",
        headers=role_headers("INSPECTOR"),
    )
    assert approved.status_code == 200
    assert approved.json()["current_state"] == "VERIFIED"
    assert approved.json()["readiness_status"] == "READY"

    with client.app.state.TestingSession() as db:
        bed = db.scalar(select(Bed).where(Bed.bed_code == "BED-4A-102"))
        assert bed.readiness_status == "READY"
        assert bed.authoritative_readiness_status == "READY"
        assert db.scalar(select(AuditLog).where(AuditLog.action == "READINESS_VERIFIED"))


def test_duplicate_event_returns_existing_work_order(client) -> None:
    event = event_payload()
    first = client.post("/api/v1/events", json=event, headers=role_headers())
    second = client.post("/api/v1/events", json=event, headers=role_headers())

    assert first.status_code == second.status_code == 200
    assert first.json()["work_order_id"] == second.json()["work_order_id"]
    assert second.json()["duplicate"] is True
    with client.app.state.TestingSession() as db:
        assert len(db.scalars(select(WorkOrder)).all()) == 1


def test_missing_vacancy_and_restriction_do_not_create_work_orders(client) -> None:
    missing = client.post(
        "/api/v1/events",
        json=event_payload("BED-4A-107"),
        headers=role_headers(),
    )
    restricted = client.post(
        "/api/v1/events",
        json=event_payload("BED-5D-502"),
        headers=role_headers(),
    )

    assert missing.json()["exception_type"] == "MISSING_VACANCY_CONFIRMATION"
    assert restricted.json()["exception_type"] == "BED_RESTRICTION"
    with client.app.state.TestingSession() as db:
        assert len(db.scalars(select(WorkOrder)).all()) == 0


def test_role_checks_block_unauthorized_work_order_updates_and_approval(client) -> None:
    started, work_order_id = start_work_order(client)
    changed = client.patch(
        f"/api/v1/work-orders/{work_order_id}",
        json={"status": "IN_PROGRESS"},
        headers=role_headers("BED_COORDINATOR"),
    )
    approval = client.post(
        f"/api/v1/cases/{started['case_id']}/approve",
        headers=role_headers("HOUSEKEEPING_SUPERVISOR"),
    )
    assert changed.status_code == 403
    assert approval.status_code == 403


def test_verification_mismatch_escalates_without_marking_bed_ready(client) -> None:
    started, work_order_id = start_work_order(client)
    complete_cleaning(client, work_order_id)
    client.post(
        "/api/v1/inspections",
        json={
            "work_order_id": work_order_id,
            "checklist_passed": True,
            "evidence_notes": "Synthetic checklist passed.",
        },
        headers=role_headers("INSPECTOR"),
    )
    set_fault_mode("verification_mismatch")
    failed = client.post(
        f"/api/v1/cases/{started['case_id']}/approve",
        headers=role_headers("INSPECTOR"),
    )

    assert failed.status_code == 409
    with client.app.state.TestingSession() as db:
        case = db.get(WorkflowCase, started["case_id"])
        bed = db.scalar(select(Bed).where(Bed.bed_code == "BED-4A-102"))
        assert case.current_state == "ESCALATED"
        assert case.exception_type == "VERIFICATION_MISMATCH"
        assert bed.readiness_status == "NOT_READY"
        assert bed.authoritative_readiness_status == "NOT_READY"


def test_expired_inspection_approval_cannot_mark_bed_ready(client) -> None:
    started, work_order_id = start_work_order(client)
    complete_cleaning(client, work_order_id)
    client.post(
        "/api/v1/inspections",
        json={
            "work_order_id": work_order_id,
            "checklist_passed": True,
            "evidence_notes": "Synthetic checklist passed.",
        },
        headers=role_headers("INSPECTOR"),
    )
    with client.app.state.TestingSession.begin() as db:
        approval = db.scalar(select(Approval).where(Approval.case_id == started["case_id"]))
        approval.expires_at = datetime.now(UTC) - timedelta(minutes=1)

    expired = client.post(
        f"/api/v1/cases/{started['case_id']}/approve",
        headers=role_headers("INSPECTOR"),
    )

    assert expired.status_code == 409
    with client.app.state.TestingSession() as db:
        approval = db.scalar(select(Approval).where(Approval.case_id == started["case_id"]))
        bed = db.scalar(select(Bed).where(Bed.bed_code == "BED-4A-102"))
        assert approval.status == "EXPIRED"
        assert bed.readiness_status == "NOT_READY"


def test_connector_failure_exhausts_retries_and_keeps_bed_not_ready(client) -> None:
    started, work_order_id = start_work_order(client)
    complete_cleaning(client, work_order_id)
    client.post(
        "/api/v1/inspections",
        json={
            "work_order_id": work_order_id,
            "checklist_passed": True,
            "evidence_notes": "Synthetic checklist passed.",
        },
        headers=role_headers("INSPECTOR"),
    )
    set_fault_mode("connector_failure")
    failed = client.post(
        f"/api/v1/cases/{started['case_id']}/approve",
        headers=role_headers("INSPECTOR"),
    )

    assert failed.status_code == 503
    with client.app.state.TestingSession() as db:
        case = db.get(WorkflowCase, started["case_id"])
        bed = db.scalar(select(Bed).where(Bed.bed_code == "BED-4A-102"))
        audit = db.scalar(select(AuditLog).where(AuditLog.action == "READINESS_WRITE_FAILED"))
        assert case.current_state == "FAILED"
        assert bed.readiness_status == "NOT_READY"
        assert audit.details["attempts"] == 3


def test_invalid_event_and_unauthorized_ingestion_are_rejected(client) -> None:
    invalid = event_payload()
    invalid["schema_version"] = "9.0"
    unsafe_payload = event_payload()
    unsafe_payload["payload"]["patient_name"] = "Synthetic placeholder"
    bad_event = client.post("/api/v1/events", json=invalid, headers=role_headers())
    unsafe_event = client.post("/api/v1/events", json=unsafe_payload, headers=role_headers())
    unauthorized = client.post(
        "/api/v1/events",
        json=event_payload(),
        headers=role_headers("AUDITOR"),
    )
    assert bad_event.status_code == 422
    assert unsafe_event.status_code == 422
    assert unauthorized.status_code == 403
