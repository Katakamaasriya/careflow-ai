from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sqlalchemy import select

from app.connectors.mock_bed_management import set_fault_mode
from app.db.models import (
    Alert,
    Approval,
    AuditLog,
    Bed,
    HousekeepingAssignment,
    Inspection,
    WorkflowCase,
    WorkflowEvent,
    WorkOrder,
)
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
        "occurred_at": datetime.now(UTC).isoformat(),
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
    event_result = response.json()
    assert event_result["current_state"] == "VALIDATED"
    assert event_result["work_order_id"] is None
    created = client.post(
        "/api/v1/work-orders",
        json={
            "bed_id": "bed-1",
            "cleaning_category": "STANDARD_TERMINAL",
            "idempotency_key": f"hk-demo-{uuid4()}",
        },
        headers=role_headers("HOUSEKEEPING_SUPERVISOR"),
    )
    assert created.status_code == 200
    assigned = client.post(
        f"/api/v1/work-orders/{created.json()['id']}/assign",
        json={"staff_id": "hk-staff-001", "staff_name": "Aisha Khan"},
        headers=role_headers("HOUSEKEEPING_SUPERVISOR"),
    )
    assert assigned.status_code == 200
    return {
        "case_id": created.json()["case_id"],
        "current_state": "PLANNED",
    }, created.json()["id"]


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
    inspection_alerts = client.get(
        "/api/v1/alerts", params={"category": "MISSING_INSPECTION"}, headers=role_headers("AUDITOR")
    )
    assert any(
        alert["related_work_order_id"] == work_order_id and alert["status"] == "NEW"
        for alert in inspection_alerts.json()
    )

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
    cleared_alerts = client.get(
        "/api/v1/alerts",
        params={"category": "MISSING_INSPECTION"},
        headers=role_headers("AUDITOR"),
    )
    assert any(
        alert["related_work_order_id"] == work_order_id and alert["status"] == "RESOLVED"
        for alert in cleared_alerts.json()
    )

    approved = client.post(
        f"/api/v1/cases/{started['case_id']}/approve",
        headers=role_headers("INSPECTOR"),
    )
    assert approved.status_code == 200
    assert approved.json()["current_state"] == "VERIFIED"
    assert approved.json()["readiness_status"] == "READY"
    graph_runs = client.get(
        "/api/v1/agents/executions", headers=role_headers("AUDITOR")
    ).json()
    inspection_run = next(
        row
        for row in graph_runs
        if row["operation"] == "inspection"
        and row["work_order_id"] == work_order_id
        and row["status"] == "WAITING_APPROVAL"
    )
    readiness_run = next(
        row
        for row in graph_runs
        if row["operation"] == "readiness"
        and row["case_id"] == started["case_id"]
        and row["status"] == "COMPLETED"
    )
    assert inspection_run["completed_nodes"] == ["safety_verification"]
    assert readiness_run["completed_nodes"] == ["safety_verification"]

    with client.app.state.TestingSession() as db:
        bed = db.scalar(select(Bed).where(Bed.bed_code == "BED-4A-102"))
        assert bed.readiness_status == "READY"
        assert bed.authoritative_readiness_status == "READY"
        assert db.scalar(select(AuditLog).where(AuditLog.action == "READINESS_VERIFIED"))


def test_duplicate_event_returns_existing_validated_case(client) -> None:
    event = event_payload()
    first = client.post("/api/v1/events", json=event, headers=role_headers())
    second = client.post("/api/v1/events", json=event, headers=role_headers())

    assert first.status_code == second.status_code == 200
    assert first.json()["case_id"] == second.json()["case_id"]
    assert first.json()["work_order_id"] is None
    assert second.json()["work_order_id"] is None
    assert second.json()["duplicate"] is True
    with client.app.state.TestingSession() as db:
        assert len(db.scalars(select(WorkOrder)).all()) == 0


