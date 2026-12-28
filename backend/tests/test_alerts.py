from sqlalchemy import select

from app.db.models import Alert, AuditLog
from tests.conftest import role_headers


def test_alert_filters_return_matching_persistent_records(client) -> None:
    response = client.get(
        "/api/v1/alerts?severity=WARNING&status=NEW&category=VACANCY&search=107",
        headers=role_headers("AUDITOR"),
    )

    assert response.status_code == 200
    assert [alert["id"] for alert in response.json()] == ["alert-new"]


def test_alert_acknowledgement_is_persistent_and_audited(client) -> None:
    response = client.post(
        "/api/v1/alerts/alert-new/acknowledge",
        headers=role_headers("BED_COORDINATOR"),
    )

    assert response.status_code == 200
    assert response.json()["status"] == "ACKNOWLEDGED"
    assert response.json()["acknowledged_by"] == "demo.coordinator@careflow.local"
    with client.app.state.TestingSession() as db:
        alert = db.get(Alert, "alert-new")
        audit = db.scalar(select(AuditLog).where(AuditLog.action == "ALERT_ACKNOWLEDGED"))
        assert alert.status == "ACKNOWLEDGED"
        assert audit.details == {"alert_id": alert.id}
        assert audit.actor_role == "BED_COORDINATOR"


def test_acknowledging_critical_alert_does_not_resolve_it(client) -> None:
    with client.app.state.TestingSession.begin() as db:
        db.add(
            Alert(
                id="critical-alert",
                severity="CRITICAL",
                status="NEW",
                title="Synthetic connector failure",
                description="The mock bed connector is unavailable.",
                category="CONNECTOR_FAILURE",
                related_bed_code="BED-4A-102",
            )
        )

    acknowledged = client.post(
        "/api/v1/alerts/critical-alert/acknowledge",
        headers=role_headers("OPERATIONS_ADMIN"),
    )

    assert acknowledged.status_code == 200
    assert acknowledged.json()["status"] == "ACKNOWLEDGED"
    assert acknowledged.json()["resolved_at"] is None


def test_alert_actions_enforce_role_and_transition_order(client) -> None:
    unauthorized = client.post(
        "/api/v1/alerts/alert-new/acknowledge",
        headers=role_headers("AUDITOR"),
    )
    resolve_before_acknowledge = client.post(
        "/api/v1/alerts/alert-new/resolve",
        json={"resolution_notes": "Synthetic condition reviewed."},
        headers=role_headers("INSPECTOR"),
    )
    acknowledge_again = client.post(
        "/api/v1/alerts/alert-acknowledged/acknowledge",
        headers=role_headers("BED_COORDINATOR"),
    )
    assert unauthorized.status_code == 403
    assert resolve_before_acknowledge.status_code == 409
    assert acknowledge_again.status_code == 409


def test_alert_resolution_requires_acknowledgement_role_and_note(client) -> None:
    unauthorized = client.post(
        "/api/v1/alerts/alert-acknowledged/resolve",
        json={"resolution_notes": "Synthetic condition reviewed."},
        headers=role_headers("HOUSEKEEPING_SUPERVISOR"),
    )
    missing_note = client.post(
        "/api/v1/alerts/alert-acknowledged/resolve",
        json={"resolution_notes": "  "},
        headers=role_headers("INSPECTOR"),
    )
    whitespace_note = client.post(
        "/api/v1/alerts/alert-acknowledged/resolve",
        json={"resolution_notes": "   "},
        headers=role_headers("INSPECTOR"),
    )
    resolved = client.post(
        "/api/v1/alerts/alert-acknowledged/resolve",
        json={"resolution_notes": "Restriction was cleared by authorized staff."},
        headers=role_headers("INSPECTOR"),
    )

    assert unauthorized.status_code == 403
    assert missing_note.status_code == 422
    assert whitespace_note.status_code == 422
    assert resolved.status_code == 200
    assert resolved.json()["status"] == "RESOLVED"
    assert resolved.json()["resolution_notes"] == "Restriction was cleared by authorized staff."
    with client.app.state.TestingSession() as db:
        audit = db.scalar(select(AuditLog).where(AuditLog.action == "ALERT_RESOLVED"))
        assert audit.actor_role == "INSPECTOR"
        assert audit.from_state == "ACKNOWLEDGED"
        assert audit.to_state == "RESOLVED"
