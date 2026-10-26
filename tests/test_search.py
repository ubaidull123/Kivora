from __future__ import annotations

from fastapi.testclient import TestClient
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
        assert version == "0014_course_materials_and_note_lectures"


def test_api_search_across_notes_assignments_and_courses(
    client: TestClient, course_factory, assignment_factory
) -> None:
    course = course_factory(
        name="CS 101",
        description="Introduction to computing and algorithms",
    )
    assignment = assignment_factory(
        course["id"],
        title="Midterm review",
        description="Dynamic programming and graphs",
    )
    note = client.post(
        "/api/notes",
        json={
            "title": "Midterm notes",
            "body": "Graphs and shortest paths",
            "course_id": course["id"],
        },
    ).json()

    response = client.get("/api/search", params={"q": "midterm"})
    assert response.status_code == 200, response.text
    results = response.json()["results"]
    kinds = {result["kind"] for result in results}
    assert "note" in kinds
    assert "assignment" in kinds

    note_result = next(result for result in results if result["kind"] == "note")
    assert note_result["id"] == note["id"]
    assert note_result["course_name"] == "CS 101"
    assert "[[" in note_result["snippet"]
    assert "]]" in note_result["snippet"]

    assignment_result = next(
        result for result in results if result["kind"] == "assignment"
    )
    assert assignment_result["id"] == assignment["id"]
    assert assignment_result["due_at"] is not None

    course_search = client.get("/api/search", params={"q": "computing"})
    assert course_search.status_code == 200
    assert any(
        result["kind"] == "course" for result in course_search.json()["results"]
    )


def test_api_search_type_filter_and_limit(
    client: TestClient, course_factory, assignment_factory
) -> None:
    course = course_factory()
    assignment_factory(course["id"], title="Midterm review")
    client.post(
        "/api/notes",
        json={"title": "Midterm notes", "body": "Body", "course_id": course["id"]},
    )

    notes_only = client.get(
        "/api/search", params=[("q", "midterm"), ("type", "note")]
    )
    assert notes_only.status_code == 200
    assert {result["kind"] for result in notes_only.json()["results"]} == {
        "note"
    }

    limited = client.get("/api/search", params={"q": "midterm", "limit": 1})
    assert limited.status_code == 200
    assert len(limited.json()["results"]) == 1


def test_api_search_ignores_deleted_notes(
    client: TestClient, course_factory
) -> None:
    course = course_factory()
    note = client.post(
        "/api/notes",
        json={"title": "Midterm secret", "body": "Body", "course_id": course["id"]},
    ).json()
    assert client.delete(f"/api/notes/{note['id']}").status_code == 204

    response = client.get("/api/search", params={"q": "secret"})
    assert response.status_code == 200
    assert response.json()["results"] == []


def test_api_search_validates_query(client: TestClient) -> None:
    assert client.get("/api/search", params={"q": "a"}).status_code == 422
    assert client.get("/api/search", params={"q": ""}).status_code == 422


def test_api_search_handles_fts_special_characters(
    client: TestClient, course_factory
) -> None:
    course = course_factory()
    client.post(
        "/api/notes",
        json={"title": "Midterm notes", "body": "Body", "course_id": course["id"]},
    )
    response = client.get("/api/search", params={"q": 'midterm OR "notes"'})
    assert response.status_code == 200
    assert response.json()["results"]


def test_api_search_supports_offset_and_total(
    client: TestClient, course_factory
) -> None:
    course = course_factory()
    for index in range(3):
        client.post(
            "/api/notes",
            json={
                "title": f"Pagination note {index}",
                "body": "paginationtoken shared body",
                "course_id": course["id"],
            },
        )

    first = client.get(
        "/api/search", params={"q": "paginationtoken", "limit": 1}
    ).json()
    second = client.get(
        "/api/search",
        params={"q": "paginationtoken", "limit": 1, "offset": 1},
    ).json()
    assert first["total"] == 3
    assert second["total"] == 3
    assert first["offset"] == 0
    assert second["offset"] == 1
    assert first["results"][0]["id"] != second["results"][0]["id"]


def test_api_search_falls_back_to_substrings(
    client: TestClient, course_factory
) -> None:
    course = course_factory()
    note = client.post(
        "/api/notes",
        json={
            "title": "Fallback note",
            "body": "supercalifragilistic phrase",
            "course_id": course["id"],
        },
    ).json()

    response = client.get("/api/search", params={"q": "califrag"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["fallback"] is True
    assert body["total"] == 1
    assert body["results"][0]["id"] == note["id"]