def test_second_event_for_active_bed_does_not_open_another_case(client) -> None:
    first = client.post(
        "/api/v1/events",
        json=event_payload(),
        headers=role_headers("BED_COORDINATOR"),
    )
    second = client.post(
        "/api/v1/events",
        json=event_payload(),
        headers=role_headers("BED_COORDINATOR"),
    )

    assert first.status_code == second.status_code == 200
    assert second.json()["duplicate"] is True
    assert second.json()["case_id"] == first.json()["case_id"]
    with client.app.state.TestingSession() as db:
        assert len(db.scalars(select(WorkflowCase)).all()) == 1
        assert len(db.scalars(select(WorkflowEvent)).all()) == 2
        assert len(db.scalars(select(WorkOrder)).all()) == 0
    alerts = client.get(
        "/api/v1/alerts",
        params={"category": "DUPLICATE_EVENT"},
        headers=role_headers("AUDITOR"),
    )
    assert len(alerts.json()) == 1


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
    alerts = client.get("/api/v1/alerts", headers=role_headers("AUDITOR")).json()
    assert any(
        alert["category"] == "VACANCY" and alert["related_bed_code"] == "BED-4A-107"
        for alert in alerts
    )
    assert any(
        alert["category"] == "RESTRICTION" and alert["related_bed_code"] == "BED-5D-502"
        for alert in alerts
    )
    with client.app.state.TestingSession() as db:
        assert len(db.scalars(select(WorkOrder)).all()) == 0


def test_exception_review_closes_queue_without_marking_bed_ready(client) -> None:
    missing = client.post(
        "/api/v1/events",
        json=event_payload("BED-4A-107"),
        headers=role_headers("BED_COORDINATOR"),
    ).json()
    missing_note = client.post(
        f"/api/v1/exceptions/{missing['case_id']}/resolve",
        json={"resolution_notes": "  "},
        headers=role_headers("INSPECTOR"),
    )
    unauthorized = client.post(
        f"/api/v1/exceptions/{missing['case_id']}/resolve",
        json={"resolution_notes": "Reviewed by auditor."},
        headers=role_headers("AUDITOR"),
    )
    resolved = client.post(
        f"/api/v1/exceptions/{missing['case_id']}/resolve",
        json={"resolution_notes": "Reviewed and safely closed."},
        headers=role_headers("INSPECTOR"),
    )
    assert missing_note.status_code == 422
    assert unauthorized.status_code == 403
    assert resolved.status_code == 200
    assert resolved.json()["current_state"] == "RESOLVED"
    assert resolved.json()["resolution_notes"] == "Reviewed and safely closed."
    assert client.post(
        f"/api/v1/exceptions/{missing['case_id']}/resolve",
        json={"resolution_notes": "Reviewed and safely closed."},
        headers=role_headers("INSPECTOR"),
    ).status_code == 409
    remaining = client.get("/api/v1/exceptions", headers=role_headers("AUDITOR"))
    assert all(item["id"] != missing["case_id"] for item in remaining.json())
    with client.app.state.TestingSession() as db:
        bed = db.scalar(select(Bed).where(Bed.bed_code == "BED-4A-107"))
        case = db.get(WorkflowCase, missing["case_id"])
        assert case.current_state == "RESOLVED"
        assert bed.readiness_status != "READY"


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


