"""attachment targets beyond notes

Revision ID: 0009_attachment_targets
Revises: 0008_agent_chat
Create Date: 2026-10-23
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from kivora.models.base import UTCDateTime

revision: str = "0009_attachment_targets"
down_revision: str | None = "0008_agent_chat"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # SQLite cannot make a NOT NULL column nullable in place, so rebuild the
    # table (the established pattern from 0005). No table references
    # attachments.
    op.rename_table("attachments", "attachments_old")
    op.create_table(
        "attachments",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("note_id", sa.String(length=26), nullable=True),
        sa.Column(
            "target_type",
            sa.String(length=16),
            nullable=False,
            server_default=sa.text("'note'"),
        ),
        sa.Column(
            "target_id",
            sa.String(length=26),
            nullable=False,
            server_default=sa.text("''"),
        ),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("mime", sa.String(length=120), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("storage_path", sa.String(length=500), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("preview_safe", sa.Boolean(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["note_id"], ["notes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute(
        "INSERT INTO attachments "
        "(id, note_id, target_type, target_id, file_name, mime, size_bytes, "
        "storage_path, sha256, preview_safe, created_at) "
        "SELECT id, note_id, 'note', note_id, file_name, mime, size_bytes, "
        "storage_path, sha256, preview_safe, created_at FROM attachments_old"
    )
    op.drop_table("attachments_old")
    op.create_index("ix_attachments_sha256", "attachments", ["sha256"], unique=False)
    op.create_index(
        "ix_attachments_target",
        "attachments",
        ["target_type", "target_id"],
        unique=False,
    )


def downgrade() -> None:
    # The old shape can only represent note attachments; drop the rest.
    # Files for dropped rows stay on disk (orphans); the app's data tools and
    # the service-owned deletion paths are the cleanup owners.
    op.execute("DELETE FROM attachments WHERE target_type != 'note'")
    op.rename_table("attachments", "attachments_new")
    op.create_table(
        "attachments",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("note_id", sa.String(length=26), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("mime", sa.String(length=120), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("storage_path", sa.String(length=500), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("preview_safe", sa.Boolean(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["note_id"], ["notes.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.execute(
        "INSERT INTO attachments "
        "(id, note_id, file_name, mime, size_bytes, storage_path, sha256, "
        "preview_safe, created_at) "
        "SELECT id, note_id, file_name, mime, size_bytes, storage_path, sha256, "
        "preview_safe, created_at FROM attachments_new"
    )
    op.drop_table("attachments_new")
    op.create_index("ix_attachments_sha256", "attachments", ["sha256"], unique=False)
