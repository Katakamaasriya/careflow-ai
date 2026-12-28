"""LangGraph orchestration for the existing deterministic workflow services."""

import logging
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime
from threading import Lock
from typing import Protocol, TypedDict
from uuid import uuid4

from fastapi import HTTPException
from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.postgres import PostgresSaver
from langgraph.graph import END, START, StateGraph
from psycopg_pool import ConnectionPool
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.auth import DemoActor
from app.core.config import get_settings
from app.db.models import AgentExecution, Bed, WorkflowCase, WorkOrder
from app.schemas.workflow import EventEnvelope
from app.services.workflow import (
    approve_readiness,
    assign_housekeeping_staff,
    create_housekeeping_work_order,
    evaluate_event_resources,
    get_case_or_404,
    intake_event,
    record_inspection,
    record_invalid_event,
    update_work_order,
)

NODE_INTAKE = "intake_validation"
NODE_BED_RESOURCE = "bed_resource"
NODE_HOUSEKEEPING = "housekeeping"
NODE_SAFETY = "safety_verification"


class AgentProvider(Protocol):
    """Interface for future advisory providers; policy decisions stay in workflow services."""

    def recommendation(self, node: str, facts: Mapping[str, object]) -> str: ...


class DeterministicAgentProvider:
    def recommendation(self, node: str, facts: Mapping[str, object]) -> str:
        outcome = str(facts.get("outcome", "review"))
        recommendations = {
            NODE_INTAKE: "Validate the event schema and timestamp before processing.",
            NODE_BED_RESOURCE: "Check vacancy, restrictions, and automation controls.",
            NODE_HOUSEKEEPING: "Coordinate the authorized cleaning or corrective-cleaning step.",
            NODE_SAFETY: "Require inspection evidence and authoritative readiness verification.",
        }
        return f"{recommendations[node]} Result: {outcome}."


class AgentState(TypedDict, total=False):
    execution_id: str
    operation: str
    event_id: str | None
    case_id: str | None
    bed_id: str | None
    work_order_id: str | None
    route: str
    duplicate: bool
    outcome: str
    completed_nodes: list[str]
    decisions: list[dict[str, str]]
    error_message: str | None


def _record_node_start(db: Session, execution_id: str, node: str) -> None:
    execution = db.get(AgentExecution, execution_id)
    if execution is None:
        raise RuntimeError("The agent execution record is missing.")
    execution.current_node = node
    execution.status = "RUNNING"
    db.commit()


def _record_node_result(
    db: Session,
    execution_id: str,
    node: str,
    decision: str,
    completed_nodes: list[str],
    updates: AgentState,
) -> list[dict[str, str]]:
    execution = db.get(AgentExecution, execution_id)
    if execution is None:
        raise RuntimeError("The agent execution record is missing.")
    completed_nodes = [*completed_nodes, node]
    decisions = [
        *execution.decisions,
        {"node": node, "decision": decision, "timestamp": datetime.now(UTC).isoformat()},
    ]
    execution.current_node = None
    execution.completed_nodes = completed_nodes
    execution.decisions = decisions
    if updates.get("case_id"):
        execution.case_id = updates["case_id"]
    if updates.get("work_order_id"):
        execution.work_order_id = updates["work_order_id"]
    if execution.work_order_id:
        work_order = db.get(WorkOrder, execution.work_order_id)
        if work_order is not None:
            execution.bed_code = work_order.bed_code
            execution.case_id = work_order.case_id
    elif execution.case_id:
        case = get_case_or_404(db, execution.case_id)
        execution.bed_code = case.bed_code
    db.commit()
    return decisions


def _record_node_error(db: Session, execution_id: str, exc: Exception) -> None:
    db.rollback()
    execution = db.get(AgentExecution, execution_id)
    if execution is not None:
        execution.status = "FAILED"
        execution.error_message = (
            str(exc.detail)
            if isinstance(exc, HTTPException)
            else "Agent workflow execution failed."
        )
        execution.completed_at = datetime.now(UTC)
        db.commit()


def _run_node(
    db: Session,
    execution_id: str,
    node: str,
    state: AgentState,
    provider: AgentProvider,
    action: Callable[[], AgentState],
) -> AgentState:
    _record_node_start(db, execution_id, node)
    try:
        updates = action()
        outcome = str(updates.get("outcome", state.get("outcome", "completed")))
        decision = provider.recommendation(node, {"outcome": outcome})
        completed_nodes = state.get("completed_nodes", [])
        decisions = _record_node_result(
            db, execution_id, node, decision, completed_nodes, updates
        )
        return {
            **updates,
            "completed_nodes": [*completed_nodes, node],
            "decisions": decisions,
        }
    except Exception as exc:
        _record_node_error(db, execution_id, exc)
        raise