def test_work_order_creation_and_assignment_are_housekeeping_actions(client) -> None:
    request = {
        "bed_id": "bed-4",
        "cleaning_category": "STANDARD_TERMINAL",
        "idempotency_key": "hk-demo-idempotency-001",
    }
    unauthorized = client.post(
        "/api/v1/work-orders",
        json=request,
        headers=role_headers("BED_COORDINATOR"),
    )
    unconfirmed = client.post(
        "/api/v1/work-orders",
        json=request,
        headers=role_headers("HOUSEKEEPING_SUPERVISOR"),
    )
    assert unauthorized.status_code == 403
    assert unconfirmed.status_code == 409

    confirmed = client.patch(
        "/api/v1/beds/bed-4/confirm-vacancy",
        json={"confirmed": True},
        headers=role_headers("BED_COORDINATOR"),
    )
    assert confirmed.status_code == 200
    created = client.post(
        "/api/v1/work-orders",
        json=request,
        headers=role_headers("HOUSEKEEPING_SUPERVISOR"),
    )
    replay = client.post(
        "/api/v1/work-orders",
        json=request,
        headers=role_headers("HOUSEKEEPING_SUPERVISOR"),
    )
    assert created.status_code == replay.status_code == 200
    assert created.json()["id"] == replay.json()["id"]
    assert created.json()["assigned_staff"] == []

    started_without_assignment = client.patch(
        f"/api/v1/work-orders/{created.json()['id']}",
        json={"status": "IN_PROGRESS"},
        headers=role_headers("HOUSEKEEPING_SUPERVISOR"),
    )
    assigned = client.post(
        f"/api/v1/work-orders/{created.json()['id']}/assign",
        json={"staff_id": "hk-staff-001", "staff_name": "Aisha Khan"},
        headers=role_headers("HOUSEKEEPING_SUPERVISOR"),
    )
    assert started_without_assignment.status_code == 409
    assert assigned.status_code == 200
    assert assigned.json()["status"] == "ASSIGNED"
    assert assigned.json()["assigned_staff"][0]["staff_name"] == "Aisha Khan"
    with client.app.state.TestingSession() as db:
        assert db.scalar(select(HousekeepingAssignment).where(
            HousekeepingAssignment.work_order_id == created.json()["id"]
        ))


def test_failed_inspection_requires_rework_before_reinspection(client) -> None:
    started, work_order_id = start_work_order(client)
    complete_cleaning(client, work_order_id)
    failed_inspection = client.post(
        "/api/v1/inspections",
        json={
            "work_order_id": work_order_id,
            "checklist_passed": False,
            "evidence_notes": "Synthetic inspection failed; re-cleaning required.",
        },
        headers=role_headers("INSPECTOR"),
    )
    executions = client.get(
        "/api/v1/agents/executions", headers=role_headers("AUDITOR")
    ).json()
    inspection_run = next(
        row
        for row in executions
        if row["operation"] == "inspection" and row["work_order_id"] == work_order_id
    )

    assert failed_inspection.status_code == 200
    assert inspection_run["status"] == "WAITING_HOUSEKEEPING"
    assert inspection_run["completed_nodes"] == ["safety_verification", "housekeeping"]
    with client.app.state.TestingSession() as db:
        case = db.get(WorkflowCase, started["case_id"])
        work_order = db.get(WorkOrder, work_order_id)
        bed = db.scalar(select(Bed).where(Bed.bed_code == "BED-4A-102"))
        assert case.current_state == "ESCALATED"
        assert case.exception_type == "FAILED_INSPECTION"
        assert work_order.status == "REWORK_REQUIRED"
        assert bed.readiness_status == "NOT_READY"
    alerts = client.get("/api/v1/alerts", headers=role_headers("AUDITOR")).json()
    assert any(
        alert["category"] == "FAILED_INSPECTION"
        and alert["related_work_order_id"] == work_order_id
        for alert in alerts
    )

    approve_too_early = client.post(
        f"/api/v1/cases/{started['case_id']}/approve",
        headers=role_headers("INSPECTOR"),
    )
    assert approve_too_early.status_code == 409

    complete_cleaning(client, work_order_id)
    passed_inspection = client.post(
        "/api/v1/inspections",
        json={
            "work_order_id": work_order_id,
            "checklist_passed": True,
            "evidence_notes": "Synthetic corrective cleaning passed inspection.",
        },
        headers=role_headers("INSPECTOR"),
    )
    approved = client.post(
        f"/api/v1/cases/{started['case_id']}/approve",
        headers=role_headers("INSPECTOR"),
    )
    assert passed_inspection.status_code == approved.status_code == 200
    assert approved.json()["readiness_status"] == "READY"
    with client.app.state.TestingSession() as db:
        inspections = db.scalars(
            select(Inspection).where(Inspection.work_order_id == work_order_id)
        ).all()
        assert len(inspections) == 2
        assert {inspection.checklist_passed for inspection in inspections} == {False, True}


