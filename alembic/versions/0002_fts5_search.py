"""full-text search tables

Revision ID: 0002_fts5
Revises: 462051354448
Create Date: 2026-10-20
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0002_fts5"
down_revision: str | None = "462051354448"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = [
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts USING fts5(
        id UNINDEXED, title, body, tokenize='unicode61 remove_diacritics 2'
    )
    """,
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS assignments_fts USING fts5(
        id UNINDEXED, title, description, tokenize='unicode61 remove_diacritics 2'
    )
    """,
    """
    CREATE VIRTUAL TABLE IF NOT EXISTS courses_fts USING fts5(
        id UNINDEXED, name, code, term, description,
        tokenize='unicode61 remove_diacritics 2'
    )
    """,
    """
    CREATE TRIGGER IF NOT EXISTS notes_fts_ai AFTER INSERT ON notes BEGIN
        INSERT INTO notes_fts(id, title, body)
        VALUES (new.id, new.title, coalesce(new.body, ''));
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS notes_fts_ad AFTER DELETE ON notes BEGIN
        DELETE FROM notes_fts WHERE id = old.id;
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS notes_fts_au AFTER UPDATE ON notes BEGIN
        DELETE FROM notes_fts WHERE id = old.id;
        INSERT INTO notes_fts(id, title, body)
        VALUES (new.id, new.title, coalesce(new.body, ''));
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS assignments_fts_ai AFTER INSERT ON assignments BEGIN
        INSERT INTO assignments_fts(id, title, description)
        VALUES (new.id, new.title, coalesce(new.description, ''));
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS assignments_fts_ad AFTER DELETE ON assignments BEGIN
        DELETE FROM assignments_fts WHERE id = old.id;
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS assignments_fts_au AFTER UPDATE ON assignments BEGIN
        DELETE FROM assignments_fts WHERE id = old.id;
        INSERT INTO assignments_fts(id, title, description)
        VALUES (new.id, new.title, coalesce(new.description, ''));
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS courses_fts_ai AFTER INSERT ON courses BEGIN
        INSERT INTO courses_fts(id, name, code, term, description)
        VALUES (new.id, new.name, coalesce(new.code, ''), coalesce(new.term, ''),
                coalesce(new.description, ''));
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS courses_fts_ad AFTER DELETE ON courses BEGIN
        DELETE FROM courses_fts WHERE id = old.id;
    END
    """,
    """
    CREATE TRIGGER IF NOT EXISTS courses_fts_au AFTER UPDATE ON courses BEGIN
        DELETE FROM courses_fts WHERE id = old.id;
        INSERT INTO courses_fts(id, name, code, term, description)
        VALUES (new.id, new.name, coalesce(new.code, ''), coalesce(new.term, ''),
                coalesce(new.description, ''));
    END
    """,
]

DOWNGRADE = [
    "DROP TRIGGER IF EXISTS notes_fts_ai",
    "DROP TRIGGER IF EXISTS notes_fts_ad",
    "DROP TRIGGER IF EXISTS notes_fts_au",
    "DROP TRIGGER IF EXISTS assignments_fts_ai",
    "DROP TRIGGER IF EXISTS assignments_fts_ad",
    "DROP TRIGGER IF EXISTS assignments_fts_au",
    "DROP TRIGGER IF EXISTS courses_fts_ai",
    "DROP TRIGGER IF EXISTS courses_fts_ad",
    "DROP TRIGGER IF EXISTS courses_fts_au",
    "DROP TABLE IF EXISTS notes_fts",
    "DROP TABLE IF EXISTS assignments_fts",
    "DROP TABLE IF EXISTS courses_fts",
]


def upgrade() -> None:
    for statement in UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    for statement in DOWNGRADE:
        op.execute(statement)
