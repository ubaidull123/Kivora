from __future__ import annotations

import json
import os
import re
import uuid
from pathlib import Path

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.skipif(
    not os.environ.get("KIVORA_E2E_URL"),
    reason="Set KIVORA_E2E_URL to run the browser tests",
)

BASE_URL = os.environ.get("KIVORA_E2E_URL", "")
AXE_PATH = (
    Path(__file__).resolve().parents[2]
    / "web"
    / "node_modules"
    / "axe-core"
    / "axe.min.js"
)


def test_note_tags_editor_and_notes_filter(page: Page) -> None:
    suffix = uuid.uuid4().hex[:8]
    title = f"Tagged note {suffix}"
    page.goto(f"{BASE_URL}/notes")
    page.get_by_role("button", name="New note").click()
    page.get_by_label("Note title").fill(title)
    tag_input = page.get_by_label("Add a tag")
    tag_input.fill("biology")
    tag_input.press("Enter")
    tag_input.fill("exam prep")
    tag_input.press("Enter")
    expect(page.get_by_text("#biology")).to_be_visible()
    expect(page.get_by_text("#exam prep")).to_be_visible()
    expect(page.get_by_text(re.compile(r"^Saved "))).to_be_visible(timeout=8_000)

    page.reload()
    expect(page.get_by_text("#biology")).to_be_visible(timeout=10_000)
    page.goto(f"{BASE_URL}/notes")
    page.get_by_label("Filter notes by tag").select_option("biology")
    expect(page.get_by_text(title).first).to_be_visible()
    page.get_by_label("Filter notes by tag").select_option("exam prep")
    expect(page.get_by_text(title).first).to_be_visible()

    notes = page.request.get(f"{BASE_URL}/api/notes", params={"limit": 200}).json()
    for note in notes:
        if note["title"] == title:
            page.request.delete(f"{BASE_URL}/api/notes/{note['id']}")


def test_search_uses_server_pages_and_substring_fallback(page: Page) -> None:
    suffix = uuid.uuid4().hex[:8]
    token = f"pagination{suffix}"
    created: list[str] = []
    try:
        for index in range(16):
            note = page.request.post(
                f"{BASE_URL}/api/notes",
                data=json.dumps(
                    {
                        "title": f"Paged note {index:02d} {suffix}",
                        "body": f"{token} shared search body",
                    }
                ),
                headers={"Content-Type": "application/json"},
            )
            assert note.ok, note.text()
            created.append(note.json()["id"])

        page.goto(f"{BASE_URL}/search?q={token}")
        expect(page.get_by_text("1 / 2")).to_be_visible(timeout=10_000)
        page.get_by_role("button", name="Next page").click()
        expect(page.get_by_text("2 / 2")).to_be_visible()
        expect(page.get_by_text(f"Paged note 15 {suffix}")).to_be_visible()

        fallback = page.request.post(
            f"{BASE_URL}/api/notes",
            data=json.dumps(
                {
                    "title": f"Fallback note {suffix}",
                    "body": "supercalifragilistic fallback phrase",
                }
            ),
            headers={"Content-Type": "application/json"},
        )
        assert fallback.ok
        created.append(fallback.json()["id"])
        page.goto(f"{BASE_URL}/search?q=califrag")
        expect(
            page.get_by_text("No exact full-text matches", exact=False)
        ).to_be_visible(timeout=10_000)
        expect(page.get_by_text(f"Fallback note {suffix}").first).to_be_visible()
    finally:
        for note_id in created:
            page.request.delete(f"{BASE_URL}/api/notes/{note_id}")


def test_tags_and_search_have_no_axe_violations(page: Page) -> None:
    if not AXE_PATH.is_file():
        pytest.skip("axe-core is not installed in web/node_modules")
    page.add_init_script(path=str(AXE_PATH))
    page.goto(f"{BASE_URL}/notes")
    page.goto(f"{BASE_URL}/search?q=califrag")
    page.wait_for_timeout(400)
    violations = page.evaluate(
        """
        async () => {
          const result = await axe.run(document, {
            runOnly: { type: "tag", values: ["wcag2a", "wcag2aa"] },
          });
          return result.violations.map((violation) => ({
            id: violation.id,
            impact: violation.impact,
            help: violation.help,
          }));
        }
        """
    )
    assert not violations, violations
