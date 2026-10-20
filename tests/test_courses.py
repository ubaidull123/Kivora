from __future__ import annotations

from fastapi.testclient import TestClient

from kivora.core.context import AppContext
from kivora.models import Assignment, Note


def test_course_crud(client: TestClient, course_factory) -> None:
    assert client.get("/api/courses").json() == []

    course = course_factory()
    assert course["name"] == "CS 101"
    assert course["assignment_count"] == 0
    assert course["open_assignment_count"] == 0

    listed = client.get("/api/courses")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [course["id"]]

    fetched = client.get(f"/api/courses/{course['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["code"] == "CS 101"

    updated = client.patch(
        f"/api/courses/{course['id']}",
        json={
            "name": "CS 102",
            "code": "CS 102",
            "color": "#10B981",
            "description": "Data structures",
        },
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["name"] == "CS 102"
    assert body["color"] == "#10B981"
    assert body["description"] == "Data structures"

    deleted = client.delete(f"/api/courses/{course['id']}")
    assert deleted.status_code == 204
    assert client.get(f"/api/courses/{course['id']}").status_code == 404
    assert client.get("/api/courses").json() == []


def test_duplicate_course_name_is_rejected(
    client: TestClient, course_factory
) -> None:
    course_factory(name="CS 101")
    response = client.post("/api/courses", json={"name": "cs 101"})
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "duplicate_course"


def test_course_validation(client: TestClient) -> None:
    assert client.post("/api/courses", json={"name": ""}).status_code == 422
    assert client.post("/api/courses", json={"name": "   "}).status_code == 422
    assert (
        client.post(
            "/api/courses", json={"name": "Bad color", "color": "red"}
        ).status_code
        == 422
    )
    assert (
        client.post("/api/courses", json={"name": "x" * 121}).status_code == 422
    )


def test_course_counts(client: TestClient, course_factory, assignment_factory) -> None:
    course = course_factory()
    first = assignment_factory(course["id"], title="Problem set 1")
    assignment_factory(course["id"], title="Problem set 2")
    client.patch(
        f"/api/assignments/{first['id']}/status", json={"status": "done"}
    )

    updated = client.get(f"/api/courses/{course['id']}").json()
    assert updated["assignment_count"] == 2
    assert updated["open_assignment_count"] == 1


def test_course_delete_cascades_to_assignments_and_notes(
    client: TestClient,
    app_context: AppContext,
    course_factory,
    assignment_factory,
) -> None:
    course = course_factory()
    assignment = assignment_factory(course["id"])

    with app_context.db.session() as session:
        note = Note(
            course_id=course["id"],
            assignment_id=assignment["id"],
            title="Week 1 notes",
            body="Content",
        )
        session.add(note)
        session.commit()
        note_id = note.id

    assert client.delete(f"/api/courses/{course['id']}").status_code == 204
    assert client.get(f"/api/courses/{course['id']}").status_code == 404
    assert client.get("/api/assignments").json() == []

    with app_context.db.session() as session:
        stored_assignment = session.get(Assignment, assignment["id"])
        stored_note = session.get(Note, note_id)
        assert stored_assignment is not None
        assert stored_assignment.deleted_at is not None
        assert stored_note is not None
        assert stored_note.deleted_at is not None


def test_course_not_found(client: TestClient) -> None:
    assert client.get("/api/courses/missing").status_code == 404
    assert (
        client.patch("/api/courses/missing", json={"name": "x"}).status_code
        == 404
    )
    assert client.delete("/api/courses/missing").status_code == 404
