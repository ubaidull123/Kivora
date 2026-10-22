from __future__ import annotations

import io
import json
import os
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from kivora.core.context import AppContext
from kivora.models import AgentRun, Course, Note
from kivora.services import data as data_service


def _seed(client: TestClient, course_factory, assignment_factory) -> dict:
    course = course_factory(name="Data 101")
    assignment = assignment_factory(
        course["id"],
        title="Export essay",
        due_at=(datetime.now(UTC) + timedelta(days=3)).isoformat(),
        checklist=["Read", "Draft"],
    )
    note = client.post(
        "/api/notes",
        json={
            "title": "Export note",
            "body": "A note that should survive export and import.",
            "course_id": course["id"],
            "assignment_id": assignment["id"],
            "tags": ["export", "roundtrip"],
        },
    ).json()
    return {"course": course, "assignment": assignment, "note": note}


def test_export_json_csv_and_zip(client: TestClient, course_factory, assignment_factory) -> None:
    seeded = _seed(client, course_factory, assignment_factory)
    artifact = client.post(
        "/api/artifacts",
        json={"title": "Export artifact", "format": "md", "prompt": "export"},
    )
    assert artifact.status_code == 201
    attachment = client.post(
        f"/api/notes/{seeded['note']['id']}/attachment",
        files={"file": ("export.txt", b"attachment bytes", "text/plain")},
    )
    assert attachment.status_code == 201
    second_attachment = client.post(
        f"/api/notes/{seeded['note']['id']}/attachment",
        files={"file": ("second.md", b"# second", "text/markdown")},
    )
    assert second_attachment.status_code == 201

    response = client.get("/api/data/export/json")
    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    payload = response.json()
    assert payload["format"] == "kivora-export"
    assert payload["counts"]["courses"] >= 1
    exported_note = next(
        note for note in payload["notes"] if note["id"] == seeded["note"]["id"]
    )
    assert [item["file_name"] for item in exported_note["attachments"]] == [
        "export.txt",
        "second.md",
    ]
    assert exported_note["tags"] == ["export", "roundtrip"]
    assert payload["counts"]["attachments"] == 2
    assert "api_key" not in json.dumps(payload).lower()

    csv_response = client.get("/api/data/export/csv")
    assert csv_response.status_code == 200
    assert "text/csv" in csv_response.headers["content-type"]
    assert "Export essay" in csv_response.text

    zip_response = client.get("/api/data/export/zip")
    assert zip_response.status_code == 200
    with zipfile.ZipFile(io.BytesIO(zip_response.content)) as archive:
        names = set(archive.namelist())
        assert {"manifest.json", "data.json", "config.json", "README.txt"} <= names
        assert "assignments.csv" in names
        assert any(name.startswith("artifacts/") for name in names)
        attachment_names = [
            name for name in names if name.startswith("attachments/")
        ]
        assert len(attachment_names) == 2
        assert not any(name.endswith("kivora.db") for name in names)


def test_import_json_round_trip_into_a_new_workspace(
    client: TestClient, course_factory, assignment_factory, tmp_path: Path
) -> None:
    _seed(client, course_factory, assignment_factory)
    exported = client.get("/api/data/export/json").content

    target = AppContext.create(data_dir=tmp_path / "target")
    try:
        result = data_service.import_json(target, exported, dry_run=False)
        assert result.courses_created == 1
        assert result.assignments_created == 1
        assert result.notes_created == 1
        from kivora.models import Assignment

        with target.db.session() as session:
            course = session.scalar(select(Course))
            assignment = session.scalar(select(Assignment))
            note = session.scalar(select(Note))
            assert course is not None and course.name == "Data 101"
            assert assignment is not None and assignment.title == "Export essay"
            assert note is not None and note.title == "Export note"
            assert note.course_id == course.id
            assert note.assignment_id == assignment.id
            assert note.tags == ["export", "roundtrip"]
    finally:
        target.close()


def test_import_csv_creates_a_course_and_assignment(
    client: TestClient, tmp_path: Path
) -> None:
    csv_data = (
        b"courseName,courseCode,title,description,dueAt,status,priority,checklist\n"
        b"History 201,HIST201,Reading response,Read chapter 4,2026-11-01,doing,high,Read;Write\n"
    )
    target = AppContext.create(data_dir=tmp_path / "csv-target")
    try:
        result = data_service.import_assignments_csv(
            target, csv_data, dry_run=False
        )
        assert result.courses_created == 1
        assert result.assignments_created == 1
        assert result.checklist_created == 2
        with target.db.session() as session:
            course = session.scalar(select(Course))
            assert course is not None and course.code == "HIST201"
            from kivora.models import Assignment

            assignment = session.scalar(select(Assignment))
            assert assignment is not None and assignment.status == "doing"
            assert assignment.due_at.hour == 23
    finally:
        target.close()


