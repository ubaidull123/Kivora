from __future__ import annotations

import base64

import pytest
from fastapi.testclient import TestClient

from kivora.core.context import AppContext
from kivora.models import Attachment

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAusB9Y9Zl1sAAAAASUVORK5CYII="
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


def test_only_one_attachment_per_note(client: TestClient) -> None:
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
    assert second.status_code == 409
    assert second.json()["detail"]["code"] == "attachment_exists"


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


def test_delete_attachment(client: TestClient) -> None:
    note = _note(client)
    attachment = client.post(
        f"/api/notes/{note['id']}/attachment",
        files={"file": ("notes.txt", b"text", "text/plain")},
    ).json()
    assert client.delete(f"/api/notes/{note['id']}/attachment").status_code == 204
    assert client.get(f"/api/notes/{note['id']}/attachment").status_code == 404
    assert client.get(attachment["download_url"]).status_code == 404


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
