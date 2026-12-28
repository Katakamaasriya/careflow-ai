"""Smoke tests for the CareFlow AI backend health endpoint."""

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint_returns_ok_and_synthetic_notice() -> None:
    """Verify /api/v1/health reports ok status, mock provider, and demonstration notice."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["llm_provider"] == "mock"
    assert body["is_demonstration_data"] is True
    assert "SYNTHETIC" in body["synthetic_notice"]
    assert body["infrastructure"]["api"]["status"] == "healthy"
    assert body["infrastructure"]["database"]["status"] in ("connected", "unavailable")
    assert set(body["simulated_connectors"]) >= {
        "mock_ehr",
        "mock_bed_management",
        "mock_housekeeping",
        "mock_inspection",
    }
