"""plan step deliverables

Revision ID: 0011_plan_deliverables
Revises: 0010_work_plans
Create Date: 2026-10-24
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0011_plan_deliverables"
down_revision: str | None = "0010_work_plans"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "plan_steps",
        sa.Column("deliverable_path", sa.String(length=200), nullable=True),
    )
    op.add_column(
        "plan_steps",
        sa.Column("deliverable_format", sa.String(length=24), nullable=True),
    )


def downgrade() -> None:
    with op.batch_alter_table("plan_steps", schema=None) as batch_op:
        batch_op.drop_column("deliverable_format")
        batch_op.drop_column("deliverable_path")
