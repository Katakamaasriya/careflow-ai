"""SQLAlchemy base and database session dependency."""

from collections.abc import Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    """Base class for application database models."""


def _build_engine():
    database_url = get_settings().database_url
    if database_url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    elif database_url.startswith("postgresql"):
        connect_args = {"connect_timeout": 3}
    else:
        connect_args = {}
    return create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def set_tenant_strict(session: Session, hospital_id: str) -> None:
    """Bind the active transaction's PostgreSQL RLS hospital context."""
    bind = session.get_bind()
    if bind.dialect.name == "postgresql":
        session.execute(
            text("SELECT set_config('app.hospital_id', :hospital_id, true)"),
            {"hospital_id": hospital_id},
        )


@event.listens_for(Session, "after_begin")
def _apply_rls_context(session: Session, transaction, connection) -> None:
    if connection.dialect.name != "postgresql":
        return
    from app.db.models import get_current_hospital_id

    hospital_id = get_current_hospital_id()
    if hospital_id is not None:
        connection.execute(
            text("SELECT set_config('app.hospital_id', :hospital_id, true)"),
            {"hospital_id": hospital_id},
        )


def get_db() -> Generator[Session, None, None]:
    """Provide one database session per request."""
    with SessionLocal() as session:
        yield session
