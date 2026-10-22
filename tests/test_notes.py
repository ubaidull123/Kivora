from __future__ import annotations

from fastapi.testclient import TestClient

from kivora.core.context import AppContext
from kivora.models import Attachment, Note


def test_note_crud_and_autosave_versioning(
    client: TestClient, course_factory
) -> None:
    course = course_factory()
    created = client.post(
        "/api/notes",
        json={
            "title": "Week 1",
            "body": "# Lecture 1\n\nWhat is computation?",
            "course_id": course["id"],
        },
    )
    assert created.status_code == 201, created.text
    note = created.json()
    assert note["title"] == "Week 1"
    assert note["version"] == 1
    assert note["course_name"] == "CS 101"
    assert note["attachment"] is None
    assert note["attachments"] == []

    updated = client.patch(
        f"/api/notes/{note['id']}",
        json={
            "title": "Week 1 — revised",
            "body": "A longer body with new content.",
            "version": note["version"],
        },
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["version"] == 2
    assert body["body"] == "A longer body with new content."
    assert body["body_bytes"] == len(body["body"].encode("utf-8"))

    stale = client.patch(
        f"/api/notes/{note['id']}",
        json={"body": "stale write", "version": note["version"]},
    )
    assert stale.status_code == 409
    detail = stale.json()["detail"]
    assert detail["code"] == "stale_note"
    assert detail["server_version"] == 2
    assert detail["server_body"] == "A longer body with new content."

    listed = client.get("/api/notes").json()
    assert [item["id"] for item in listed] == [note["id"]]

    assert client.delete(f"/api/notes/{note['id']}").status_code == 204
    assert client.get(f"/api/notes/{note['id']}").status_code == 404
    assert client.get("/api/notes").json() == []


def test_note_links_to_course_and_assignment(
    client: TestClient, course_factory, assignment_factory
) -> None:
    course = course_factory()
    assignment = assignment_factory(course["id"], title="Problem set 1")

    created = client.post(
        "/api/notes",
        json={
            "title": "Problem set working notes",
            "body": "Draft",
            "assignment_id": assignment["id"],
        },
    )
    assert created.status_code == 201, created.text
    note = created.json()
    assert note["course_id"] == course["id"]
    assert note["assignment_title"] == "Problem set 1"

    by_course = client.get(
        "/api/notes", params={"course_id": course["id"]}
    ).json()
    assert [item["id"] for item in by_course] == [note["id"]]

    by_assignment = client.get(
        "/api/notes", params={"assignment_id": assignment["id"]}
    ).json()
    assert [item["id"] for item in by_assignment] == [note["id"]]

    cleared = client.patch(
        f"/api/notes/{note['id']}",
        json={"course_id": None, "assignment_id": None, "version": note["version"]},
    )
    assert cleared.status_code == 200
    assert cleared.json()["course_id"] is None
    assert cleared.json()["assignment_id"] is None


def test_note_validation(
    client: TestClient, course_factory, assignment_factory
) -> None:
    course = course_factory()
    other_course = course_factory(name="PHIL 210")
    assignment = assignment_factory(course["id"])

    too_large = client.post(
        "/api/notes",
        json={"title": "Big", "body": "x" * 1_048_577},
    )
    assert too_large.status_code == 413
    assert too_large.json()["detail"]["code"] == "note_too_large"

    unknown_course = client.post(
        "/api/notes", json={"title": "Orphan", "course_id": "missing"}
    )
    assert unknown_course.status_code == 422
    assert unknown_course.json()["detail"]["code"] == "invalid_note"

    mismatched = client.post(
        "/api/notes",
        json={
            "title": "Mismatch",
            "course_id": other_course["id"],
            "assignment_id": assignment["id"],
        },
    )
    assert mismatched.status_code == 422

    note = client.post("/api/notes", json={"title": "Valid"}).json()
    empty_title = client.patch(
        f"/api/notes/{note['id']}",
        json={"title": "   ", "version": note["version"]},
    )
    assert empty_title.status_code == 422

    missing_version = client.patch(
        f"/api/notes/{note['id']}", json={"body": "no version"}
    )
    assert missing_version.status_code == 422


def test_deleting_a_note_removes_its_attachment(
    client: TestClient, app_context: AppContext
) -> None:
    note = client.post("/api/notes", json={"title": "Attachment note"}).json()
    uploads = []
    for name in ("paper.pdf", "second.txt"):
        upload = client.post(
            f"/api/notes/{note['id']}/attachment",
            files={
                "file": (
                    name,
                    b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
                    if name.endswith(".pdf")
                    else b"second file",
                    "application/pdf" if name.endswith(".pdf") else "text/plain",
                )
            },
        )
        assert upload.status_code == 201, upload.text
        uploads.append(upload.json())
    matches = {
        attachment["id"]: list(
            app_context.paths.attachments.glob(f"{attachment['id']}*")
        )
        for attachment in uploads
    }
    assert all(matches.values())

    assert client.delete(f"/api/notes/{note['id']}").status_code == 204
    for attachment in uploads:
        assert not matches[attachment["id"]][0].exists()
    with app_context.db.session() as session:
        for attachment in uploads:
            assert session.get(Attachment, attachment["id"]) is None
        stored_note = session.get(Note, note["id"])
        assert stored_note is not None
        assert stored_note.deleted_at is not None


def test_dashboard_recent_notes_use_the_note_api(
    client: TestClient, course_factory
) -> None:
    course = course_factory()
    note = client.post(
        "/api/notes",
        json={
            "title": "Recent note",
            "body": "Something worth remembering.",
            "course_id": course["id"],
        },
    ).json()

    dashboard = client.get("/api/dashboard").json()
    assert dashboard["recent_notes"][0]["id"] == note["id"]
    assert dashboard["recent_notes"][0]["course_name"] == "CS 101"


def test_note_tags_are_normalized_and_returned(client: TestClient) -> None:
    created = client.post(
        "/api/notes",
        json={
            "title": "Tagged note",
            "body": "Body",
            "tags": [" Biology ", "exam", "biology", "Exam prep"],
        },
    )
    assert created.status_code == 201, created.text
    note = created.json()
    assert note["tags"] == ["Biology", "exam", "Exam prep"]

    listed = client.get("/api/notes").json()
    assert listed[0]["tags"] == ["Biology", "exam", "Exam prep"]

    updated = client.patch(
        f"/api/notes/{note['id']}",
        json={"tags": ["review"], "version": note["version"]},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["tags"] == ["review"]

    too_many = client.post(
        "/api/notes",
        json={"title": "Too many", "tags": [f"tag-{index}" for index in range(9)]},
    )
    assert too_many.status_code == 422

    too_long = client.post(
        "/api/notes",
        json={"title": "Too long", "tags": ["x" * 25]},
    )
    assert too_long.status_code == 422