def test_import_errors_do_not_partially_write(
    client: TestClient, tmp_path: Path
) -> None:
    payload = {
        "courses": [{"name": "Partial"}],
        "assignments": [
            {
                "course_name": "Partial",
                "title": "Bad date",
                "due_at": "not-a-date",
            }
        ],
    }
    target = AppContext.create(data_dir=tmp_path / "bad-target")
    try:
        with pytest.raises(data_service.DataImportError) as exc_info:
            data_service.import_json(
                target, json.dumps(payload).encode(), dry_run=False
            )
        assert exc_info.value.errors
        with target.db.session() as session:
            assert session.scalar(select(Course)) is None
    finally:
        target.close()


def test_backup_and_restore(
    client: TestClient, course_factory, assignment_factory
) -> None:
    seeded = _seed(client, course_factory, assignment_factory)
    backup = client.post("/api/data/backup")
    assert backup.status_code == 201, backup.text
    backup_body = backup.json()
    downloaded = client.get(backup_body["download_url"])
    assert downloaded.status_code == 200
    assert downloaded.content[:2] == b"PK"

    assert client.delete(f"/api/notes/{seeded['note']['id']}").status_code == 204
    assert client.get(f"/api/notes/{seeded['note']['id']}").status_code == 404

    restored = client.post(
        "/api/data/restore",
        files={
            "file": (
                "backup.zip",
                downloaded.content,
                "application/zip",
            )
        },
    )
    assert restored.status_code == 200, restored.text
    assert restored.json()["restored"] is True
    assert client.get(f"/api/notes/{seeded['note']['id']}").status_code == 200


