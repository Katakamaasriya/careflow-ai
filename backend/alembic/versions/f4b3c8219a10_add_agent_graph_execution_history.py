"""Persist LangGraph execution history."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f4b3c8219a10"
down_revision: str | None = "e2c47ba0911d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "agent_executions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("thread_id", sa.String(length=36), nullable=False),
        sa.Column("operation", sa.String(length=48), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("actor", sa.String(length=128), nullable=False),
        sa.Column("actor_role", sa.String(length=64), nullable=False),
        sa.Column("case_id", sa.String(length=36), nullable=True),
        sa.Column("bed_code", sa.String(length=32), nullable=True),
        sa.Column("work_order_id", sa.String(length=36), nullable=True),
        sa.Column("current_node", sa.String(length=64), nullable=True),
        sa.Column("completed_nodes", sa.JSON(), nullable=False),
        sa.Column("decisions", sa.JSON(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["case_id"], ["workflow_cases.id"]),
        sa.ForeignKeyConstraint(["work_order_id"], ["work_orders.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("thread_id"),
    )
    op.create_index("ix_agent_executions_operation", "agent_executions", ["operation"])
    op.create_index("ix_agent_executions_status", "agent_executions", ["status"])
    op.create_index("ix_agent_executions_case_id", "agent_executions", ["case_id"])
    op.create_index("ix_agent_executions_bed_code", "agent_executions", ["bed_code"])
    op.create_index("ix_agent_executions_work_order_id", "agent_executions", ["work_order_id"])


def downgrade() -> None:
    op.drop_index("ix_agent_executions_work_order_id", table_name="agent_executions")
    op.drop_index("ix_agent_executions_bed_code", table_name="agent_executions")
    op.drop_index("ix_agent_executions_case_id", table_name="agent_executions")
    op.drop_index("ix_agent_executions_status", table_name="agent_executions")
    op.drop_index("ix_agent_executions_operation", table_name="agent_executions")
    op.drop_table("agent_executions")
