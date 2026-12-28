from datetime import UTC, datetime
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver

from app.core.auth import DemoActor
from app.db.models import AgentExecution
from app.schemas.workflow import EventEnvelope
from app.services.agent_orchestration import get_agent_execution_state, run_agent_graph
from tests.conftest import role_headers


def _event() -> EventEnvelope:
    return EventEnvelope.model_validate(
        {
            "event_id": f"agent-test-{uuid4()}",
            "source": "mock_bed_mgmt",
            "event_type": "PATIENT_DISCHARGE_CONFIRMED",
            "entity_id": "BED-4A-102",
            "occurred_at": datetime.now(UTC).isoformat(),
            "schema_version": "1.0",
            "correlation_id": str(uuid4()),
            "payload": {
                "discharge_confirmed": True,
                "physical_vacancy_confirmed": True,
                "cleaning_category": "STANDARD_TERMINAL",
            },
        }
    )


def test_langgraph_routes_event_and_restores_checkpoint(client) -> None:
    checkpoint = InMemorySaver()
    actor = DemoActor(
        actor="demo.coordinator@careflow.local",
        role="BED_COORDINATOR",
    )
    with client.app.state.TestingSession() as db:
        execution, result = run_agent_graph(
            db,
            "event",
            actor,
            event=_event(),
            checkpointer=checkpoint,
        )
        restored = get_agent_execution_state(checkpoint, execution)

    assert result["route"] == "end"
    assert result["completed_nodes"] == [
        "intake_validation",
        "bed_resource",
        "housekeeping",
    ]
    assert restored is not None
    assert restored.checkpoint["channel_values"]["completed_nodes"] == result["completed_nodes"]

    response = client.get("/api/v1/agents/executions", headers=role_headers("AUDITOR"))
    assert response.status_code == 200
    saved_execution = next(row for row in response.json() if row["id"] == execution.id)
    assert saved_execution["status"] == "WAITING_HOUSEKEEPING"
    assert saved_execution["current_node"] is None


def test_invalid_event_has_failed_graph_execution(client) -> None:
    response = client.post(
        "/api/v1/events",
        json={"schema_version": "invalid"},
        headers=role_headers("BED_COORDINATOR"),
    )

    assert response.status_code == 422
    executions = client.get(
        "/api/v1/agents/executions", headers=role_headers("AUDITOR")
    ).json()
    invalid_run = next(row for row in executions if row["operation"] == "invalid_event")
    assert invalid_run["status"] == "FAILED"
    assert invalid_run["current_node"] == "intake_validation"
    assert "Event validation failed" in invalid_run["error_message"]

    with client.app.state.TestingSession() as db:
        assert db.get(AgentExecution, invalid_run["id"]) is not None


def test_duplicate_event_stops_after_intake_node(client) -> None:
    event = _event().model_dump(mode="json")
    headers = role_headers("BED_COORDINATOR")
    first = client.post("/api/v1/events", json=event, headers=headers)
    second = client.post("/api/v1/events", json=event, headers=headers)

    assert first.status_code == second.status_code == 200
    assert second.json()["duplicate"] is True
    executions = client.get(
        "/api/v1/agents/executions", headers=role_headers("AUDITOR")
    ).json()
    duplicate_run = next(
        row
        for row in executions
        if row["operation"] == "event"
        and any("duplicate ignored" in item["decision"] for item in row["decisions"])
    )
    assert duplicate_run["completed_nodes"] == ["intake_validation"]


def test_restricted_event_does_not_route_to_housekeeping(client) -> None:
    event = _event().model_dump(mode="json")
    event["entity_id"] = "BED-5D-502"
    response = client.post(
        "/api/v1/events",
        json=event,
        headers=role_headers("BED_COORDINATOR"),
    )

    assert response.status_code == 200
    assert response.json()["current_state"] == "ESCALATED"
    execution = client.get(
        "/api/v1/agents/executions", headers=role_headers("AUDITOR")
    ).json()[0]
    assert execution["status"] == "ESCALATED"
    assert execution["completed_nodes"] == ["intake_validation", "bed_resource"]