def test_backup_rejects_path_traversal_entries(client: TestClient) -> None:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "manifest.json",
            json.dumps({"kind": "kivora-backup", "format_version": 1}),
        )
        archive.writestr("../outside.txt", "nope")
    response = client.post(
        "/api/data/restore",
        files={"file": ("unsafe.zip", buffer.getvalue(), "application/zip")},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_backup"


def test_backup_rejects_a_non_backup_zip(client: TestClient) -> None:
    export_zip = client.get("/api/data/export/zip").content
    response = client.post(
        "/api/data/restore",
        files={"file": ("export.zip", export_zip, "application/zip")},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "invalid_backup"


def test_reset_requires_the_exact_phrase_and_clears_data(
    client: TestClient, course_factory
) -> None:
    course_factory(name="Reset course")
    rejected = client.post("/api/data/reset", json={"confirmation": "delete"})
    assert rejected.status_code == 422
    assert rejected.json()["detail"]["code"] == "reset_confirmation_required"

    reset = client.post(
        "/api/data/reset",
        json={"confirmation": data_service.RESET_PHRASE},
    )
    assert reset.status_code == 200, reset.text
    assert reset.json()["counts"]["courses"] == 0
    assert client.get("/api/courses").json() == []


def test_partial_unique_indexes_reject_active_duplicates(
    app_context: AppContext, course_factory
) -> None:
    existing = course_factory(name="Unique course")
    with app_context.db.session() as session:
        session.add(Course(name="Unique course"))
        with pytest.raises(IntegrityError):
            session.commit()
        session.rollback()
    assert existing["name"] == "Unique course"


def test_artifact_delete_removes_the_file(client: TestClient) -> None:
    created = client.post(
        "/api/artifacts",
        json={"title": "Delete me", "format": "md", "prompt": "short"},
    )
    assert created.status_code == 201
    artifact = created.json()
    assert client.delete(f"/api/artifacts/{artifact['id']}").status_code == 204
    assert client.get(f"/api/artifacts/{artifact['id']}").status_code == 404
    assert artifact["id"] not in {
        item["id"] for item in client.get("/api/artifacts").json()
    }


def test_audit_endpoint_returns_agent_and_artifact_activity(
    client: TestClient, course_factory
) -> None:
    course_factory(name="Audit course")
    client.post(
        "/api/artifacts",
        json={"title": "Audit file", "format": "md", "prompt": "audit"},
    )
    response = client.get("/api/audit")
    assert response.status_code == 200
    body = response.json()
    assert "runs" in body
    assert any(item["title"] == "Audit file" for item in body["artifacts"])


def test_audit_filters_by_agent_status_and_date(
    client: TestClient, app_context: AppContext
) -> None:
    now = datetime.now(UTC)
    with app_context.db.session() as session:
        session.add_all(
            [
                AgentRun(
                    agent_type="summarize",
                    prompt_hash="a" * 64,
                    status="ok",
                    started_at=now,
                    finished_at=now,
                ),
                AgentRun(
                    agent_type="breakdown",
                    prompt_hash="b" * 64,
                    status="error",
                    error_code="provider_error",
                    started_at=now,
                    finished_at=now,
                ),
                AgentRun(
                    agent_type="summarize",
                    prompt_hash="c" * 64,
                    status="ok",
                    started_at=now - timedelta(days=40),
                    finished_at=now - timedelta(days=40),
                ),
            ]
        )
        session.commit()

    response = client.get(
        "/api/audit",
        params={"agent_type": "summarize", "status": "ok", "days": 7},
    )
    assert response.status_code == 200, response.text
    runs = response.json()["runs"]
    assert len(runs) == 1
    assert runs[0]["agent_type"] == "summarize"
    assert runs[0]["status"] == "ok"

    errors = client.get(
        "/api/audit", params={"agent_type": "breakdown", "status": "error"}
    ).json()["runs"]
    assert len(errors) == 1
    assert errors[0]["error_code"] == "provider_error"

    assert client.get("/api/audit", params={"days": 0}).status_code == 422


def test_json_export_with_files_round_trips_attachments_artifacts_and_summaries(
    client: TestClient,
    app_context: AppContext,
    course_factory,
    assignment_factory,
    tmp_path: Path,
) -> None:
    from kivora.models import Artifact, Attachment, NoteSummaryRecord

    seeded = _seed(client, course_factory, assignment_factory)
    upload = client.post(
        f"/api/notes/{seeded['note']['id']}/attachment",
        files={"file": ("portable.txt", b"portable bytes", "text/plain")},
    )
    assert upload.status_code == 201
    artifact = client.post(
        "/api/artifacts",
        json={"title": "Portable artifact", "format": "md", "prompt": "portable"},
    )
    assert artifact.status_code == 201
    with app_context.db.session() as session:
        session.add(
            NoteSummaryRecord(
                note_id=seeded["note"]["id"],
                summary="- Portable summary",
                source_version=1,
            )
        )
        session.commit()

    exported = client.get(
        "/api/data/export/json", params={"include_files": "true"}
    )
    assert exported.status_code == 200, exported.text
    payload = exported.json()
    assert payload["files_included"] is True
    exported_note = next(
        note for note in payload["notes"] if note["id"] == seeded["note"]["id"]
    )
    assert exported_note["attachments"][0]["content_base64"]
    exported_artifact = next(
        item for item in payload["artifacts"] if item["title"] == "Portable artifact"
    )
    assert exported_artifact["content_base64"]
    assert exported_note["summaries"][0]["summary"] == "- Portable summary"

    target = AppContext.create(data_dir=tmp_path / "portable-target")
    try:
        result = data_service.import_json(target, exported.content, dry_run=False)
        assert result.attachments_created == 1
        assert result.artifacts_created == 1
        assert result.summaries_created == 1
        with target.db.session() as session:
            note = session.scalar(select(Note))
            assert note is not None
            attachment = session.scalar(
                select(Attachment).where(Attachment.note_id == note.id)
            )
            assert attachment is not None
            assert (target.paths.attachments / attachment.storage_path).read_bytes() == b"portable bytes"
            imported_artifact = session.scalar(select(Artifact))
            assert imported_artifact is not None
            assert imported_artifact.storage_path
            assert (target.paths.artifacts / imported_artifact.storage_path).is_file()
            summary = session.scalar(
                select(NoteSummaryRecord).where(NoteSummaryRecord.note_id == note.id)
            )
            assert summary is not None
            assert summary.summary == "- Portable summary"
    finally:
        target.close()


def test_backup_retention_and_delete(client: TestClient) -> None:
    update = client.put("/api/config", json={"backup_keep": 2})
    assert update.status_code == 200, update.text
    names = []
    for _ in range(3):
        backup = client.post("/api/data/backup")
        assert backup.status_code == 201, backup.text
        names.append(backup.json()["name"])
    listed = client.get("/api/data/backups").json()
    assert len(listed) == 2
    assert names[0] not in {item["name"] for item in listed}
    assert {item["name"] for item in listed} == set(names[1:])

    target = names[-1]
    assert client.delete(f"/api/data/backups/{target}").status_code == 204
    assert client.get(f"/api/data/backups/{target}").status_code == 404
    assert client.delete(f"/api/data/backups/{target}").status_code == 404


def test_automatic_backup_runs_at_most_once_per_day(
    client: TestClient, app_context: AppContext
) -> None:
    response = client.put("/api/config", json={"backup_auto": True})
    assert response.status_code == 200, response.text
    first = data_service.maybe_auto_backup(app_context)
    assert first is not None
    assert data_service.maybe_auto_backup(app_context) is None

    backups = sorted(
        app_context.paths.backups.glob("kivora-backup-*.zip"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    old = backups[0].stat().st_mtime - (25 * 60 * 60)
    os.utime(backups[0], (old, old))
    second = data_service.maybe_auto_backup(app_context)
    assert second is not None


def test_startup_creates_only_one_automatic_backup(tmp_path: Path) -> None:
    from kivora.api.app import create_app

    context = AppContext.create(data_dir=tmp_path / "auto-start")
    try:
        context.config_store.update({"backup_auto": True})
        create_app(context)
        backups = list(context.paths.backups.glob("kivora-backup-*.zip"))
        assert len(backups) == 1

        create_app(context)
        assert len(list(context.paths.backups.glob("kivora-backup-*.zip"))) == 1
    finally:
        context.close()
