"""Hospital-scoped ward and bed administration endpoints."""

from datetime import UTC, datetime
from typing import Annotated
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth import DemoActor, require_roles
from app.db.base import get_db
from app.db.models import (
    AuditLog,
    Bed,
    Ward,
    WardType,
    WorkflowCase,
)
from app.services.workflow import get_policy_version

router = APIRouter()
DbSession = Annotated[Session, Depends(get_db)]
AdminActor = Annotated[DemoActor, Depends(require_roles("OPERATIONS_ADMIN"))]
CurrentActor = Annotated[
    DemoActor,
    Depends(
        require_roles(
            "OPERATIONS_ADMIN",
            "BED_COORDINATOR",
            "HOUSEKEEPING_SUPERVISOR",
            "INSPECTOR",
            "AUDITOR",
        )
    ),
]


class StrictInput(BaseModel):
    model_config = ConfigDict(extra="forbid")


class WardTypeCreate(StrictInput):
    code: str = Field(min_length=2, max_length=32, pattern=r"^[A-Z0-9_]+$")
    name: str = Field(min_length=2, max_length=80)


class WardTypeUpdate(StrictInput):
    name: str | None = Field(default=None, min_length=2, max_length=80)
    active: bool | None = None


class WardCreate(StrictInput):
    code: str = Field(min_length=2, max_length=32, pattern=r"^[A-Z0-9-]+$")
    name: str = Field(min_length=2, max_length=120)
    ward_type: str = Field(min_length=2, max_length=32)
    floor: str = Field(min_length=1, max_length=32)
    department: str = Field(min_length=2, max_length=80)
    building: str = Field(default="", max_length=80)
    restrictions: list[str] = Field(default_factory=list, max_length=20)
    bed_code_prefix: str = Field(
        default="BED", min_length=2, max_length=24, pattern=r"^[A-Z0-9-]+$"
    )
    bed_number_width: int = Field(default=3, ge=1, le=8)


class WardUpdate(StrictInput):
    name: str | None = Field(default=None, min_length=2, max_length=120)
    ward_type: str | None = Field(default=None, min_length=2, max_length=32)
    floor: str | None = Field(default=None, min_length=1, max_length=32)
    department: str | None = Field(default=None, min_length=2, max_length=80)
    building: str | None = Field(default=None, max_length=80)
    restrictions: list[str] | None = Field(default=None, max_length=20)
    bed_code_prefix: str | None = Field(
        default=None, min_length=2, max_length=24, pattern=r"^[A-Z0-9-]+$"
    )
    bed_number_width: int | None = Field(default=None, ge=1, le=8)
    active: bool | None = None


class BedCreate(StrictInput):
    ward_id: str = Field(min_length=1, max_length=36)
    room_number: str = Field(min_length=1, max_length=32)


class BedUpdate(StrictInput):
    ward_id: str | None = Field(default=None, min_length=1, max_length=36)
    room_number: str | None = Field(default=None, min_length=1, max_length=32)


def _validate_ward_type(db: Session, code: str) -> None:
    ward_type = db.scalar(
        select(WardType).where(WardType.code == code.upper(), WardType.active.is_(True))
    )
    if ward_type is None:
        raise HTTPException(status_code=422, detail="Choose an active ward type.")


def _write_audit(
    db: Session,
    actor: DemoActor,
    action: str,
    details: dict,
    *,
    from_state: str | None = None,
    to_state: str | None = None,
) -> None:
    db.add(
        AuditLog(
            case_id=None,
            correlation_id=str(uuid4()),
            actor=actor.actor,
            actor_role=actor.role,
            action=action,
            from_state=from_state,
            to_state=to_state,
            policy_version=get_policy_version(),
            details=details,
            occurred_at=datetime.now(UTC),
        )
    )


