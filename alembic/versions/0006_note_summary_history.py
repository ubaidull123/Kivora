"""note summary history and source versions

Revision ID: 0006_note_summary_history
Revises: 0005_multiple_attachments
Create Date: 2026-10-22
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from kivora.models.base import UTCDateTime

revision: str = "0006_note_summary_history"
down_revision: str | None = "0005_multiple_attachments"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "notes", sa.Column("summary_version", sa.Integer(), nullable=True)
    )
    op.create_table(
        "note_summaries",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("note_id", sa.String(length=26), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("source_version", sa.Integer(), nullable=False),
        sa.Column("agent_run_id", sa.String(length=26), nullable=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["note_id"], ["notes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_note_summaries_note_id", "note_summaries", ["note_id"])
    op.execute(
        "UPDATE notes SET summary_version = version "
        "WHERE summary IS NOT NULL AND summary != ''"
    )
    op.execute(
        "INSERT INTO note_summaries "
        "(id, note_id, summary, source_version, created_at) "
        "SELECT substr(hex(randomblob(13)), 1, 26), id, summary, version, "
        "coalesce(updated_at, created_at, last_saved_at) "
        "FROM notes WHERE summary IS NOT NULL AND summary != ''"
    )


def downgrade() -> None:
    op.drop_index("ix_note_summaries_note_id", table_name="note_summaries")
    op.drop_table("note_summaries")
    with op.batch_alter_table("notes", schema=None) as batch_op:
        batch_op.drop_column("summary_version")
