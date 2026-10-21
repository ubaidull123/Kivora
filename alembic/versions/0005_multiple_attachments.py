"""allow multiple attachments per note

Revision ID: 0005_multiple_attachments
Revises: 0004_phase5_indexes
Create Date: 2026-10-21
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from kivora.models.base import UTCDateTime

revision: str = "0005_multiple_attachments"
down_revision: str | None = "0004_phase5_indexes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # SQLite cannot drop the anonymous UNIQUE(note_id) constraint in place, so
    # rebuild the table without it. No table references attachments.
    op.rename_table("attachments", "attachments_old")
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
        "preview_safe, created_at FROM attachments_old"
    )
    op.drop_table("attachments_old")
    op.create_index("ix_attachments_sha256", "attachments", ["sha256"], unique=False)


def downgrade() -> None:
    # A single-file constraint cannot represent multiple files. Keep the oldest
    # row for each note and drop the rest before restoring the constraint.
    op.execute(
        "DELETE FROM attachments WHERE rowid NOT IN "
        "(SELECT MIN(rowid) FROM attachments GROUP BY note_id)"
    )
    op.create_index(
        "ux_attachments_note_id", "attachments", ["note_id"], unique=True
    )