def _bed_admin_result(bed: Bed) -> dict:
    return {
        "id": bed.id,
        "bed_code": bed.bed_code,
        "ward_id": bed.ward_id,
        "ward_code": bed.ward_code,
        "ward_name": bed.ward_name,
        "ward_type": bed.ward_type,
        "room_number": bed.room_number,
        "active": bed.active,
    }


@router.get("/ward-types", tags=["wards"])
def list_ward_types(
    actor: CurrentActor,
    db: DbSession,
    include_inactive: bool = False,
) -> list[dict]:
    if include_inactive and actor.role != "OPERATIONS_ADMIN":
        raise HTTPException(
            status_code=403,
            detail="Only Operations Admin can view inactive ward types.",
        )
    statement = select(WardType).order_by(WardType.name)
    if not include_inactive:
        statement = statement.where(WardType.active.is_(True))
    return [
        {"id": item.id, "code": item.code, "name": item.name, "active": item.active}
        for item in db.scalars(statement)
    ]


@router.post("/ward-types", status_code=status.HTTP_201_CREATED, tags=["wards"])
def create_ward_type(body: WardTypeCreate, db: DbSession, actor: AdminActor) -> dict:
    code = body.code.upper()
    existing = db.scalar(select(WardType).where(WardType.code == code))
    if existing is not None:
        raise HTTPException(status_code=409, detail="That ward type code already exists.")
    item = WardType(id=str(uuid4()), code=code, name=body.name.strip(), active=True)
    db.add(item)
    db.flush()
    _write_audit(db, actor, "WARD_TYPE_CREATED", {"ward_type_id": item.id, "code": code})
    db.commit()
    return {"id": item.id, "code": item.code, "name": item.name, "active": item.active}


