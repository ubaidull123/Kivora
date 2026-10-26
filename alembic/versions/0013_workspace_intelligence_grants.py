"""workspace intelligence, permission grants, source citations, durable memories

Revision ID: 0013_workspace_intelligence_grants
Revises: 0012_agent_run_journal
Create Date: 2026-10-26

Data preservation: nothing is dropped or modified. New tables are created
to track folder/capability permission grants, source citation chunk references,
and user-controlled durable agent memories.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op
from kivora.models.base import UTCDateTime

revision: str = "0013_workspace_intelligence_grants"
down_revision: str | None = "0012_agent_run_journal"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "permission_grants",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("grant_type", sa.String(length=32), nullable=False, server_default="folder"),
        sa.Column("scope", sa.String(length=16), nullable=False, server_default="READ"),
        sa.Column("target_path", sa.String(length=1024), nullable=False),
        sa.Column("label", sa.String(length=255), nullable=True),
        sa.Column("revoked_at", UTCDateTime(), nullable=True),
        sa.Column("expires_at", UTCDateTime(), nullable=True),
        sa.Column("metadata_json", sa.JSON(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("updated_at", UTCDateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_permission_grants_target_path",
        "permission_grants",
        ["target_path"],
    )
    op.create_index(
        "ix_permission_grants_revoked_at",
        "permission_grants",
        ["revoked_at"],
    )

    op.create_table(
        "source_refs",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("run_id", sa.String(length=26), nullable=False),
        sa.Column("source_type", sa.String(length=32), nullable=False),
        sa.Column("source_id", sa.String(length=255), nullable=False),
        sa.Column("reference", sa.String(length=128), nullable=False),
        sa.Column("excerpt", sa.Text(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["chat_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_source_refs_run_id", "source_refs", ["run_id"])

    op.create_table(
        "agent_memories",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("category", sa.String(length=32), nullable=False, server_default="preference"),
        sa.Column("key", sa.String(length=128), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("source_ref", sa.String(length=255), nullable=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("updated_at", UTCDateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_agent_memories_category", "agent_memories", ["category"])
    op.create_index("ix_agent_memories_key", "agent_memories", ["key"])


def downgrade() -> None:
    op.drop_index("ix_agent_memories_key", table_name="agent_memories")
    op.drop_index("ix_agent_memories_category", table_name="agent_memories")
    op.drop_table("agent_memories")

    op.drop_index("ix_source_refs_run_id", table_name="source_refs")
    op.drop_table("source_refs")

    op.drop_index("ix_permission_grants_revoked_at", table_name="permission_grants")
    op.drop_index("ix_permission_grants_target_path", table_name="permission_grants")
    op.drop_table("permission_grants")
