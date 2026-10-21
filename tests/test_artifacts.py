from __future__ import annotations

import ast
import io
import zipfile

import nbformat
from docx import Document
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from pptx import Presentation
from pypdf import PdfReader

from kivora.core.context import AppContext
from kivora.models import Artifact

SAMPLE_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 300 120">'
    '<rect width="300" height="120" fill="#ffffff"/>'
    '<text x="10" y="40" font-family="Helvetica">Assignment to file</text>'
    "</svg>"
)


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


def test_pdf_uses_the_bundled_unicode_font(client: TestClient) -> None:
    response = client.post(
        "/api/artifacts",
        json={
            "title": "Unicode notes",
            "format": "pdf",
            "blocks": [
                {
                    "type": "paragraph",
                    "text": "Привет, Καλημέρα, Grüße, café.",
                }
            ],
        },
    )
    assert response.status_code == 201, response.text
    assert response.json()["validation"]["ok"] is True
    download = client.get(response.json()["download_url"])
    text = PdfReader(io.BytesIO(download.content)).pages[0].extract_text() or ""
    assert "Привет" in text
    assert "Καλημέρα" in text


def test_generates_and_downloads_every_phase_three_format(
    client: TestClient,
) -> None:
    formats = (
        "pptx",
        "xlsx",
        "ipynb",
        "py",
        "js",
        "ts",
        "sql",
        "zip",
        "svg",
        "mermaid",
    )
    for format_name in formats:
        payload = {
            "title": f"Phase 3 {format_name}",
            "format": format_name,
            "prompt": "Create a small deliverable from the current workspace.",
        }
        if format_name == "mermaid":
            payload["options"] = {
                "svg": SAMPLE_SVG,
                "source": "graph TD; A[Assignment] --> B[File];",
            }

        response = client.post("/api/artifacts", json=payload)
        assert response.status_code == 201, (format_name, response.text)
        artifact = response.json()
        assert artifact["validation"]["ok"] is True
        assert artifact["size_bytes"] > 0

        download = client.get(artifact["download_url"])
        assert download.status_code == 200
        content = download.content
        assert content

        if format_name == "pptx":
            presentation = Presentation(io.BytesIO(content))
            assert len(presentation.slides) >= 1
        elif format_name == "xlsx":
            workbook = load_workbook(io.BytesIO(content), read_only=True)
            assert len(workbook.sheetnames) >= 1
        elif format_name == "ipynb":
            notebook = nbformat.reads(content.decode("utf-8"), as_version=4)
            nbformat.validate(notebook)
            assert len(notebook.cells) >= 1
        elif format_name == "py":
            ast.parse(content.decode("utf-8"))
        elif format_name == "zip":
            with zipfile.ZipFile(io.BytesIO(content)) as archive:
                assert archive.namelist()
                assert archive.testzip() is None
        elif format_name in {"svg", "mermaid"}:
            assert b"<svg" in content


def test_mermaid_requires_a_rendered_svg(client: TestClient) -> None:
    response = client.post(
        "/api/artifacts",
        json={
            "title": "Unrendered diagram",
            "format": "mermaid",
            "prompt": "graph TD; A-->B;",
        },
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "validation_failed"


def test_formats_list_includes_every_phase_three_format(
    client: TestClient,
) -> None:
    formats = {
        item["format"]
        for item in client.get("/api/artifacts/formats").json()
    }
    assert {
        "md",
        "html",
        "json",
        "csv",
        "docx",
        "pdf",
        "pptx",
        "xlsx",
        "ipynb",
        "py",
        "js",
        "ts",
        "sql",
        "zip",
        "mermaid",
        "svg",
    } <= formats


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
