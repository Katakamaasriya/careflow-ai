"""Persist housekeeping assignments and retain rework inspection history."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e2c47ba0911d"
down_revision: str | None = "b6e4d9aa21f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "housekeeping_assignments",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("work_order_id", sa.String(length=36), nullable=False),
        sa.Column("staff_id", sa.String(length=64), nullable=False),
        sa.Column("staff_name", sa.String(length=120), nullable=False),
        sa.Column("role", sa.String(length=64), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("CURRENT_TIMESTAMP"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["work_order_id"],
            ["work_orders.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_housekeeping_assignments_work_order_id"),
        "housekeeping_assignments",
        ["work_order_id"],
        unique=False,
    )
    with op.batch_alter_table("inspections") as batch_op:
        batch_op.drop_constraint("inspections_work_order_id_key", type_="unique")
        batch_op.create_index(
            op.f("ix_inspections_work_order_id"),
            ["work_order_id"],
            unique=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("inspections") as batch_op:
        batch_op.drop_index(op.f("ix_inspections_work_order_id"))
        batch_op.create_unique_constraint("inspections_work_order_id_key", ["work_order_id"])
    op.drop_index(
        op.f("ix_housekeeping_assignments_work_order_id"),
        table_name="housekeeping_assignments",
    )
    op.drop_table("housekeeping_assignments")
