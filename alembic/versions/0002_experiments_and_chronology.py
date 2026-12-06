"""Experiments, action chronology fields and history-safe foreign keys.

Revision ID: 0002
Revises: 0001
Create Date: 2025-12-06

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# SQLite does not persist constraint names. This convention lets batch mode
# match reflected (unnamed) foreign keys with the names used below, whether
# the table was created by migration 0001 or by metadata.create_all.
_FK_NAMING = {
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
}


def upgrade() -> None:
    op.create_table(
        "experiments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("config", sa.JSON(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(op.f("ix_experiments_name"), "experiments", ["name"], unique=True)
    op.create_index(op.f("ix_experiments_status"), "experiments", ["status"], unique=False)

    with op.batch_alter_table("actions", naming_convention=_FK_NAMING) as batch:
        batch.add_column(sa.Column("experiment_id", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("started_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("correlation_id", sa.String(length=100), nullable=True))
        batch.drop_constraint("fk_actions_agent_id_agents", type_="foreignkey")
        batch.create_foreign_key(
            "fk_actions_agent_id_agents", "agents", ["agent_id"], ["id"],
            ondelete="RESTRICT",
        )
        batch.create_foreign_key(
            "fk_actions_experiment_id_experiments", "experiments",
            ["experiment_id"], ["id"], ondelete="SET NULL",
        )
        batch.create_index(op.f("ix_actions_experiment_id"), ["experiment_id"], unique=False)
        batch.create_index(op.f("ix_actions_correlation_id"), ["correlation_id"], unique=False)

    with op.batch_alter_table("agents") as batch:
        batch.add_column(
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true())
        )


def downgrade() -> None:
    with op.batch_alter_table("agents") as batch:
        batch.drop_column("is_active")

    with op.batch_alter_table("actions", naming_convention=_FK_NAMING) as batch:
        batch.drop_index(op.f("ix_actions_correlation_id"))
        batch.drop_index(op.f("ix_actions_experiment_id"))
        batch.drop_constraint("fk_actions_experiment_id_experiments", type_="foreignkey")
        batch.drop_constraint("fk_actions_agent_id_agents", type_="foreignkey")
        batch.create_foreign_key(
            "fk_actions_agent_id_agents", "agents", ["agent_id"], ["id"],
            ondelete="CASCADE",
        )
        batch.drop_column("correlation_id")
        batch.drop_column("updated_at")
        batch.drop_column("finished_at")
        batch.drop_column("started_at")
        batch.drop_column("experiment_id")

    op.drop_index(op.f("ix_experiments_status"), table_name="experiments")
    op.drop_index(op.f("ix_experiments_name"), table_name="experiments")
    op.drop_table("experiments")
