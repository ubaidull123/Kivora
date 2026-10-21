from __future__ import annotations

import json
import os
import re
import uuid

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.skipif(
    not os.environ.get("KIVORA_E2E_URL"),
    reason="Set KIVORA_E2E_URL to run the browser tests",
)

BASE_URL = os.environ.get("KIVORA_E2E_URL", "")


@pytest.fixture()
def cleanup_notes(page: Page):
    titles: list[str] = []
    yield titles
    notes = page.request.get(f"{BASE_URL}/api/notes").json()
    for note in notes:
        if note["title"] in titles:
            page.request.delete(f"{BASE_URL}/api/notes/{note['id']}")


def test_note_autosave_reload_search_and_home_link(
    page: Page, cleanup_notes: list[str]
) -> None:
    suffix = uuid.uuid4().hex[:8]
    title = f"Autosave note {suffix}"
    token = f"autosave{suffix}"
    body = (
        f"# Lecture notes\n\nThe key idea is {token}.\n\n"
        "- First point\n- Second point\n"
    )
    cleanup_notes.append(title)

    page.goto(f"{BASE_URL}/notes")
    page.get_by_role("button", name="New note").click()
    expect(page.get_by_label("Note title")).to_be_visible()
    note_id = page.url.rstrip("/").split("/")[-1]

    with page.expect_response(
        lambda response: response.url.endswith(f"/api/notes/{note_id}")
        and response.request.method == "PATCH"
    ) as title_response:
        page.get_by_label("Note title").fill(title)
    assert title_response.value.status == 200

    with page.expect_response(
        lambda response: response.url.endswith(f"/api/notes/{note_id}")
        and response.request.method == "PATCH"
    ) as body_response:
        page.get_by_label("Note body").fill(body)
    assert body_response.value.status == 200
    expect(page.get_by_text(re.compile(r"^Saved "))).to_be_visible(
        timeout=6_000
    )

    page.reload()
    expect(page.get_by_label("Note title")).to_have_value(title)
    expect(page.get_by_label("Note body")).to_have_value(body)

    page.goto(f"{BASE_URL}/search")
    search = page.get_by_role("main").get_by_label("Search")
    search.fill(token)
    expect(page.get_by_text(title).first).to_be_visible(timeout=10_000)
    page.get_by_text(title).first.click()
    expect(page.get_by_label("Note title")).to_have_value(title)

    page.get_by_role("link", name="Home").first.click()
    expect(page.get_by_text(title).first).to_be_visible(timeout=10_000)
    page.get_by_text(title).first.click()
    expect(page.get_by_label("Note title")).to_have_value(title)


def test_attachment_upload_preview_and_remove(
    page: Page, tmp_path, cleanup_notes: list[str]
) -> None:
    suffix = uuid.uuid4().hex[:8]
    title = f"Attachment note {suffix}"
    cleanup_notes.append(title)

    response = page.request.post(
        f"{BASE_URL}/api/notes",
        data=json.dumps({"title": title, "body": "A note with a file."}),
        headers={"Content-Type": "application/json"},
    )
    assert response.ok
    note_id = response.json()["id"]
    page.goto(f"{BASE_URL}/notes/{note_id}")

    pdf = tmp_path / "paper.pdf"
    pdf.write_bytes(
        b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"
    )
    page.locator('input[type="file"]').set_input_files(str(pdf))
    expect(page.get_by_text("paper.pdf")).to_be_visible(timeout=10_000)

    pdf_row = page.locator("li").filter(has_text="paper.pdf")
    pdf_row.locator("summary").click()
    expect(pdf_row.locator("iframe")).to_be_visible()

    text = tmp_path / "notes.txt"
    text.write_text("plain text from E2E", encoding="utf-8")
    page.locator('input[type="file"]').set_input_files(str(text))
    expect(page.get_by_text("notes.txt")).to_be_visible(timeout=10_000)
    text_row = page.locator("li").filter(has_text="notes.txt")
    text_row.locator("summary").click()
    expect(text_row.get_by_text("plain text from E2E")).to_be_visible()

    page.get_by_role("button", name="Remove paper.pdf").click()
    expect(page.get_by_text("paper.pdf")).to_have_count(0)
    expect(page.get_by_text("notes.txt")).to_be_visible()

    page.get_by_role("button", name="Remove notes.txt").click()
    expect(page.get_by_text("No files attached.")).to_be_visible(timeout=10_000)
