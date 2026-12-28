"""Authentication, JWT/OIDC verification, and hospital-scoped RBAC."""

from collections.abc import Generator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Literal
from uuid import uuid4

import jwt
from fastapi import Depends, Header, HTTPException, status
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import get_db, set_tenant_strict
from app.db.models import (
    DEFAULT_HOSPITAL_ID,
    Hospital,
    HospitalMembership,
    User,
    reset_current_hospital_id,
    set_current_hospital_id,
)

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

_password_hash = PasswordHash.recommended()
_jwks_clients: dict[str, jwt.PyJWKClient] = {}


@dataclass(frozen=True)
class DemoActor:
    actor: str
    role: DemoRole
    user_id: str | None = None
    hospital_id: str = DEFAULT_HOSPITAL_ID
    auth_method: str = "demo"


def hash_password(password: str) -> str:
    return _password_hash.hash(password)


def verify_password(password: str, password_hash: str | None) -> bool:
    if not password_hash:
        return False
    return _password_hash.verify(password, password_hash)


def _local_signing_key() -> str:
    settings = get_settings()
    if settings.jwt_secret:
        return settings.jwt_secret
    if settings.debug or settings.app_env == "test":
        return settings.demo_auth_secret
    raise HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="JWT signing key is not configured.",
    )


def create_access_token(user: User) -> tuple[str, datetime]:
    settings = get_settings()
    now = datetime.now(UTC)
    expires_at = now + timedelta(minutes=max(5, settings.jwt_ttl_minutes))
    payload = {
        "sub": user.id,
        "email": user.email,
        "name": user.display_name,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
        "jti": str(uuid4()),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
    }
    token = jwt.encode(payload, _local_signing_key(), algorithm=settings.jwt_algorithm)
    return token, expires_at


def _decode_local_jwt(token: str) -> dict:
    settings = get_settings()
    return jwt.decode(
        token,
        _local_signing_key(),
        algorithms=[settings.jwt_algorithm],
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
    )


def _decode_oidc_jwt(token: str) -> dict:
    settings = get_settings()
    jwks_url = settings.effective_jwks_url()
    if not (jwks_url and settings.oidc_issuer and settings.oidc_audience):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="OIDC authentication is not configured.",
        )
    client = _jwks_clients.get(jwks_url)
    if client is None:
        client = jwt.PyJWKClient(jwks_url)
        _jwks_clients[jwks_url] = client
    signing_key = client.get_signing_key_from_jwt(token)
    return jwt.decode(
        token,
        signing_key.key,
        algorithms=["RS256"],
        issuer=settings.oidc_issuer,
        audience=settings.oidc_audience,
    )


def _resolve_bearer_actor(
    db: Session,
    token: str,
    requested_hospital_id: str | None,
) -> DemoActor:
    settings = get_settings()
    try:
        if settings.auth_mode == "oidc":
            claims = _decode_oidc_jwt(token)
            subject = str(claims.get("oid") or claims.get("sub") or "")
            email = str(claims.get("preferred_username") or claims.get("email") or "").lower()
            user = db.scalar(
                select(User).where(
                    (User.external_subject == subject) | (User.email == email),
                    User.active.is_(True),
                )
            )
            auth_method = "oidc"
        else:
            claims = _decode_local_jwt(token)
            user_id = str(claims.get("sub") or "")
            user = db.scalar(select(User).where(User.id == user_id, User.active.is_(True)))
            auth_method = "local_jwt"
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Your session has expired. Sign in again.",
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        ) from exc

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="No active CareFlow user account matches this token.",
        )

    memberships = db.scalars(
        select(HospitalMembership)
        .join(Hospital, Hospital.id == HospitalMembership.hospital_id)
        .where(
            HospitalMembership.user_id == user.id,
            HospitalMembership.active.is_(True),
            Hospital.active.is_(True),
        )
        .order_by(HospitalMembership.created_at)
    ).all()
    if not memberships:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has no active hospital assignment.",
        )

    selected_hospital_id = requested_hospital_id or user.default_hospital_id or memberships[0].hospital_id
    membership = next(
        (m for m in memberships if m.hospital_id == selected_hospital_id),
        None,
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have access to the requested hospital.",
        )
    validated_role = next((candidate for candidate in ROLE_ACTORS if candidate == membership.role), None)
    if validated_role is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your hospital membership has an invalid role.",
        )
    return DemoActor(
        actor=user.email,
        role=validated_role,
        user_id=user.id,
        hospital_id=membership.hospital_id,
        auth_method=auth_method,
    )


def get_demo_actor(
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    requested_hospital_id: Annotated[str | None, Header(alias="X-Hospital-Id")] = None,
    actor: Annotated[str | None, Header(alias="X-Demo-Actor")] = None,
    role: Annotated[str | None, Header(alias="X-Demo-Role")] = None,
    db: Annotated[Session | None, Depends(get_db)] = None,
) -> Generator[DemoActor, None, None] | DemoActor:
    """Authenticate via Bearer JWT/OIDC token, or dev-only demo headers when enabled."""
    settings = get_settings()

    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
        if token and not token.startswith("local-demo-session:"):
            if db is None:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail="Authentication database session is unavailable.",
                )
            resolved = _resolve_bearer_actor(db, token, requested_hospital_id)
            token_ctx = set_current_hospital_id(resolved.hospital_id)
            set_tenant_strict(db, resolved.hospital_id)
            try:
                yield resolved
            finally:
                reset_current_hospital_id(token_ctx)
            return

    if not settings.demo_auth_enabled:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Local demonstration authentication is disabled.",
        )
    validated_role = next((candidate for candidate in ROLE_ACTORS if candidate == role), None)
    if validated_role is None or ROLE_ACTORS[validated_role] != actor:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sign in with a valid CareFlow account or demonstration role.",
        )
    resolved = DemoActor(
        actor=ROLE_ACTORS[validated_role],
        role=validated_role,
        hospital_id=DEFAULT_HOSPITAL_ID,
        auth_method="demo",
    )
    if db is None:
        return resolved
    token_ctx = set_current_hospital_id(resolved.hospital_id)
    set_tenant_strict(db, resolved.hospital_id)
    try:
        yield resolved
    finally:
        reset_current_hospital_id(token_ctx)


def require_roles(*allowed_roles: DemoRole):
    """Create a dependency that restricts an action to named roles."""

    def authorize(actor: Annotated[DemoActor, Depends(get_demo_actor)]) -> DemoActor:
        if actor.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Your role cannot perform this action.",
            )
        return actor

    return authorize
