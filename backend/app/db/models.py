"""Persistent records for the synthetic HealthFlow demonstration."""

from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Ward(Base):
    __tablename__ = "wards"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    ward_type: Mapped[str] = mapped_column(String(32), index=True)
    floor: Mapped[str] = mapped_column(String(32))
    department: Mapped[str] = mapped_column(String(80))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Bed(Base):
    __tablename__ = "beds"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    bed_code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    ward_id: Mapped[str] = mapped_column(ForeignKey("wards.id"), index=True)
    ward_code: Mapped[str] = mapped_column(String(32), index=True)
    ward_name: Mapped[str] = mapped_column(String(120))
    ward_type: Mapped[str] = mapped_column(String(32), default="GENERAL", index=True)
    room_number: Mapped[str] = mapped_column(String(32))
    occupancy_state: Mapped[str] = mapped_column(String(32), default="VACANT")
    vacancy_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    vacancy_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    restriction_status: Mapped[str] = mapped_column(String(48), default="NONE")
    restriction_reason: Mapped[str | None] = mapped_column(Text)
    cleaning_status: Mapped[str] = mapped_column(String(32), default="NOT_STARTED")
    inspection_status: Mapped[str] = mapped_column(String(32), default="NOT_STARTED")
    readiness_status: Mapped[str] = mapped_column(String(32), default="NOT_READY")
    authoritative_readiness_status: Mapped[str] = mapped_column(String(32), default="NOT_READY")
    last_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class WorkflowCase(Base):
    __tablename__ = "workflow_cases"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    case_number: Mapped[str] = mapped_column(String(40), unique=True)
    event_id: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    correlation_id: Mapped[str] = mapped_column(String(36), index=True)
    bed_code: Mapped[str] = mapped_column(ForeignKey("beds.bed_code"), index=True)
    current_state: Mapped[str] = mapped_column(String(32), index=True)
    policy_version: Mapped[str] = mapped_column(String(64))
    exception_type: Mapped[str | None] = mapped_column(String(64))
    exception_reason: Mapped[str | None] = mapped_column(Text)
    source_facts: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    agent_recommendations: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class WorkflowEvent(Base):
    __tablename__ = "workflow_events"

    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    case_id: Mapped[str | None] = mapped_column(ForeignKey("workflow_cases.id"), index=True)
    source: Mapped[str] = mapped_column(String(64))
    event_type: Mapped[str] = mapped_column(String(64), index=True)
    entity_id: Mapped[str] = mapped_column(String(128), index=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    schema_version: Mapped[str] = mapped_column(String(16))
    correlation_id: Mapped[str] = mapped_column(String(36), index=True)
    payload: Mapped[dict[str, Any]] = mapped_column(JSON)
    processing_status: Mapped[str] = mapped_column(String(32))
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class WorkOrder(Base):
    __tablename__ = "work_orders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    work_order_code: Mapped[str] = mapped_column(String(48), unique=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("workflow_cases.id"), unique=True, index=True)
    bed_code: Mapped[str] = mapped_column(ForeignKey("beds.bed_code"), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), unique=True)
    cleaning_category: Mapped[str] = mapped_column(String(48), default="STANDARD_TERMINAL")
    status: Mapped[str] = mapped_column(String(32), default="PENDING", index=True)
    sla_due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    sla_status: Mapped[str] = mapped_column(String(24), default="ON_TRACK")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Inspection(Base):
    __tablename__ = "inspections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("workflow_cases.id"), index=True)
    work_order_id: Mapped[str] = mapped_column(ForeignKey("work_orders.id"), unique=True)
    inspector_id: Mapped[str] = mapped_column(String(128))
    checklist_passed: Mapped[bool] = mapped_column(Boolean)
    evidence_notes: Mapped[str] = mapped_column(Text)
    inspected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Approval(Base):
    __tablename__ = "approvals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("workflow_cases.id"), index=True)
    inspection_id: Mapped[str] = mapped_column(ForeignKey("inspections.id"), unique=True)
    action_scope: Mapped[str] = mapped_column(String(64), default="MARK_BED_READY")
    status: Mapped[str] = mapped_column(String(32), default="PENDING", index=True)
    approver_id: Mapped[str | None] = mapped_column(String(128))
    approver_role: Mapped[str | None] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[str | None] = mapped_column(ForeignKey("workflow_cases.id"), index=True)
    correlation_id: Mapped[str] = mapped_column(String(36), index=True)
    actor: Mapped[str] = mapped_column(String(128))
    actor_role: Mapped[str] = mapped_column(String(64))
    action: Mapped[str] = mapped_column(String(128), index=True)
    from_state: Mapped[str | None] = mapped_column(String(32))
    to_state: Mapped[str | None] = mapped_column(String(32))
    policy_version: Mapped[str] = mapped_column(String(64))
    details: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    severity: Mapped[str] = mapped_column(String(16), index=True)
    status: Mapped[str] = mapped_column(String(24), default="NEW", index=True)
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(64), index=True)
    related_bed_id: Mapped[str | None] = mapped_column(String(36))
    related_bed_code: Mapped[str | None] = mapped_column(String(32), index=True)
    related_case_id: Mapped[str | None] = mapped_column(String(36))
    related_work_order_id: Mapped[str | None] = mapped_column(String(36))
    acknowledged_by: Mapped[str | None] = mapped_column(String(128))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by: Mapped[str | None] = mapped_column(String(128))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolution_notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class SystemControl(Base):
    __tablename__ = "system_controls"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    kill_switch_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    queue_paused: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_by: Mapped[str | None] = mapped_column(String(128))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
