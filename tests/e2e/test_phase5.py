from __future__ import annotations

import io
import json
import os
import re
import uuid

import pytest
from playwright.sync_api import Page, expect
from pypdf import PdfReader

pytestmark = pytest.mark.skipif(
    not os.environ.get("KIVORA_E2E_URL"),
    reason="Set KIVORA_E2E_URL to run the browser tests",
)

BASE_URL = os.environ.get("KIVORA_E2E_URL", "")


def test_note_delete_requires_the_typed_title(page: Page) -> None:
    suffix = uuid.uuid4().hex[:8]
    title = f"Typed delete {suffix}"
    response = page.request.post(
        f"{BASE_URL}/api/notes",
        data=json.dumps({"title": title, "body": "Delete me safely."}),
        headers={"Content-Type": "application/json"},
    )
    assert response.ok
    note = response.json()

    page.goto(f"{BASE_URL}/notes/{note['id']}")
    page.get_by_role("button", name="Delete").click()
    dialog = page.get_by_role("dialog")
    expect(dialog).to_be_visible()
    confirm = dialog.get_by_role("button", name="Delete")
    expect(confirm).to_be_disabled()
    dialog.get_by_label(re.compile("Type")).fill(title)
    expect(confirm).to_be_enabled()
    confirm.click()

    expect(page).to_have_url(re.compile(r"/notes$"), timeout=10_000)
    assert page.request.get(f"{BASE_URL}/api/notes/{note['id']}").status == 404


def test_data_settings_import_and_backup(page: Page, tmp_path) -> None:
    suffix = uuid.uuid4().hex[:8]
    course_name = f"Imported course {suffix}"
    import_file = tmp_path / "phase5-import.json"
    import_file.write_text(
        json.dumps(
            {
                "format": "kivora-export",
                "version": 1,
                "courses": [{"name": course_name}],
                "assignments": [
                    {
                        "course_name": course_name,
                        "title": f"Imported assignment {suffix}",
                        "due_at": "2026-12-01",
                    }
                ],
                "notes": [],
            }
        ),
        encoding="utf-8",
    )

    page.goto(f"{BASE_URL}/settings")
    expect(page.get_by_text("Data & backups")).to_be_visible(timeout=10_000)
    page.get_by_label("Import file").set_input_files(str(import_file))
    page.get_by_role("button", name="Import", exact=True).click()
    expect(page.get_by_text("Import complete")).to_be_visible(timeout=10_000)

    courses = page.request.get(f"{BASE_URL}/api/courses").json()
    assert any(course["name"] == course_name for course in courses)

    page.get_by_role("button", name="Back up now").click()
    expect(page.get_by_text("Backup created")).to_be_visible(timeout=15_000)
    summary = page.request.get(f"{BASE_URL}/api/data/summary").json()
    assert summary["backups"]


def test_pdf_unicode_font_is_available(page: Page) -> None:
    response = page.request.post(
        f"{BASE_URL}/api/artifacts",
        data=json.dumps(
            {
                "title": "Unicode PDF",
                "format": "pdf",
                "blocks": [
                    {"type": "paragraph", "text": "Привет, Καλημέρα, Grüße"}
                ],
            }
        ),
        headers={"Content-Type": "application/json"},
    )
    assert response.ok
    artifact = response.json()
    assert artifact["validation"]["ok"] is True
    download = page.request.get(f"{BASE_URL}{artifact['download_url']}")
    assert download.ok
    text = PdfReader(io.BytesIO(download.body())).pages[0].extract_text() or ""
    assert "Привет" in text


def test_artifact_delete_and_activity_page(page: Page) -> None:
    suffix = uuid.uuid4().hex[:8]
    title = f"Activity artifact {suffix}"
    response = page.request.post(
        f"{BASE_URL}/api/artifacts",
        data=json.dumps({"title": title, "format": "md", "prompt": "activity"}),
        headers={"Content-Type": "application/json"},
    )
    assert response.ok
    artifact = response.json()

    page.goto(f"{BASE_URL}/activity")
    page.get_by_role("button", name="Files").click()
    expect(page.get_by_text(title)).to_be_visible(timeout=10_000)

    page.goto(f"{BASE_URL}/artifacts")
    page.get_by_role("button", name=f"Delete {title}").click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_label(re.compile("Type")).fill(title)
    dialog.get_by_role("button", name="Delete").click()
    expect(page.get_by_text(title)).to_have_count(0, timeout=10_000)
    assert page.request.get(f"{BASE_URL}/api/artifacts/{artifact['id']}").status == 404