def _event_intake_node(
    db: Session,
    execution_id: str,
    event: EventEnvelope | None,
    validation_error: str | None,
    invalid_event_metadata: Mapping[str, str] | None,
    actor: DemoActor,
    provider: AgentProvider,
):
    def action() -> AgentState:
        if validation_error:
            record_invalid_event(
                db,
                dict(invalid_event_metadata or {}),
                actor,
                validation_error,
            )
            raise HTTPException(status_code=422, detail=validation_error)
        if event is None:
            raise RuntimeError("An event is required for intake validation.")
        case, duplicate, event_id = intake_event(db, event, actor)
        return {
            "event_id": event_id,
            "case_id": case.id,
            "duplicate": duplicate,
            "outcome": "duplicate ignored" if duplicate else "event accepted",
            "route": "end" if duplicate else "bed_resource",
        }

    return lambda state: _run_node(
        db, execution_id, NODE_INTAKE, state, provider, action
    )


def _bed_resource_node(
    db: Session,
    execution_id: str,
    actor: DemoActor,
    provider: AgentProvider,
):
    def action(state: AgentState) -> AgentState:
        event_id = state.get("event_id")
        if not event_id:
            raise RuntimeError("The event identifier is missing from the graph state.")
        case, _ = evaluate_event_resources(db, event_id, actor)
        return {
            "case_id": case.id,
            "outcome": case.exception_type or case.current_state,
            "route": "housekeeping" if case.current_state == "VALIDATED" else "end",
        }

    return lambda state: _run_node(
        db, execution_id, NODE_BED_RESOURCE, state, provider, lambda: action(state)
    )


def _housekeeping_node(
    db: Session,
    execution_id: str,
    actor: DemoActor,
    args: Mapping[str, object],
    provider: AgentProvider,
):
    def action(state: AgentState) -> AgentState:
        operation = state["operation"]
        if operation == "event":
            case = get_case_or_404(db, state["case_id"] or "")
            return {
                "case_id": case.id,
                "outcome": "validated; housekeeping supervisor action required",
                "route": "end",
            }
        if operation == "inspection_rework":
            work_order_id = state.get("work_order_id")
            work_order = db.get(WorkOrder, work_order_id) if work_order_id else None
            if work_order is None or work_order.status != "REWORK_REQUIRED":
                raise HTTPException(
                    status_code=409,
                    detail="Corrective cleaning is not required for this work order.",
                )
            return {
                "case_id": work_order.case_id,
                "work_order_id": work_order.id,
                "outcome": "inspection failed; housekeeping must complete corrective cleaning",
                "route": "end",
            }
        if operation == "work_order_create":
            work_order = create_housekeeping_work_order(
                db,
                str(args["bed_id"]),
                str(args["cleaning_category"]),
                str(args["idempotency_key"]),
                actor,
            )
        elif operation == "work_order_assign":
            work_order = assign_housekeeping_staff(
                db,
                str(args["work_order_id"]),
                str(args["staff_id"]),
                str(args["staff_name"]),
                actor,
            )
        elif operation == "work_order_update":
            work_order = update_work_order(
                db,
                str(args["work_order_id"]),
                str(args["status"]),
                actor,
            )
        else:
            raise RuntimeError(f"Unsupported housekeeping operation: {operation}")
        return {
            "case_id": work_order.case_id,
            "work_order_id": work_order.id,
            "outcome": work_order.status,
            "route": "end",
        }

    return lambda state: _run_node(
        db, execution_id, NODE_HOUSEKEEPING, state, provider, lambda: action(state)
    )


