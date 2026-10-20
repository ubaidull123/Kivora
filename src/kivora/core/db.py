from __future__ import annotations

import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from kivora.models import Base

FTS_SQL = """
CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts USING fts5(
    id UNINDEXED, title, body, tokenize='unicode61 remove_diacritics 2'
);
CREATE VIRTUAL TABLE IF NOT EXISTS assignments_fts USING fts5(
    id UNINDEXED, title, description, tokenize='unicode61 remove_diacritics 2'
);
CREATE VIRTUAL TABLE IF NOT EXISTS courses_fts USING fts5(
    id UNINDEXED, name, code, term, description,
    tokenize='unicode61 remove_diacritics 2'
);

CREATE TRIGGER IF NOT EXISTS notes_fts_ai AFTER INSERT ON notes BEGIN
    INSERT INTO notes_fts(id, title, body)
    VALUES (new.id, new.title, coalesce(new.body, ''));
END;
CREATE TRIGGER IF NOT EXISTS notes_fts_ad AFTER DELETE ON notes BEGIN
    DELETE FROM notes_fts WHERE id = old.id;
END;
CREATE TRIGGER IF NOT EXISTS notes_fts_au AFTER UPDATE ON notes BEGIN
    DELETE FROM notes_fts WHERE id = old.id;
    INSERT INTO notes_fts(id, title, body)
    VALUES (new.id, new.title, coalesce(new.body, ''));
END;

CREATE TRIGGER IF NOT EXISTS assignments_fts_ai AFTER INSERT ON assignments BEGIN
    INSERT INTO assignments_fts(id, title, description)
    VALUES (new.id, new.title, coalesce(new.description, ''));
END;
CREATE TRIGGER IF NOT EXISTS assignments_fts_ad AFTER DELETE ON assignments BEGIN
    DELETE FROM assignments_fts WHERE id = old.id;
END;
CREATE TRIGGER IF NOT EXISTS assignments_fts_au AFTER UPDATE ON assignments BEGIN
    DELETE FROM assignments_fts WHERE id = old.id;
    INSERT INTO assignments_fts(id, title, description)
    VALUES (new.id, new.title, coalesce(new.description, ''));
END;

CREATE TRIGGER IF NOT EXISTS courses_fts_ai AFTER INSERT ON courses BEGIN
    INSERT INTO courses_fts(id, name, code, term, description)
    VALUES (new.id, new.name, coalesce(new.code, ''), coalesce(new.term, ''),
            coalesce(new.description, ''));
END;
CREATE TRIGGER IF NOT EXISTS courses_fts_ad AFTER DELETE ON courses BEGIN
    DELETE FROM courses_fts WHERE id = old.id;
END;
CREATE TRIGGER IF NOT EXISTS courses_fts_au AFTER UPDATE ON courses BEGIN
    DELETE FROM courses_fts WHERE id = old.id;
    INSERT INTO courses_fts(id, name, code, term, description)
    VALUES (new.id, new.name, coalesce(new.code, ''), coalesce(new.term, ''),
            coalesce(new.description, ''));
END;
"""


def migrations_dir() -> Path:
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS) / "alembic"  # type: ignore[attr-defined]
    package_dir = Path(__file__).resolve().parents[1] / "alembic"
    if package_dir.is_dir():
        return package_dir
    return Path(__file__).resolve().parents[3] / "alembic"


def ensure_fts5(engine) -> None:  # noqa: ANN001
    with engine.begin() as connection:
        for statement in FTS_SQL.split(";"):
            if statement.strip():
                connection.exec_driver_sql(statement)


class Database:
    """SQLite engine and session factory for one local data folder."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.engine = create_engine(
            f"sqlite:///{self.path}",
            connect_args={"check_same_thread": False},
            future=True,
        )
        event.listen(self.engine, "connect", self._on_connect)
        self.session_factory = sessionmaker(
            bind=self.engine, autoflush=False, expire_on_commit=False, class_=Session
        )

    @staticmethod
    def _on_connect(dbapi_connection, _connection_record) -> None:  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()

    def migrate(self) -> None:
        """Apply Alembic migrations, falling back to create_all in tests."""
        directory = migrations_dir()
        if not directory.exists():
            self.create_all()
            return

        from alembic.config import Config

        from alembic import command

        config = Config()
        config.set_main_option("script_location", str(directory))
        config.set_main_option("sqlalchemy.url", f"sqlite:///{self.path}")
        command.upgrade(config, "head")

    def create_all(self) -> None:
        Base.metadata.create_all(self.engine)
        ensure_fts5(self.engine)

    @contextmanager
    def session(self) -> Iterator[Session]:
        session = self.session_factory()
        try:
            yield session
        finally:
            session.close()

    def health(self) -> bool:
        with self.engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True

    def close(self) -> None:
        self.engine.dispose()
