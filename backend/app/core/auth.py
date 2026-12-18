"""Local-only role checks for the synthetic demonstration API."""

from dataclasses import dataclass
from typing import Annotated, Literal

from fastapi import Depends, Header, HTTPException, status

DemoRole = Literal[
    "BED_COORDINATOR",
    "HOUSEKEEPING_SUPERVISOR",
    "INSPECTOR",
    "OPERATIONS_ADMIN",
    "AUDITOR",
]

ROLE_ACTORS: dict[DemoRole, str] = {
    "BED_COORDINATOR": "demo.coordinator@careflow.local",
    "HOUSEKEEPING_SUPERVISOR": "demo.housekeeping@careflow.local",
    "INSPECTOR": "demo.inspector@careflow.local",
    "OPERATIONS_ADMIN": "demo.admin@careflow.local",
    "AUDITOR": "demo.auditor@careflow.local",
}


@dataclass(frozen=True)
class DemoActor:
    actor: str
    role: DemoRole


def get_demo_actor(
    actor: Annotated[str | None, Header(alias="X-Demo-Actor")] = None,
    role: Annotated[str | None, Header(alias="X-Demo-Role")] = None,
) -> DemoActor:
    """Validate the selected demo persona; this is not production authentication."""
    validated_role = next((candidate for candidate in ROLE_ACTORS if candidate == role), None)
    if validated_role is None or ROLE_ACTORS[validated_role] != actor:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Select a valid CareFlow demonstration role.",
        )
    return DemoActor(actor=ROLE_ACTORS[validated_role], role=validated_role)


def require_roles(*allowed_roles: DemoRole):
    """Create a dependency that restricts an action to named demo roles."""

    def authorize(actor: Annotated[DemoActor, Depends(get_demo_actor)]) -> DemoActor:
        if actor.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your demonstration role cannot perform this action.",
            )
        return actor

    return authorize
