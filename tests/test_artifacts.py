from __future__ import annotations

import io

from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfReader

from kivora.core.context import AppContext
from kivora.models import Artifact


def test_generates_and_downloads_every_phase_zero_format(
    client: TestClient,
) -> None:
    for format_name in ("md", "html", "json", "csv", "docx", "pdf"):
        response = client.post(
            "/api/artifacts",
            json={
                "title": f"Phase 0 {format_name}",
                "format": format_name,
                "prompt": "A short report created from the Kivora workspace.",
            },
        )
        assert response.status_code == 201, response.text
        artifact = response.json()
        assert artifact["validation"]["ok"] is True
        assert artifact["size_bytes"] > 0
        assert artifact["download_url"].endswith("/download")

        download = client.get(artifact["download_url"])
        assert download.status_code == 200
        assert download.headers["content-disposition"].startswith("attachment;")
        assert download.content

        if format_name == "docx":
            document = Document(io.BytesIO(download.content))
            assert any(p.text.strip() for p in document.paragraphs)
            assert document.core_properties.title
        if format_name == "pdf":
            reader = PdfReader(io.BytesIO(download.content))
            assert len(reader.pages) >= 1
            assert (reader.pages[0].extract_text() or "").strip()


def test_lists_artifacts(client: TestClient) -> None:
    created = client.post(
        "/api/artifacts",
        json={"title": "Listed file", "format": "md", "prompt": "Hello"},
    ).json()
    response = client.get("/api/artifacts")
    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [created["id"]]


def test_unknown_format_is_rejected(client: TestClient) -> None:
    response = client.post(
        "/api/artifacts",
        json={"title": "Nope", "format": "exe", "prompt": "Nope"},
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unknown_format"


def test_download_rejects_paths_outside_the_data_folder(
    client: TestClient, app_context: AppContext
) -> None:
    created = client.post(
        "/api/artifacts",
        json={"title": "Safe file", "format": "md", "prompt": "Hello"},
    ).json()

    with app_context.db.session() as session:
        artifact = session.get(Artifact, created["id"])
        assert artifact is not None
        artifact.storage_path = "../../etc/passwd"
        session.commit()

    response = client.get(f"/api/artifacts/{created['id']}/download")
    assert response.status_code == 403


def test_missing_artifact_returns_404(client: TestClient) -> None:
    assert client.get("/api/artifacts/does-not-exist").status_code == 404
    assert client.get("/api/artifacts/does-not-exist/download").status_code == 404
