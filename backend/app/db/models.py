"""Persistent records for the synthetic HealthFlow demonstration."""

from contextlib import contextmanager
from contextvars import ContextVar, Token
from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Integer,
    String,
    Text,
    UniqueConstraint,
    event,
    func,
    text,
)
from sqlalchemy.orm import Mapped, Session, mapped_column, with_loader_criteria

from app.db.base import Base

DEFAULT_HOSPITAL_ID = "hospital-default"
_current_hospital_id: ContextVar[str | None] = ContextVar("current_hospital_id", default=None)


def get_current_hospital_id() -> str | None:
    return _current_hospital_id.get()


def set_current_hospital_id(hospital_id: str | None) -> Token[str | None]:
    return _current_hospital_id.set(hospital_id)


def reset_current_hospital_id(token: Token[str | None]) -> None:
    _current_hospital_id.reset(token)


@contextmanager
def tenant_scope(hospital_id: str):
    token = set_current_hospital_id(hospital_id)
    try:
        yield hospital_id
    finally:
        reset_current_hospital_id(token)


class Hospital(Base):
    __tablename__ = "hospitals"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    email: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(120))
    password_hash: Mapped[str | None] = mapped_column(String(255))
    external_subject: Mapped[str | None] = mapped_column(String(128), unique=True, index=True)
    auth_provider: Mapped[str] = mapped_column(
        String(24), default="local", server_default="local"
    )
    default_hospital_id: Mapped[str | None] = mapped_column(ForeignKey("hospitals.id"))
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class HospitalMembership(Base):
    __tablename__ = "hospital_memberships"
    __table_args__ = (
        UniqueConstraint("user_id", "hospital_id", name="uq_hospital_memberships_user_hospital"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    hospital_id: Mapped[str] = mapped_column(
        ForeignKey("hospitals.id", ondelete="CASCADE"), index=True
    )
    role: Mapped[str] = mapped_column(String(64))
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class TenantOwned:
    hospital_id: Mapped[str] = mapped_column(
        ForeignKey("hospitals.id", name="fk_hospital_id"),
        default=DEFAULT_HOSPITAL_ID,
        server_default=DEFAULT_HOSPITAL_ID,
        index=True,
    )


class WardType(Base, TenantOwned):
    __tablename__ = "ward_types"
    __table_args__ = (UniqueConstraint("hospital_id", "code", name="uq_ward_types_hospital_code"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    code: Mapped[str] = mapped_column(String(32), index=True)
    name: Mapped[str] = mapped_column(String(80))
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))


class Ward(Base, TenantOwned):
    __tablename__ = "wards"
    __table_args__ = (UniqueConstraint("hospital_id", "code", name="uq_wards_hospital_code"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    code: Mapped[str] = mapped_column(String(32), index=True)
    name: Mapped[str] = mapped_column(String(120))
    ward_type: Mapped[str] = mapped_column(String(32), index=True)
    floor: Mapped[str] = mapped_column(String(32))
    department: Mapped[str] = mapped_column(String(80))
    building: Mapped[str] = mapped_column(String(80), default="", server_default="")
    restrictions: Mapped[list[str]] = mapped_column(JSON, default=list, server_default=text("'[]'"))
    bed_code_prefix: Mapped[str] = mapped_column(String(24), default="BED", server_default="BED")
    next_bed_number: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    bed_number_width: Mapped[int] = mapped_column(Integer, default=3, server_default="3")
    active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Bed(Base, TenantOwned):
    __tablename__ = "beds"
    __table_args__ = (
        UniqueConstraint("hospital_id", "bed_code", name="uq_beds_hospital_bed_code"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    bed_code: Mapped[str] = mapped_column(String(32), index=True)
    ward_id: Mapped[str] = mapped_column(ForeignKey("wards.id"), index=True)
    ward_code: Mapped[str] = mapped_column(String(32), index=True)
    ward_name: Mapped[str] = mapped_column(String(120))
    ward_type: Mapped[str] = mapped_column(String(32), default="GENERAL", index=True)
    room_number: Mapped[str] = mapped_column(String(32))
    active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), index=True
    )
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


class WorkflowCase(Base, TenantOwned):
    __tablename__ = "workflow_cases"
    __table_args__ = (
        UniqueConstraint("hospital_id", "case_number", name="uq_workflow_cases_hospital_number"),
        UniqueConstraint("hospital_id", "event_id", name="uq_workflow_cases_hospital_event"),
        ForeignKeyConstraint(
            ["hospital_id", "bed_code"],
            ["beds.hospital_id", "beds.bed_code"],
            name="fk_workflow_cases_hospital_bed",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    case_number: Mapped[str] = mapped_column(String(40), index=True)
    event_id: Mapped[str] = mapped_column(String(128), index=True)
    correlation_id: Mapped[str] = mapped_column(String(36), index=True)
    bed_code: Mapped[str] = mapped_column(String(32), index=True)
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


class WorkflowEvent(Base, TenantOwned):
    __tablename__ = "workflow_events"

    hospital_id: Mapped[str] = mapped_column(
        ForeignKey("hospitals.id", name="fk_hospital_id"),
        default=DEFAULT_HOSPITAL_ID,
        server_default=DEFAULT_HOSPITAL_ID,
        primary_key=True,
        index=True,
    )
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


class WorkOrder(Base, TenantOwned):
    __tablename__ = "work_orders"
    __table_args__ = (
        UniqueConstraint("hospital_id", "work_order_code", name="uq_work_orders_hospital_code"),
        UniqueConstraint("hospital_id", "idempotency_key", name="uq_work_orders_hospital_idem"),
        ForeignKeyConstraint(
            ["hospital_id", "bed_code"],
            ["beds.hospital_id", "beds.bed_code"],
            name="fk_work_orders_hospital_bed",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    work_order_code: Mapped[str] = mapped_column(String(48), index=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("workflow_cases.id"), unique=True, index=True)
    bed_code: Mapped[str] = mapped_column(String(32), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), index=True)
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


class HousekeepingAssignment(Base, TenantOwned):
    __tablename__ = "housekeeping_assignments"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    work_order_id: Mapped[str] = mapped_column(
        ForeignKey("work_orders.id", ondelete="CASCADE"), index=True
    )
    staff_id: Mapped[str] = mapped_column(String(64))
    staff_name: Mapped[str] = mapped_column(String(120))
    role: Mapped[str] = mapped_column(String(64))
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Inspection(Base, TenantOwned):
    __tablename__ = "inspections"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("workflow_cases.id"), index=True)
    work_order_id: Mapped[str] = mapped_column(ForeignKey("work_orders.id"), index=True)
    inspector_id: Mapped[str] = mapped_column(String(128))
    checklist_passed: Mapped[bool] = mapped_column(Boolean)
    evidence_notes: Mapped[str] = mapped_column(Text)
    inspected_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Approval(Base, TenantOwned):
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


class AuditLog(Base, TenantOwned):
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


class AgentExecution(Base, TenantOwned):
    __tablename__ = "agent_executions"
    __table_args__ = (
        UniqueConstraint("hospital_id", "thread_id", name="uq_agent_executions_hospital_thread"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    thread_id: Mapped[str] = mapped_column(String(36), index=True)
    operation: Mapped[str] = mapped_column(String(48), index=True)
    status: Mapped[str] = mapped_column(String(24), index=True)
    actor: Mapped[str] = mapped_column(String(128))
    actor_role: Mapped[str] = mapped_column(String(64))
    case_id: Mapped[str | None] = mapped_column(ForeignKey("workflow_cases.id"), index=True)
    bed_code: Mapped[str | None] = mapped_column(String(32), index=True)
    work_order_id: Mapped[str | None] = mapped_column(ForeignKey("work_orders.id"), index=True)
    current_node: Mapped[str | None] = mapped_column(String(64))
    completed_nodes: Mapped[list[str]] = mapped_column(JSON, default=list)
    decisions: Mapped[list[dict[str, Any]]] = mapped_column(JSON, default=list)
    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class DemoScenarioExecution(Base, TenantOwned):
    __tablename__ = "demo_scenario_executions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    scenario_key: Mapped[str] = mapped_column(String(80), index=True)
    module: Mapped[str] = mapped_column(String(64))
    title: Mapped[str] = mapped_column(String(160))
    outcome: Mapped[str] = mapped_column(String(24), index=True)
    actor: Mapped[str] = mapped_column(String(128))
    actor_role: Mapped[str] = mapped_column(String(64))
    expected_result: Mapped[str] = mapped_column(Text)
    actual_result: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    bed_code: Mapped[str | None] = mapped_column(String(32), index=True)
    case_id: Mapped[str | None] = mapped_column(ForeignKey("workflow_cases.id"), index=True)
    work_order_id: Mapped[str | None] = mapped_column(ForeignKey("work_orders.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Alert(Base, TenantOwned):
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


class SystemControl(Base, TenantOwned):
    __tablename__ = "system_controls"
    __table_args__ = (
        UniqueConstraint("hospital_id", name="uq_system_controls_hospital_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    kill_switch_enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    queue_paused: Mapped[bool] = mapped_column(Boolean, default=False)
    updated_by: Mapped[str | None] = mapped_column(String(128))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


_TENANT_MODELS = (
    WardType,
    Ward,
    Bed,
    WorkflowCase,
    WorkflowEvent,
    WorkOrder,
    HousekeepingAssignment,
    Inspection,
    Approval,
    AuditLog,
    AgentExecution,
    DemoScenarioExecution,
    Alert,
    SystemControl,
)


@event.listens_for(Session, "do_orm_execute")
def _scope_reads_to_current_hospital(execute_state) -> None:
    if execute_state.is_select:
        active_hospital_id = _current_hospital_id.get() or DEFAULT_HOSPITAL_ID
        for model in _TENANT_MODELS:
            execute_state.statement = execute_state.statement.options(
                with_loader_criteria(
                    model,
                    lambda entity, hid=active_hospital_id: entity.hospital_id == hid,
                    include_aliases=True,
                )
            )


@event.listens_for(Session, "before_flush")
def _enforce_current_hospital_writes(session: Session, _flush_context, _instances) -> None:
    active_hospital_id = _current_hospital_id.get() or DEFAULT_HOSPITAL_ID
    for instance in session.new.union(session.dirty):
        if isinstance(instance, _TENANT_MODELS):
            if instance.hospital_id is None:
                instance.hospital_id = active_hospital_id
            elif instance.hospital_id != active_hospital_id:
                raise ValueError("This application session cannot write outside its hospital.")