def _safety_node(
    db: Session,
    execution_id: str,
    actor: DemoActor,
    args: Mapping[str, object],
    provider: AgentProvider,
):
    def action(state: AgentState) -> AgentState:
        operation = state["operation"]
        if operation == "inspection":
            work_order_id = str(args["work_order_id"])
            inspection = record_inspection(
                db,
                work_order_id,
                bool(args["checklist_passed"]),
                str(args["evidence_notes"]),
                actor,
            )
            work_order = db.get(WorkOrder, work_order_id)
            if work_order is None:
                raise RuntimeError("The inspected work order was not found.")
            if not inspection.checklist_passed:
                return {
                    "operation": "inspection_rework",
                    "case_id": inspection.case_id,
                    "work_order_id": work_order.id,
                    "outcome": "inspection failed; corrective cleaning required",
                    "route": "housekeeping",
                }
            return {
                "case_id": inspection.case_id,
                "work_order_id": work_order.id,
                "outcome": "inspection passed; human readiness approval required",
                "route": "end",
            }

        if operation == "readiness":
            case_id = state.get("case_id")
            if not case_id:
                raise RuntimeError("The workflow case identifier is missing.")
            case, bed, verified = approve_readiness(db, case_id, actor)
            if not verified:
                raise HTTPException(
                    status_code=409,
                    detail=case.exception_reason or "Readiness verification did not pass.",
                )
            return {
                "case_id": case.id,
                "outcome": f"authoritative verification confirmed {bed.readiness_status}",
                "route": "end",
            }

        raise RuntimeError(f"Unsupported safety operation: {operation}")

    return lambda state: _run_node(
        db, execution_id, NODE_SAFETY, state, provider, lambda: action(state)
    )


def _route_after_intake(state: AgentState) -> str:
    return state.get("route", "end")


def _route_after_bed_resource(state: AgentState) -> str:
    return state.get("route", "end")


def _route_after_safety(state: AgentState) -> str:
    return state.get("route", "end")


def build_agent_graph(
    db: Session,
    execution_id: str,
    actor: DemoActor,
    operation: str,
    args: Mapping[str, object],
    event: EventEnvelope | None,
    validation_error: str | None,
    invalid_event_metadata: Mapping[str, str] | None,
    checkpointer: BaseCheckpointSaver,
    provider: AgentProvider | None = None,
):
    provider = provider or DeterministicAgentProvider()
    graph = StateGraph(AgentState)
    graph.add_node(
        NODE_INTAKE,
        _event_intake_node(
            db,
            execution_id,
            event,
            validation_error,
            invalid_event_metadata,
            actor,
            provider,
        ),
    )
    graph.add_node(NODE_BED_RESOURCE, _bed_resource_node(db, execution_id, actor, provider))
    graph.add_node(
        NODE_HOUSEKEEPING,
        _housekeeping_node(db, execution_id, actor, args, provider),
    )
    graph.add_node(NODE_SAFETY, _safety_node(db, execution_id, actor, args, provider))
    graph.add_conditional_edges(
        START,
        lambda state: {
            "event": NODE_INTAKE,
            "invalid_event": NODE_INTAKE,
            "work_order_create": NODE_HOUSEKEEPING,
            "work_order_assign": NODE_HOUSEKEEPING,
            "work_order_update": NODE_HOUSEKEEPING,
            "inspection_rework": NODE_HOUSEKEEPING,
            "inspection": NODE_SAFETY,
            "readiness": NODE_SAFETY,
        }.get(state["operation"], NODE_SAFETY),
    )
    graph.add_conditional_edges(
        NODE_INTAKE,
        _route_after_intake,
        {"bed_resource": NODE_BED_RESOURCE, "end": END},
    )
    graph.add_conditional_edges(
        NODE_BED_RESOURCE,
        _route_after_bed_resource,
        {"housekeeping": NODE_HOUSEKEEPING, "end": END},
    )
    graph.add_conditional_edges(
        NODE_SAFETY,
        _route_after_safety,
        {"housekeeping": NODE_HOUSEKEEPING, "end": END},
    )
    graph.add_edge(NODE_HOUSEKEEPING, END)
    return graph.compile(checkpointer=checkpointer)


logger = logging.getLogger(__name__)
_pg_pool: ConnectionPool | None = None
_pg_saver: PostgresSaver | None = None
_pg_lock = Lock()


def init_postgres_checkpointer() -> None:
    """Initialize the pooled LangGraph PostgreSQL checkpointer once at startup."""
    global _pg_pool, _pg_saver
    settings = get_settings()
    if not settings.database_url.startswith("postgresql"):
        return
    with _pg_lock:
        if _pg_saver is not None and _pg_pool is not None:
            return
        url = make_url(settings.database_url)
        connection_string = url.set(drivername="postgresql").render_as_string(hide_password=False)
        pool: ConnectionPool | None = None
        try:
            pool = ConnectionPool(
                conninfo=connection_string,
                min_size=1,
                max_size=5,
                timeout=3.0,
                kwargs={"autocommit": True, "connect_timeout": 3},
                open=False,
            )
            pool.open(wait=True, timeout=3.0)
            saver = PostgresSaver(pool)
            saver.setup()
            _pg_pool = pool
            _pg_saver = saver
        except Exception as exc:
            if pool is not None:
                pool.close()
            logger.warning(
                "LangGraph PostgreSQL checkpointer initialization deferred: %s",
                type(exc).__name__,
            )