@router.patch("/ward-types/{ward_type_id}", tags=["wards"])
def update_ward_type(
    ward_type_id: str, body: WardTypeUpdate, db: DbSession, actor: AdminActor
) -> dict:
    item = db.get(WardType, ward_type_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Ward type not found.")
    changes = body.model_dump(exclude_unset=True)
    if changes.get("active") is False:
        used = db.scalar(
            select(func.count(Ward.id)).where(
                Ward.ward_type == item.code,
                Ward.active.is_(True),
            )
        )
        if used:
            raise HTTPException(
                status_code=409, detail="Move or deactivate wards using this type first."
            )
    for key, value in changes.items():
        setattr(item, key, value.strip() if key == "name" and value else value)
    _write_audit(db, actor, "WARD_TYPE_UPDATED", {"ward_type_id": item.id, "changes": changes})
    db.commit()
    return {"id": item.id, "code": item.code, "name": item.name, "active": item.active}


@router.post("/wards", status_code=status.HTTP_201_CREATED, tags=["wards"])
def create_ward(body: WardCreate, db: DbSession, actor: AdminActor) -> dict:
    code = body.code.upper()
    if db.scalar(select(Ward).where(Ward.code == code)) is not None:
        raise HTTPException(status_code=409, detail="That ward code already exists.")
    _validate_ward_type(db, body.ward_type)
    ward = Ward(
        id=str(uuid4()),
        code=code,
        name=body.name.strip(),
        ward_type=body.ward_type.upper(),
        floor=body.floor.strip(),
        department=body.department.strip(),
        building=body.building.strip(),
        restrictions=body.restrictions,
        bed_code_prefix=body.bed_code_prefix.upper(),
        next_bed_number=1,
        bed_number_width=body.bed_number_width,
        active=True,
    )
    db.add(ward)
    db.flush()
    _write_audit(db, actor, "WARD_CREATED", {"ward_id": ward.id, "code": code})
    db.commit()
    return _ward_result(db, ward)


def _ward_result(db: Session, ward: Ward) -> dict:
    total = (
        db.scalar(select(func.count(Bed.id)).where(Bed.ward_id == ward.id, Bed.active.is_(True)))
        or 0
    )
    occupied = (
        db.scalar(
            select(func.count(Bed.id)).where(
                Bed.ward_id == ward.id,
                Bed.active.is_(True),
                Bed.occupancy_state == "OCCUPIED",
            )
        )
        or 0
    )
    unavailable = (
        db.scalar(
            select(func.count(Bed.id)).where(
                Bed.ward_id == ward.id,
                Bed.active.is_(True),
                (Bed.restriction_status != "NONE") | (Bed.occupancy_state == "RESERVED"),
            )
        )
        or 0
    )
    return {
        "id": ward.id,
        "code": ward.code,
        "name": ward.name,
        "ward_type": ward.ward_type,
        "floor": ward.floor,
        "department": ward.department,
        "building": ward.building,
        "restrictions": ward.restrictions,
        "bed_code_prefix": ward.bed_code_prefix,
        "bed_number_width": ward.bed_number_width,
        "active": ward.active,
        "total_beds": total,
        "occupied_beds": occupied,
        "vacant_beds": db.scalar(
            select(func.count(Bed.id)).where(
                Bed.ward_id == ward.id,
                Bed.active.is_(True),
                Bed.occupancy_state == "VACANT",
                Bed.restriction_status == "NONE",
            )
        )
        or 0,
        "unavailable_beds": unavailable,
        "ready_beds": db.scalar(
            select(func.count(Bed.id)).where(
                Bed.ward_id == ward.id,
                Bed.active.is_(True),
                Bed.readiness_status == "READY",
            )
        )
        or 0,
    }


@router.patch("/wards/{ward_id}", tags=["wards"])
def update_ward(ward_id: str, body: WardUpdate, db: DbSession, actor: AdminActor) -> dict:
    ward = db.get(Ward, ward_id)
    if ward is None:
        raise HTTPException(status_code=404, detail="Ward not found.")
    changes = body.model_dump(exclude_unset=True)
    if changes.get("ward_type"):
        _validate_ward_type(db, changes["ward_type"])
        changes["ward_type"] = changes["ward_type"].upper()
    if changes.get("active") is False:
        bed_count = db.scalar(
            select(func.count(Bed.id)).where(Bed.ward_id == ward.id, Bed.active.is_(True))
        )
        if bed_count:
            raise HTTPException(
                status_code=409, detail="Transfer or deactivate this ward's beds first."
            )
    for key, value in changes.items():
        if isinstance(value, str):
            value = value.strip()
        setattr(ward, key, value)
    if "name" in changes or "ward_type" in changes:
        for bed in db.scalars(select(Bed).where(Bed.ward_id == ward.id)):
            bed.ward_name = ward.name
            bed.ward_type = ward.ward_type
    _write_audit(db, actor, "WARD_UPDATED", {"ward_id": ward.id, "changes": changes})
    db.commit()
    return _ward_result(db, ward)


@router.post("/beds", status_code=status.HTTP_201_CREATED, tags=["beds"])
def create_bed(body: BedCreate, db: DbSession, actor: AdminActor) -> dict:
    ward = db.scalar(
        select(Ward).where(Ward.id == body.ward_id, Ward.active.is_(True)).with_for_update()
    )
    if ward is None:
        raise HTTPException(status_code=422, detail="Choose an active ward in this hospital.")
    number = ward.next_bed_number
    bed_code = f"{ward.bed_code_prefix}-{ward.code}-{number:0{ward.bed_number_width}d}"
    if len(bed_code) > 32:
        raise HTTPException(
            status_code=422,
            detail="The ward code and bed prefix are too long for the configured bed ID limit.",
        )
    if db.scalar(select(Bed.id).where(Bed.bed_code == bed_code)) is not None:
        raise HTTPException(
            status_code=409,
            detail=(
                f"Generated bed ID {bed_code} already exists. "
                "Update the ward numbering sequence."
            ),
        )
    bed = Bed(
        id=str(uuid4()),
        bed_code=bed_code,
        ward_id=ward.id,
        ward_code=ward.code,
        ward_name=ward.name,
        ward_type=ward.ward_type,
        room_number=body.room_number.strip(),
        occupancy_state="VACANT",
        vacancy_confirmed=False,
        restriction_status="NONE",
        cleaning_status="NOT_STARTED",
        inspection_status="NOT_STARTED",
        readiness_status="NOT_READY",
        authoritative_readiness_status="NOT_READY",
        active=True,
    )
    ward.next_bed_number += 1
    db.add(bed)
    _write_audit(
        db, actor, "BED_CREATED", {"bed_id": bed.id, "bed_code": bed_code, "ward_id": ward.id}
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="The generated bed ID conflicts with an existing bed."
        ) from exc
    return _bed_admin_result(bed)


@router.patch("/beds/{bed_id}", tags=["beds"])
def update_bed(bed_id: str, body: BedUpdate, db: DbSession, actor: AdminActor) -> dict:
    bed = db.get(Bed, bed_id)
    if bed is None or not bed.active:
        raise HTTPException(status_code=404, detail="Active bed not found.")
    changes = body.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=422, detail="Provide a room number or destination ward.")
    if "ward_id" in changes:
        destination = db.scalar(
            select(Ward).where(Ward.id == changes["ward_id"], Ward.active.is_(True))
        )
        if destination is None:
            raise HTTPException(status_code=422, detail="Choose an active ward in this hospital.")
        if destination.id != bed.ward_id:
            active_case = db.scalar(
                select(WorkflowCase.id).where(
                    WorkflowCase.bed_code == bed.bed_code,
                    WorkflowCase.current_state.not_in(("VERIFIED", "FAILED", "RESOLVED")),
                )
            )
            if active_case:
                raise HTTPException(
                    status_code=409, detail="A bed with an active workflow cannot be transferred."
                )
            previous_ward_id = bed.ward_id
            bed.ward_id = destination.id
            bed.ward_code = destination.code
            bed.ward_name = destination.name
            bed.ward_type = destination.ward_type
            _write_audit(
                db,
                actor,
                "BED_TRANSFERRED",
                {
                    "bed_id": bed.id,
                    "bed_code": bed.bed_code,
                    "from_ward_id": previous_ward_id,
                    "to_ward_id": destination.id,
                },
                from_state=previous_ward_id,
                to_state=destination.id,
            )
        changes.pop("ward_id")
    if "room_number" in changes:
        bed.room_number = changes["room_number"].strip()
    if changes:
        _write_audit(db, actor, "BED_DETAILS_UPDATED", {"bed_id": bed.id, "changes": changes})
    db.commit()
    return _bed_admin_result(bed)


