"""Add demo scenario execution history and the missing bed ward index."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "c91f44ac7e31"
down_revision: str | None = "f4b3c8219a10"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index("ix_beds_ward_id", "beds", ["ward_id"], unique=False)
    op.create_table(
        "demo_scenario_executions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("scenario_key", sa.String(length=80), nullable=False),
        sa.Column("module", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("outcome", sa.String(length=24), nullable=False),
        sa.Column("actor", sa.String(length=128), nullable=False),
        sa.Column("actor_role", sa.String(length=64), nullable=False),
        sa.Column("expected_result", sa.Text(), nullable=False),
        sa.Column("actual_result", sa.JSON(), nullable=False),
        sa.Column("bed_code", sa.String(length=32), nullable=True),
        sa.Column("case_id", sa.String(length=36), nullable=True),
        sa.Column("work_order_id", sa.String(length=36), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["case_id"], ["workflow_cases.id"]),
        sa.ForeignKeyConstraint(["work_order_id"], ["work_orders.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_demo_scenario_executions_scenario_key",
        "demo_scenario_executions",
        ["scenario_key"],
    )
    op.create_index(
        "ix_demo_scenario_executions_outcome",
        "demo_scenario_executions",
        ["outcome"],
    )
    op.create_index(
        "ix_demo_scenario_executions_bed_code",
        "demo_scenario_executions",
        ["bed_code"],
    )
    op.create_index(
        "ix_demo_scenario_executions_case_id",
        "demo_scenario_executions",
        ["case_id"],
    )
    op.create_index(
        "ix_demo_scenario_executions_work_order_id",
        "demo_scenario_executions",
        ["work_order_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_demo_scenario_executions_work_order_id", table_name="demo_scenario_executions"
    )
    op.drop_index("ix_demo_scenario_executions_case_id", table_name="demo_scenario_executions")
    op.drop_index("ix_demo_scenario_executions_bed_code", table_name="demo_scenario_executions")
    op.drop_index("ix_demo_scenario_executions_outcome", table_name="demo_scenario_executions")
    op.drop_index("ix_demo_scenario_executions_scenario_key", table_name="demo_scenario_executions")
    op.drop_table("demo_scenario_executions")
    op.drop_index("ix_beds_ward_id", table_name="beds")