def close_postgres_checkpointer() -> None:
    """Close the pooled LangGraph PostgreSQL checkpointer on shutdown."""
    global _pg_pool, _pg_saver
    with _pg_lock:
        if _pg_pool is not None:
            _pg_pool.close()
        _pg_pool = None
        _pg_saver = None


@contextmanager
def _checkpoint_saver(db: Session) -> Iterator[BaseCheckpointSaver]:
    if db.get_bind().dialect.name != "postgresql":
        yield InMemorySaver()
        return

    if _pg_saver is None:
        init_postgres_checkpointer()
    if _pg_saver is None:
        raise HTTPException(
            status_code=503,
            detail="Workflow checkpoint database is temporarily unavailable.",
        )
    yield _pg_saver


def run_agent_graph(
    db: Session,
    operation: str,
    actor: DemoActor,
    args: Mapping[str, object] | None = None,
    event: EventEnvelope | None = None,
    validation_error: str | None = None,
    invalid_event_metadata: Mapping[str, str] | None = None,
    checkpointer: BaseCheckpointSaver | None = None,
) -> tuple[AgentExecution, AgentState]:
    args = args or {}
    execution_id = str(uuid4())
    execution = AgentExecution(
        id=execution_id,
        thread_id=execution_id,
        operation=operation,
        status="QUEUED",
        actor=actor.actor,
        actor_role=actor.role,
        bed_code=event.entity_id if event else None,
        work_order_id=str(args["work_order_id"]) if args.get("work_order_id") else None,
        case_id=str(args["case_id"]) if args.get("case_id") else None,
        completed_nodes=[],
        decisions=[],
    )
    if args.get("bed_id"):
        bed = db.get(Bed, str(args["bed_id"]))
        execution.bed_code = bed.bed_code if bed else None
    if execution.work_order_id:
        work_order = db.get(WorkOrder, execution.work_order_id)
        if work_order is not None:
            execution.bed_code = work_order.bed_code
            execution.case_id = work_order.case_id
    db.add(execution)
    db.commit()
    db.refresh(execution)

    state: AgentState = {
        "execution_id": execution_id,
        "operation": operation,
        "event_id": event.event_id if event else None,
        "case_id": execution.case_id,
        "bed_id": str(args["bed_id"]) if args.get("bed_id") else None,
        "work_order_id": execution.work_order_id,
        "completed_nodes": [],
        "decisions": [],
    }

    def invoke(saver: BaseCheckpointSaver) -> AgentState:
        graph = build_agent_graph(
            db,
            execution_id,
            actor,
            operation,
            args,
            event,
            validation_error,
            invalid_event_metadata,
            saver,
        )
        return graph.invoke(
            state,
            config={"configurable": {"thread_id": execution.thread_id}},
        )

    try:
        if checkpointer is not None:
            result = invoke(checkpointer)
        else:
            with _checkpoint_saver(db) as saver:
                result = invoke(saver)
        execution = db.get(AgentExecution, execution_id)
        if execution is None:
            raise RuntimeError("The agent execution record was lost.")
        case = (
            db.get(WorkflowCase, result["case_id"])
            if result.get("case_id")
            else None
        )
        execution.status = (
            "WAITING_APPROVAL"
            if result.get("outcome", "").startswith("inspection passed")
            else "WAITING_HOUSEKEEPING"
            if "corrective cleaning" in result.get("outcome", "")
            or "housekeeping supervisor action required" in result.get("outcome", "")
            else "ESCALATED"
            if case and case.current_state == "ESCALATED"
            else "COMPLETED"
        )
        execution.current_node = None
        execution.completed_at = datetime.now(UTC)
        db.commit()
        db.refresh(execution)
        return execution, result
    except Exception as exc:
        _record_node_error(db, execution_id, exc)
        raise


def get_agent_execution_state(
    checkpointer: BaseCheckpointSaver, execution: AgentExecution
) -> object:
    graph_config = {"configurable": {"thread_id": execution.thread_id}}
    return checkpointer.get_tuple(graph_config)


def list_agent_executions(db: Session, limit: int = 100) -> list[AgentExecution]:
    return db.scalars(
        select(AgentExecution).order_by(AgentExecution.started_at.desc()).limit(limit)
    ).all()


