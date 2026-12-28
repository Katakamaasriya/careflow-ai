"""API schemas for the HealthFlow demonstration workflow."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class StrictSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EventPayload(StrictSchema):
    discharge_confirmed: bool | None = None
    physical_vacancy_confirmed: bool | None = None
    cleaning_category: Literal[
        "STANDARD_TERMINAL",
        "ISOLATION_DEEP_CLEAN",
        "STAT_TURNOVER",
    ] = "STANDARD_TERMINAL"


class EventEnvelope(StrictSchema):
    event_id: str = Field(min_length=1, max_length=128)
    source: Literal["mock_ehr", "mock_bed_mgmt"]
    event_type: Literal[
        "PATIENT_DISCHARGE_CONFIRMED",
        "PHYSICAL_VACANCY_CONFIRMED",
        "CLINICAL_REQUEST_ROUTED",
    ]
    entity_id: str = Field(pattern=r"^[A-Z0-9]+(?:-[A-Z0-9]+)+$", max_length=32)
    occurred_at: datetime
    schema_version: Literal["1.0"]
    correlation_id: str = Field(min_length=1, max_length=36)
    payload: EventPayload


class EventResult(BaseModel):
    duplicate: bool
    case_id: str | None
    case_number: str | None
    current_state: str | None
    exception_type: str | None
    exception_reason: str | None
    work_order_id: str | None


class WorkOrderStatusUpdate(StrictSchema):
    status: Literal["IN_PROGRESS", "COMPLETED"]


class WorkOrderCreate(StrictSchema):
    bed_id: str = Field(min_length=1, max_length=36)
    cleaning_category: Literal[
        "STANDARD_TERMINAL",
        "ISOLATION_DEEP_CLEAN",
        "STAT_TURNOVER",
    ] = "STANDARD_TERMINAL"
    idempotency_key: str = Field(min_length=8, max_length=100)


class WorkOrderAssignmentCreate(StrictSchema):
    staff_id: str = Field(min_length=1, max_length=64)
    staff_name: str = Field(min_length=2, max_length=120)


class ExceptionResolution(StrictSchema):
    resolution_notes: str = Field(min_length=3, max_length=1000)

    @field_validator("resolution_notes")
    @classmethod
    def require_nonblank_resolution_notes(cls, value: str) -> str:
        if len(value.strip()) < 3:
            raise ValueError("Provide at least three non-space characters.")
        return value


class RestrictionUpdate(StrictSchema):
    restriction_status: Literal["NONE", "ISOLATION", "MAINTENANCE", "CLINICAL_HOLD"]
    restriction_reason: str | None = Field(default=None, max_length=1000)


class OccupancyUpdate(StrictSchema):
    occupancy_state: Literal["OCCUPIED", "VACANT", "RESERVED"]
    vacancy_confirmed: bool = False


class InspectionCreate(StrictSchema):
    work_order_id: str = Field(min_length=1)
    checklist_passed: bool
    evidence_notes: str = Field(min_length=3, max_length=2000)


class InspectionResult(BaseModel):
    id: str
    case_id: str
    work_order_id: str
    inspector_id: str
    checklist_passed: bool
    evidence_notes: str
    inspected_at: datetime


class CaseResult(BaseModel):
    id: str
    case_number: str
    bed_code: str
    ward_code: str = ""
    current_state: str
    current_agent: str | None = None
    requires_human_approval: bool
    exception_type: str | None
    exception_reason: str | None
    created_at: datetime
    updated_at: datetime


class WorkOrderResult(BaseModel):
    id: str
    work_order_code: str
    case_id: str
    case_number: str
    bed_id: str
    bed_code: str
    ward_code: str
    external_work_order_id: str | None = None
    cleaning_category: str
    status: str
    sla_due_at: datetime
    sla_status: str
    assigned_staff: list[dict[str, Any]] = Field(default_factory=list)
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class BedResult(BaseModel):
    id: str
    bed_code: str
    ward_id: str
    ward_code: str
    ward_name: str
    ward_type: str = "GENERAL"
    room_number: str
    active: bool = True
    occupancy_state: str
    vacancy_confirmed: bool
    vacancy_confirmed_at: datetime | None
    restriction_status: str
    restriction_reason: str | None
    cleaning_status: str
    inspection_status: str
    readiness_status: str
    last_verified_at: datetime | None
    active_encounter_id: str | None = None
    active_case_id: str | None = None
    created_at: datetime
    updated_at: datetime


class ApprovalResult(BaseModel):
    case_id: str
    current_state: str
    readiness_status: str
    verified: bool
    verification_message: str


class AgentExecutionResult(BaseModel):
    id: str
    operation: str
    status: str
    actor: str
    actor_role: str
    case_id: str | None
    bed_code: str | None
    work_order_id: str | None
    current_node: str | None
    completed_nodes: list[str]
    decisions: list[dict[str, str]]
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None
    updated_at: datetime
