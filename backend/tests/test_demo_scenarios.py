from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.connectors import mock_bed_management
from app.connectors.mock_bed_management import set_fault_mode
from app.core.auth import ROLE_ACTORS
from app.core.config import Settings, get_settings
from app.db.base import Base, get_db
from app.db.models import AgentExecution, Bed, DemoScenarioExecution
from app.db.seed import seed_demo_beds_in_session
from app.main import app
from tests.conftest import role_headers

SCENARIO_ROLES = (
    ("login.authorized", "AUDITOR"),
    ("login.denied", "AUDITOR"),
    ("beds.vacancy.success", "BED_COORDINATOR"),
    ("beds.vacancy.unauthorized", "HOUSEKEEPING_SUPERVISOR"),
    ("wards.general", "AUDITOR"),
    ("wards.special.restriction", "HOUSEKEEPING_SUPERVISOR"),
    ("housekeeping.complete", "HOUSEKEEPING_SUPERVISOR"),
    ("housekeeping.out-of-order", "HOUSEKEEPING_SUPERVISOR"),
    ("inspection.pass", "INSPECTOR"),
    ("inspection.rework", "OPERATIONS_ADMIN"),
    ("readiness.ready", "OPERATIONS_ADMIN"),
    ("readiness.blocked", "OPERATIONS_ADMIN"),
    ("agents.four-node", "OPERATIONS_ADMIN"),
    ("agents.exception-recovery", "OPERATIONS_ADMIN"),
    ("events.accept-duplicate", "BED_COORDINATOR"),
    ("events.stale", "BED_COORDINATOR"),
    ("alerts.resolve", "INSPECTOR"),
    ("alerts.critical", "INSPECTOR"),
    ("audit.authorized", "OPERATIONS_ADMIN"),
    ("audit.denied", "AUDITOR"),
    ("connectors.healthy", "OPERATIONS_ADMIN"),
    ("connectors.failure-recovery", "OPERATIONS_ADMIN"),
    ("postgres.fresh-session", "OPERATIONS_ADMIN"),
    ("postgres.failed-write", "HOUSEKEEPING_SUPERVISOR"),
)


@pytest.fixture
def scenario_client(monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
    test_settings = Settings(
        _env_file=None,
        app_env="test",
        debug=True,
        demo_auth_enabled=True,
        database_url="sqlite://",
    )
    get_settings.cache_clear()
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("DEBUG", "true")
    monkeypatch.setenv("DEMO_AUTH_ENABLED", "true")
    monkeypatch.setenv("DATABASE_URL", "sqlite://")
    app.dependency_overrides[get_settings] = lambda: test_settings

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(engine)
    app.state.TestingSession = testing_session

    def override_get_db() -> Generator[Session, None, None]:
        with testing_session() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    set_fault_mode("healthy")
    with testing_session.begin() as db:
        seed_demo_beds_in_session(db)

    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.clear()
        get_settings.cache_clear()
        del app.state.TestingSession
        set_fault_mode("healthy")
        engine.dispose()


@pytest.mark.parametrize(("scenario_key", "role"), SCENARIO_ROLES)
def test_demo_scenario_executes_against_synthetic_database(
    scenario_client: TestClient, scenario_key: str, role: str
) -> None:
    response = scenario_client.post(
        f"/api/v1/demo/scenarios/{scenario_key}/run",
        headers=role_headers(role),
    )

    assert response.status_code == 200, response.text
    result = response.json()
    assert result["outcome"] == "PASSED", result["actual_result"]
    assert result["scenario_key"] == scenario_key
    assert result["actor_role"] == role


def test_scenario_catalog_includes_two_paths_per_module(scenario_client: TestClient) -> None:
    response = scenario_client.get("/api/v1/demo/scenarios", headers=role_headers("AUDITOR"))

    assert response.status_code == 200
    scenarios = response.json()["scenarios"]
    by_module: dict[str, list[dict]] = {}
    for scenario in scenarios:
        by_module.setdefault(scenario["module"], []).append(scenario)
    assert len(scenarios) == 24
    assert all(len(module_scenarios) == 2 for module_scenarios in by_module.values())


def test_scenarios_enforce_actual_role_and_cannot_repeat_without_reset(
    scenario_client: TestClient,
) -> None:
    forbidden = scenario_client.post(
        "/api/v1/demo/scenarios/beds.vacancy.success/run",
        headers=role_headers("INSPECTOR"),
    )
    passed = scenario_client.post(
        "/api/v1/demo/scenarios/login.authorized/run",
        headers=role_headers("AUDITOR"),
    )
    repeated = scenario_client.post(
        "/api/v1/demo/scenarios/login.authorized/run",
        headers=role_headers("AUDITOR"),
    )

    assert forbidden.status_code == 403
    assert passed.status_code == 200
    assert repeated.status_code == 409


def test_reset_removes_demo_scenario_and_agent_history_only(
    scenario_client: TestClient,
) -> None:
    scenario = scenario_client.post(
        "/api/v1/demo/scenarios/agents.four-node/run",
        headers=role_headers("OPERATIONS_ADMIN"),
    )
    assert scenario.status_code == 200

    with scenario_client.app.state.TestingSession.begin() as db:
        db.add(
            AgentExecution(
                id="execution-custom",
                thread_id="thread-custom",
                operation="custom",
                status="COMPLETED",
                actor=ROLE_ACTORS["OPERATIONS_ADMIN"],
                actor_role="OPERATIONS_ADMIN",
                bed_code="BED-CUSTOM-001",
                completed_nodes=[],
                decisions=[],
            )
        )
        db.add(
            AgentExecution(
                id="execution-linked",
                thread_id="thread-linked",
                operation="custom",
                status="FAILED",
                actor=ROLE_ACTORS["OPERATIONS_ADMIN"],
                actor_role="OPERATIONS_ADMIN",
                case_id="case-demo-pending",
                work_order_id="work-order-demo-pending",
                completed_nodes=[],
                decisions=[],
            )
        )

    set_fault_mode("connector_failure")
    reset = scenario_client.post("/api/v1/demo/reset", headers=role_headers("OPERATIONS_ADMIN"))

    assert reset.status_code == 200
    assert mock_bed_management.fault_mode == "healthy"
    with scenario_client.app.state.TestingSession() as db:
        assert db.scalar(select(DemoScenarioExecution.id)) is None
        assert (
            db.scalar(select(AgentExecution.id).where(AgentExecution.bed_code.like("BED-%")))
            == "execution-custom"
        )
        assert db.get(AgentExecution, "execution-linked") is None
        assert (
            db.scalar(select(Bed).where(Bed.bed_code == "BED-MED-201")).occupancy_state
            == "OCCUPIED"
        )
    repeated_scenario = scenario_client.post(
        "/api/v1/demo/scenarios/agents.four-node/run",
        headers=role_headers("OPERATIONS_ADMIN"),
    )
    assert repeated_scenario.status_code == 200
    assert repeated_scenario.json()["outcome"] == "PASSED"