def test_cleaning_sla_breach_creates_a_critical_alert(client) -> None:
    _, work_order_id = start_work_order(client)
    with client.app.state.TestingSession.begin() as db:
        work_order = db.get(WorkOrder, work_order_id)
        work_order.sla_due_at = datetime.now(UTC) - timedelta(minutes=1)

    started = client.patch(
        f"/api/v1/work-orders/{work_order_id}",
        json={"status": "IN_PROGRESS"},
        headers=role_headers("HOUSEKEEPING_SUPERVISOR"),
    )
    assert started.status_code == 200
    assert started.json()["sla_status"] == "BREACHED"
    alerts = client.get(
        "/api/v1/alerts",
        params={"category": "CLEANING_DELAY"},
        headers=role_headers("AUDITOR"),
    )
    assert any(
        alert["related_work_order_id"] == work_order_id
        and alert["severity"] == "CRITICAL"
        for alert in alerts.json()
    )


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
    alerts = client.get("/api/v1/alerts", headers=role_headers("AUDITOR")).json()
    assert any(
        alert["category"] == "VERIFICATION_FAILURE"
        and alert["related_work_order_id"] == work_order_id
        for alert in alerts
    )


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
    alerts = client.get("/api/v1/alerts", headers=role_headers("AUDITOR")).json()
    assert any(
        alert["category"] == "CONNECTOR_FAILURE"
        and alert["related_work_order_id"] == work_order_id
        and alert["severity"] == "CRITICAL"
        for alert in alerts
    )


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
    with client.app.state.TestingSession() as db:
        invalid_alert = db.scalar(
            select(Alert).where(Alert.category == "INVALID_EVENT").order_by(Alert.created_at.desc())
        )
        assert invalid_alert is not None
        assert invalid_alert.status == "NEW"
    non_object = client.post(
        "/api/v1/events",
        json=["not", "an", "object"],
        headers=role_headers("BED_COORDINATOR"),
    )
    assert non_object.status_code == 422


def test_stale_event_is_persisted_and_does_not_modify_bed(client) -> None:
    stale = event_payload("BED-4A-102")
    stale["occurred_at"] = (datetime.now(UTC) - timedelta(hours=1)).isoformat()

    response = client.post(
        "/api/v1/events",
        json=stale,
        headers=role_headers("BED_COORDINATOR"),
    )

    assert response.status_code == 422
    with client.app.state.TestingSession() as db:
        bed = db.scalar(select(Bed).where(Bed.bed_code == "BED-4A-102"))
        alert = db.scalar(select(Alert).where(Alert.category == "STALE_EVENT"))
        audit = db.scalar(select(AuditLog).where(AuditLog.action == "EVENT_REJECTED_STALE_EVENT"))
        assert bed.occupancy_state == "VACANT"
        assert bed.vacancy_confirmed is True
        assert alert is not None
        assert audit is not None


def test_out_of_order_event_for_ready_bed_is_rejected(client) -> None:
    ready_bed = "BED-5D-502"
    with client.app.state.TestingSession.begin() as db:
        bed = db.scalar(select(Bed).where(Bed.bed_code == ready_bed))
        bed.readiness_status = "READY"
        bed.authoritative_readiness_status = "READY"
    event = event_payload(ready_bed)

    response = client.post(
        "/api/v1/events",
        json=event,
        headers=role_headers("BED_COORDINATOR"),
    )

    assert response.status_code == 409
    with client.app.state.TestingSession() as db:
        bed = db.scalar(select(Bed).where(Bed.bed_code == ready_bed))
        alert = db.scalar(select(Alert).where(Alert.category == "OUT_OF_ORDER_EVENT"))
        audit = db.scalar(
            select(AuditLog).where(AuditLog.action == "EVENT_REJECTED_OUT_OF_ORDER_EVENT")
        )
        assert bed.readiness_status == "READY"
        assert alert is not None
        assert audit is not None
