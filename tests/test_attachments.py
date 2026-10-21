from __future__ import annotations

import base64

import pytest
from fastapi.testclient import TestClient

from kivora.core.context import AppContext
from kivora.models import Attachment

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9Zl1sAAAAASUVORK5CYII="
)
JPEG = base64.b64decode(
    "/9j/4AAQSkZJRgABAQAAAQABAAD/2wBDAAgGBgcGBQgHBwcJCQgKDBQNDAsLDBkSEw8UHRofHh0aHBwgJC4nICIsIxwcKDcpLDAxNDQ0Hyc5PTgyPC4zNDL/2wBDAQkJCQwLDBgNDRgyIRwhMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjIyMjL/wAARCAACAAIDASIAAhEBAxEB/8QAHwAAAQUBAQEBAQEAAAAAAAAAAAECAwQFBgcICQoL/8QAtRAAAgEDAwIEAwUFBAQAAAF9AQIDAAQRBRIhMUEGE1FhByJxFDKBkaEII0KxwRVS0fAkM2JyggkKFhcYGRolJicoKSo0NTY3ODk6Q0RFRkdISUpTVFVWV1hZWmNkZWZnaGlqc3R1dnd4eXqDhIWGh4iJipKTlJWWl5iZmqKjpKWmp6ipqrKztLW2t7i5usLDxMXGx8jJytLT1NXW19jZ2uHi4+Tl5ufo6erx8vP09fb3+Pn6/8QAHwEAAwEBAQEBAQEBAQAAAAAAAAECAwQFBgcICQoL/8QAtREAAgECBAQDBAcFBAQAAQJ3AAECAxEEBSExBhJBUQdhcRMiMoEIFEKRobHBCSMzUvAVYnLRChYkNOEl8RcYGRomJygpKjU2Nzg5OkNERUZHSElKU1RVVldYWVpjZGVmZ2hpanN0dXZ3eHl6goOEhYaHiImKkpOUlZaXmJmaoqOkpaanqKmqsrO0tba3uLm6wsPExcbHyMnK0tPU1dbX2Nna4uPk5ebn6Onq8vP09fb3+Pn6/9oADAMBAAIRAxEAPwDi6KKK+ZP3E//Z"
)


def _note(client: TestClient, title: str = "Attachment note") -> dict:
    response = client.post("/api/notes", json={"title": title})
    assert response.status_code == 201, response.text
    return response.json()


def test_upload_and_download_pdf(client: TestClient) -> None:
    note = _note(client)
    data = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
    response = client.post(
        f"/api/notes/{note['id']}/attachment",
        files={"file": ("paper.pdf", data, "application/pdf")},
    )
    assert response.status_code == 201, response.text
    attachment = response.json()
    assert attachment["mime"] == "application/pdf"
    assert attachment["preview_safe"] is True
    assert attachment["size_bytes"] == len(data)

    note_out = client.get(f"/api/notes/{note['id']}").json()
    assert note_out["attachment"]["id"] == attachment["id"]
    assert [item["id"] for item in note_out["attachments"]] == [
        attachment["id"]
    ]

    download = client.get(attachment["download_url"])
    assert download.status_code == 200
    assert download.content == data
    assert "attachment" in download.headers["content-disposition"]

    inline = client.get(f"{attachment['download_url']}?inline=1")
    assert inline.status_code == 200
    assert "inline" in inline.headers["content-disposition"]


def test_upload_png_and_text_files(client: TestClient) -> None:
    note = _note(client, "Images and text")
    png = client.post(
        f"/api/notes/{note['id']}/attachment",
        files={"file": ("pixel.png", PNG, "image/png")},
    )
    assert png.status_code == 201, png.text
    assert png.json()["mime"] == "image/png"
    client.delete(f"/api/notes/{note['id']}/attachment")

    text = client.post(
        f"/api/notes/{note['id']}/attachment",
        files={"file": ("notes.txt", b"plain text", "text/plain")},
    )
    assert text.status_code == 201, text.text
    assert text.json()["mime"] == "text/plain"
    client.delete(f"/api/notes/{note['id']}/attachment")

    markdown = client.post(
        f"/api/notes/{note['id']}/attachment",
        files={"file": ("notes.md", b"# Heading", "text/markdown")},
    )
    assert markdown.status_code == 201, markdown.text
    assert markdown.json()["mime"] == "text/markdown"


