from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.connectors.mock_bed_management import set_fault_mode
from app.core.config import Settings, get_settings
from app.db.base import Base, get_db
from app.db.models import Alert, Bed
from app.main import app


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Generator[TestClient, None, None]:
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
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(engine)
    app.state.TestingSession = TestingSession

    def override_get_db() -> Generator[Session, None, None]:
        with TestingSession() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    set_fault_mode("healthy")
    with TestingSession.begin() as db:
        db.add_all(
            [
                Bed(
                    id="bed-1",
                    bed_code="BED-4A-102",
                    ward_id="ward-1",
                    ward_code="MED-4A",
                    ward_name="Medical Ward 4A",
                    room_number="102",
                    occupancy_state="VACANT",
                    vacancy_confirmed=True,
                    restriction_status="NONE",
                ),
                Bed(
                    id="bed-2",
                    bed_code="BED-5D-502",
                    ward_id="ward-2",
                    ward_code="ISO-5D",
                    ward_name="Isolation Ward 5D",
                    room_number="502",
                    occupancy_state="VACANT",
                    vacancy_confirmed=True,
                    restriction_status="ISOLATION",
                ),
                Bed(
                    id="bed-3",
                    bed_code="BED-4A-107",
                    ward_id="ward-1",
                    ward_code="MED-4A",
                    ward_name="Medical Ward 4A",
                    room_number="107",
                    occupancy_state="VACANT",
                    vacancy_confirmed=False,
                    restriction_status="NONE",
                ),
                Bed(
                    id="bed-4",
                    bed_code="BED-MED-201",
                    ward_id="ward-demo-1",
                    ward_code="MED-4A",
                    ward_name="Medical Ward 4A",
                    ward_type="GENERAL",
                    room_number="201",
                    occupancy_state="OCCUPIED",
                    vacancy_confirmed=False,
                    restriction_status="NONE",
                ),
            ]
        )
        db.add_all(
            [
                Alert(
                    id="alert-new",
                    severity="WARNING",
                    status="NEW",
                    title="Vacancy confirmation needed",
                    description="Synthetic alert for an unconfirmed vacancy.",
                    category="VACANCY",
                    related_bed_id="bed-3",
                    related_bed_code="BED-4A-107",
                ),
                Alert(
                    id="alert-acknowledged",
                    severity="CRITICAL",
                    status="ACKNOWLEDGED",
                    title="Synthetic verification issue",
                    description="Synthetic alert awaiting authorized resolution.",
                    category="VERIFICATION",
                    acknowledged_by="demo.coordinator@careflow.local",
                    related_bed_id="bed-2",
                    related_bed_code="BED-5D-502",
                ),
            ]
        )

    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    get_settings.cache_clear()
    del app.state.TestingSession
    engine.dispose()


def role_headers(role: str = "BED_COORDINATOR") -> dict[str, str]:
    actor_by_role = {
        "BED_COORDINATOR": "demo.coordinator@careflow.local",
        "HOUSEKEEPING_SUPERVISOR": "demo.housekeeping@careflow.local",
        "INSPECTOR": "demo.inspector@careflow.local",
        "OPERATIONS_ADMIN": "demo.admin@careflow.local",
        "AUDITOR": "demo.auditor@careflow.local",
    }
    return {"X-Demo-Actor": actor_by_role[role], "X-Demo-Role": role}
