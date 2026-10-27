"""Course files, direct chat uploads, and lecture-aware notes.

Revision ID: 0014_course_materials_and_note_lectures
Revises: 0013_workspace_intelligence_grants
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0014_course_materials_and_note_lectures"
down_revision: str | None = "0013_workspace_intelligence_grants"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("attachments", sa.Column("purpose", sa.String(length=24), nullable=False, server_default="reference"))
    op.add_column("chat_messages", sa.Column("attachment_ids", sa.JSON(), nullable=False, server_default="[]"))
    op.add_column("notes", sa.Column("lecture_title", sa.String(length=160), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("notes") as batch:
        batch.drop_column("lecture_title")
    with op.batch_alter_table("chat_messages") as batch:
        batch.drop_column("attachment_ids")
    with op.batch_alter_table("attachments") as batch:
        batch.drop_column("purpose")
