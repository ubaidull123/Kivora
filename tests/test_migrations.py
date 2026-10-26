from __future__ import annotations

import sqlite3
from pathlib import Path

from alembic.config import Config

from alembic import command


def _config(db: Path) -> Config:
    config = Config()
    config.set_main_option("script_location", str((Path(__file__).parents[1] / "alembic").resolve()))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db}")
    return config


def test_multiple_attachment_upgrade_from_phase7_schema(tmp_path: Path) -> None:
    db = tmp_path / "old.db"
    config = _config(db)
    command.upgrade(config, "0004_phase5_indexes")

    with sqlite3.connect(db) as connection:
        connection.execute(
            "INSERT INTO notes "
            "(id, title, body, body_bytes, version, last_saved_at, created_at, updated_at) "
            "VALUES ('n1', 'Old note', '', 0, 1, "
            "'2026-10-21T00:00:00', '2026-10-21T00:00:00', "
            "'2026-10-21T00:00:00')"
        )
        connection.execute(
            "INSERT INTO attachments "
            "(id, note_id, file_name, mime, size_bytes, storage_path, sha256, "
            "preview_safe, created_at) VALUES "
            "('a1', 'n1', 'old.txt', 'text/plain', 3, 'a1.txt', 'hash', 1, "
            "'2026-10-21T00:00:00')"
        )

    command.upgrade(config, "head")

    with sqlite3.connect(db) as connection:
        version = connection.execute(
            "SELECT version_num FROM alembic_version"
        ).fetchone()[0]
        assert version == "0014_course_materials_and_note_lectures"
        # Legacy rows were backfilled as note attachments.
        legacy = connection.execute(
            "SELECT target_type, target_id, note_id FROM attachments "
            "WHERE id = 'a1'"
        ).fetchone()
        assert legacy == ("note", "n1", "n1")
        connection.execute(
            "INSERT INTO attachments "
            "(id, note_id, file_name, mime, size_bytes, storage_path, sha256, "
            "preview_safe, created_at) VALUES "
            "('a2', 'n1', 'new.txt', 'text/plain', 3, 'a2.txt', 'hash2', 1, "
            "'2026-10-21T00:00:01')"
        )
        count = connection.execute(
            "SELECT COUNT(*) FROM attachments WHERE note_id = 'n1'"
        ).fetchone()[0]
        assert count == 2