@router.post("/beds/{bed_id}/deactivate", tags=["beds"])
def deactivate_bed(bed_id: str, db: DbSession, actor: AdminActor) -> dict:
    bed = db.get(Bed, bed_id)
    if bed is None:
        raise HTTPException(status_code=404, detail="Bed not found.")
    if not bed.active:
        raise HTTPException(status_code=409, detail="Bed is already inactive.")
    active_case = db.scalar(
        select(WorkflowCase.id).where(
            WorkflowCase.bed_code == bed.bed_code,
            WorkflowCase.current_state.not_in(("VERIFIED", "FAILED", "RESOLVED")),
        )
    )
    if active_case:
        raise HTTPException(
            status_code=409, detail="Resolve the active workflow before deactivating this bed."
        )
    bed.active = False
    _write_audit(db, actor, "BED_DEACTIVATED", {"bed_id": bed.id, "bed_code": bed.bed_code})
    db.commit()
    return _bed_admin_result(bed)


@router.get("/admin/beds/inactive", tags=["beds"])
def list_inactive_beds(db: DbSession, actor: AdminActor) -> list[dict]:
    beds = db.scalars(select(Bed).where(Bed.active.is_(False)).order_by(Bed.bed_code))
    return [_bed_admin_result(bed) for bed in beds]
