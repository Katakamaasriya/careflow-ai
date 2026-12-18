"""A small local connector that simulates authoritative bed readiness."""

from sqlalchemy.orm import Session

from app.db.models import Bed

fault_mode = "healthy"


class ConnectorUnavailable(Exception):
    """Raised when the local mock connector is configured to fail."""


def set_fault_mode(mode: str) -> None:
    global fault_mode
    fault_mode = mode


def mark_bed_ready(db: Session, bed: Bed, idempotency_key: str) -> dict[str, str]:
    if fault_mode == "connector_failure":
        raise ConnectorUnavailable("Mock bed-management connector is unavailable.")
    if fault_mode == "verification_mismatch":
        return {"idempotency_key": idempotency_key, "result": "write_not_applied"}

    bed.authoritative_readiness_status = "READY"
    db.flush()
    return {"idempotency_key": idempotency_key, "result": "accepted"}


def read_bed_readiness(bed: Bed) -> str:
    return bed.authoritative_readiness_status
