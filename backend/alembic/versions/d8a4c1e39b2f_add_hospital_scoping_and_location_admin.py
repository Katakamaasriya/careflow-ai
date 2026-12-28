"""Add hospital ownership and configurable ward/bed administration."""

from collections.abc import Sequence
from uuid import uuid4

import sqlalchemy as sa

from alembic import op

revision: str = "d8a4c1e39b2f"
down_revision: str | None = "c91f44ac7e31"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TENANT_TABLES = (
    "wards",
    "beds",
    "workflow_cases",
    "workflow_events",
    "work_orders",
    "housekeeping_assignments",
    "inspections",
    "approvals",
    "audit_logs",
    "agent_executions",
    "demo_scenario_executions",
    "alerts",
    "system_controls",
)


def upgrade() -> None:
    op.create_table(
        "hospitals",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("CURRENT_TIMESTAMP"),
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_hospitals_code", "hospitals", ["code"], unique=True)
    op.execute(
        sa.text(
            "INSERT INTO hospitals (id, code, name, active) "
            "VALUES ('hospital-default', 'DEFAULT', 'CareFlow Health System', TRUE)"
        )
    )

    op.create_table(
        "ward_types",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("hospital_id", sa.String(length=36), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.ForeignKeyConstraint(["hospital_id"], ["hospitals.id"], name="fk_hospital_id"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("hospital_id", "code", name="uq_ward_types_hospital_code"),
    )
    op.create_index("ix_ward_types_hospital_id", "ward_types", ["hospital_id"])
    op.create_index("ix_ward_types_code", "ward_types", ["code"])

    bind = op.get_bind()
    existing_types = bind.execute(sa.text("SELECT DISTINCT ward_type FROM wards")).scalars()
    for ward_type in existing_types:
        code = str(ward_type).upper()
        bind.execute(
            sa.text(
                "INSERT INTO ward_types (id, hospital_id, code, name, active) "
                "VALUES (:id, 'hospital-default', :code, :name, TRUE)"
            ),
            {"id": str(uuid4()), "code": code, "name": code.replace("_", " ").title()},
        )

    for table in TENANT_TABLES:
        op.add_column(
            table,
            sa.Column(
                "hospital_id",
                sa.String(length=36),
                nullable=False,
                server_default="hospital-default",
            ),
        )
        with op.batch_alter_table(table) as batch_op:
            batch_op.create_foreign_key(
                "fk_hospital_id",
                "hospitals",
                ["hospital_id"],
                ["id"],
            )
        op.create_index(f"ix_{table}_hospital_id", table, ["hospital_id"])

    op.add_column(
        "wards", sa.Column("building", sa.String(length=80), nullable=False, server_default="")
    )
    op.add_column(
        "wards", sa.Column("restrictions", sa.JSON(), nullable=False, server_default="[]")
    )
    op.add_column(
        "wards",
        sa.Column("bed_code_prefix", sa.String(length=24), nullable=False, server_default="BED"),
    )
    op.add_column(
        "wards", sa.Column("next_bed_number", sa.Integer(), nullable=False, server_default="1")
    )
    op.add_column(
        "wards", sa.Column("bed_number_width", sa.Integer(), nullable=False, server_default="3")
    )
    op.add_column(
        "wards", sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true())
    )
    op.add_column(
        "beds", sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.true())
    )

    op.drop_index("ix_wards_code", table_name="wards")
    op.create_index("ix_wards_code", "wards", ["code"], unique=False)
    op.create_unique_constraint("uq_wards_hospital_code", "wards", ["hospital_id", "code"])
    op.create_index("ix_wards_active", "wards", ["active"])
    op.create_index("ix_beds_active", "beds", ["active"])


def downgrade() -> None:
    op.drop_index("ix_beds_active", table_name="beds")
    op.drop_index("ix_wards_active", table_name="wards")
    op.drop_constraint("uq_wards_hospital_code", "wards", type_="unique")
    op.drop_index("ix_wards_code", table_name="wards")
    op.create_index("ix_wards_code", "wards", ["code"], unique=True)
    for column in (
        "active",
        "bed_number_width",
        "next_bed_number",
        "bed_code_prefix",
        "restrictions",
        "building",
    ):
        op.drop_column("wards", column)
    op.drop_column("beds", "active")
    for table in reversed(TENANT_TABLES):
        op.drop_index(f"ix_{table}_hospital_id", table_name=table)
        with op.batch_alter_table(table) as batch_op:
            batch_op.drop_constraint(f"fk_{table}_hospital_id", type_="foreignkey")
        op.drop_column(table, "hospital_id")
    op.drop_index("ix_ward_types_code", table_name="ward_types")
    op.drop_index("ix_ward_types_hospital_id", table_name="ward_types")
    op.drop_table("ward_types")
    op.drop_index("ix_hospitals_code", table_name="hospitals")
    op.drop_table("hospitals")
