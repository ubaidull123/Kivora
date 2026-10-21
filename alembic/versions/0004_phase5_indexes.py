"""Phase 5: enforce active course/assignment uniqueness in SQLite.

Revision ID: 0004_phase5_indexes
Revises: 0003_attachment_preview
"""

from __future__ import annotations

from alembic import op

revision: str = "0004_phase5_indexes"
down_revision: str | None = "0003_attachment_preview"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS ux_courses_active_name "
        "ON courses(lower(name)) WHERE deleted_at IS NULL"
    )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS ux_assignments_active_course_title "
        "ON assignments(course_id, lower(title)) WHERE deleted_at IS NULL"
    )


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ux_assignments_active_course_title")
    op.execute("DROP INDEX IF EXISTS ux_courses_active_name")
