"""API schemas for synthetic operational alerts."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.workflow import StrictSchema


class AlertResolution(StrictSchema):
    resolution_notes: str = Field(min_length=3, max_length=1000)

    @field_validator("resolution_notes")
    @classmethod
    def require_nonblank_resolution_notes(cls, value: str) -> str:
        if len(value.strip()) < 3:
            raise ValueError("Provide at least three non-space characters.")
        return value


class AlertResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    severity: str
    status: str
    title: str
    description: str
    category: str
    related_bed_id: str | None
    related_bed_code: str | None
    related_case_id: str | None
    related_work_order_id: str | None
    acknowledged_by: str | None
    acknowledged_at: datetime | None
    resolved_by: str | None
    resolved_at: datetime | None
    resolution_notes: str | None
    created_at: datetime
    updated_at: datetime
