from __future__ import annotations

from sqlalchemy import text

from kivora.core.context import AppContext
from kivora.models import Course, Note


def test_fts_triggers_index_notes_and_courses(app_context: AppContext) -> None:
    with app_context.db.session() as session:
        course = Course(
            name="CS 101",
            code="CS 101",
            term="Fall 2026",
            description="Introduction to computing",
        )
        session.add(course)
        session.flush()
        note = Note(
            course_id=course.id,
            title="Midterm review",
            body="Dynamic programming, graphs, and shortest paths.",
        )
        session.add(note)
        session.commit()
        note_id = note.id
        course_id = course.id

    with app_context.db.session() as session:
        note_rows = session.execute(
            text("SELECT id FROM notes_fts WHERE notes_fts MATCH :query"),
            {"query": "midterm"},
        ).all()
        assert [row[0] for row in note_rows] == [note_id]

        course_rows = session.execute(
            text("SELECT id FROM courses_fts WHERE courses_fts MATCH :query"),
            {"query": "computing"},
        ).all()
        assert [row[0] for row in course_rows] == [course_id]


def test_fts_updates_when_a_note_changes(app_context: AppContext) -> None:
    with app_context.db.session() as session:
        note = Note(title="First title", body="alpha content")
        session.add(note)
        session.commit()
        note_id = note.id

        note.title = "Second title"
        note.body = "beta content"
        session.commit()

    with app_context.db.session() as session:
        old_rows = session.execute(
            text("SELECT id FROM notes_fts WHERE notes_fts MATCH :query"),
            {"query": "alpha"},
        ).all()
        new_rows = session.execute(
            text("SELECT id FROM notes_fts WHERE notes_fts MATCH :query"),
            {"query": "beta"},
        ).all()
        assert old_rows == []
        assert [row[0] for row in new_rows] == [note_id]


def test_migrations_are_recorded(app_context: AppContext) -> None:
    with app_context.db.session() as session:
        version = session.execute(text("SELECT version_num FROM alembic_version")).scalar()
    assert version == "0002_fts5"
