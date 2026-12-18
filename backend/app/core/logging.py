"""Structured logging utilities with sensitive field redaction."""

import logging
import sys
from typing import Any

REDACTED_KEYS = frozenset(
    {
        "api_key",
        "azure_openai_api_key",
        "authorization",
        "password",
        "secret",
        "demo_auth_secret",
        "token",
        "patient_name",
        "ssn",
        "dob",
    }
)


def redact_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """Return a copy of payload with sensitive keys masked."""
    sanitized: dict[str, Any] = {}
    for key, value in payload.items():
        if key.lower() in REDACTED_KEYS:
            sanitized[key] = "[REDACTED]"
        elif isinstance(value, dict):
            sanitized[key] = redact_payload(value)
        else:
            sanitized[key] = value
    return sanitized


def configure_logging(debug: bool = False) -> None:
    """Configure root structured logger for backend services."""
    level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        stream=sys.stdout,
        force=True,
    )
