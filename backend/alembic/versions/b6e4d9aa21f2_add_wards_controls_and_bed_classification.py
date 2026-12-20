"""Add wards, ward classifications, and persistent system controls."""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b6e4d9aa21f2"
down_revision: str | None = "8c592ba1c4d2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "wards",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("ward_type", sa.String(length=32), nullable=False),
        sa.Column("floor", sa.String(length=32), nullable=False),
        sa.Column("department", sa.String(length=80), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_wards_code"), "wards", ["code"], unique=True)
    op.create_index(op.f("ix_wards_ward_type"), "wards", ["ward_type"], unique=False)
    op.add_column(
        "beds",
        sa.Column("ward_type", sa.String(length=32), server_default="GENERAL", nullable=False),
    )
    op.create_index(op.f("ix_beds_ward_type"), "beds", ["ward_type"], unique=False)
    with op.batch_alter_table("beds") as batch_op:
        batch_op.create_foreign_key(
            "fk_beds_ward_id",
            "wards",
            ["ward_id"],
            ["id"],
        )
    op.create_table(
        "system_controls",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("kill_switch_enabled", sa.Boolean(), nullable=False),
        sa.Column("queue_paused", sa.Boolean(), nullable=False),
        sa.Column("updated_by", sa.String(length=128), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("system_controls")
    with op.batch_alter_table("beds") as batch_op:
        batch_op.drop_constraint("fk_beds_ward_id", type_="foreignkey")
    op.drop_index(op.f("ix_beds_ward_type"), table_name="beds")
    op.drop_column("beds", "ward_type")
    op.drop_index(op.f("ix_wards_ward_type"), table_name="wards")
    op.drop_index(op.f("ix_wards_code"), table_name="wards")
    op.drop_table("wards")