def test_upload_jpeg(client: TestClient) -> None:
    note = _note(client, "JPEG attachment")
    response = client.post(
        f"/api/notes/{note['id']}/attachment",
        files={"file": ("photo.jpg", JPEG, "image/jpeg")},
    )
    assert response.status_code == 201, response.text
    attachment = response.json()
    assert attachment["mime"] == "image/jpeg"
    assert attachment["preview_safe"] is True
    assert attachment["size_bytes"] == len(JPEG)


def test_multiple_attachments_per_note_and_per_file_delete(
    client: TestClient,
) -> None:
    note = _note(client)
    first = client.post(
        f"/api/notes/{note['id']}/attachment",
        files={"file": ("one.txt", b"one", "text/plain")},
    )
    assert first.status_code == 201
    second = client.post(
        f"/api/notes/{note['id']}/attachment",
        files={"file": ("two.txt", b"two", "text/plain")},
    )
    assert second.status_code == 201

    listed = client.get(f"/api/notes/{note['id']}/attachments")
    assert listed.status_code == 200
    assert [item["file_name"] for item in listed.json()] == ["one.txt", "two.txt"]

    note_out = client.get(f"/api/notes/{note['id']}").json()
    assert len(note_out["attachments"]) == 2
    assert note_out["attachment"]["id"] == first.json()["id"]

    assert (
        client.delete(f"/api/attachments/{first.json()['id']}").status_code
        == 204
    )
    remaining = client.get(f"/api/notes/{note['id']}/attachments").json()
    assert [item["id"] for item in remaining] == [second.json()["id"]]
    assert client.get(first.json()["download_url"]).status_code == 404


def test_attachment_limit_is_enforced(client: TestClient) -> None:
    note = _note(client, "Bounded attachments")
    for index in range(12):
        response = client.post(
            f"/api/notes/{note['id']}/attachment",
            files={"file": (f"file-{index}.txt", b"data", "text/plain")},
        )
        assert response.status_code == 201, response.text
    rejected = client.post(
        f"/api/notes/{note['id']}/attachment",
        files={"file": ("overflow.txt", b"data", "text/plain")},
    )
    assert rejected.status_code == 409
    assert rejected.json()["detail"]["code"] == "attachment_limit"


def test_unsupported_type_is_rejected(client: TestClient) -> None:
    note = _note(client)
    response = client.post(
        f"/api/notes/{note['id']}/attachment",
        files={
            "file": (
                "malware.exe",
                b"MZ\x90\x00" + b"\x00" * 64,
                "application/octet-stream",
            )
        },
    )
    assert response.status_code == 415
    assert response.json()["detail"]["code"] == "unsupported_attachment"


def test_oversized_attachment_is_rejected(client: TestClient) -> None:
    note = _note(client)
    oversized = b"%PDF-1.4\n" + b"0" * (10 * 1024 * 1024 + 1)
    response = client.post(
        f"/api/notes/{note['id']}/attachment",
        files={"file": ("huge.pdf", oversized, "application/pdf")},
    )
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "attachment_too_large"


def test_delete_all_attachments_legacy_endpoint(client: TestClient) -> None:
    note = _note(client)
    first = client.post(
        f"/api/notes/{note['id']}/attachment",
        files={"file": ("notes.txt", b"text", "text/plain")},
    ).json()
    second = client.post(
        f"/api/notes/{note['id']}/attachment",
        files={"file": ("more.txt", b"more text", "text/plain")},
    ).json()
    assert client.delete(f"/api/notes/{note['id']}/attachment").status_code == 204
    assert client.get(f"/api/notes/{note['id']}/attachment").status_code == 404
    assert client.get(f"/api/notes/{note['id']}/attachments").json() == []
    assert client.get(first["download_url"]).status_code == 404
    assert client.get(second["download_url"]).status_code == 404


def test_attachment_path_traversal_is_rejected(
    client: TestClient, app_context: AppContext
) -> None:
    note = _note(client)
    attachment = client.post(
        f"/api/notes/{note['id']}/attachment",
        files={"file": ("notes.txt", b"text", "text/plain")},
    ).json()

    with app_context.db.session() as session:
        stored = session.get(Attachment, attachment["id"])
        assert stored is not None
        stored.storage_path = "../../etc/passwd"
        session.commit()

    response = client.get(attachment["download_url"])
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "invalid_attachment_path"


@pytest.mark.parametrize(
    ("filename", "mime"),
    [("notes.txt", "text/plain"), ("notes.md", "text/markdown")],
)
def test_text_attachment_mime(
    client: TestClient, filename: str, mime: str
) -> None:
    note = _note(client)
    response = client.post(
        f"/api/notes/{note['id']}/attachment",
        files={"file": (filename, b"some text", mime)},
    )
    assert response.status_code == 201
    assert response.json()["mime"] == mime
