from __future__ import annotations

import os
import re

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.skipif(
    not os.environ.get("KIVORA_E2E_URL"),
    reason="Set KIVORA_E2E_URL to run the browser tests",
)

BASE_URL = os.environ.get("KIVORA_E2E_URL", "")


def test_automatic_backup_setting_and_typed_delete(page: Page) -> None:
    backup = page.request.post(f"{BASE_URL}/api/data/backup")
    assert backup.ok
    name = backup.json()["name"]

    page.goto(f"{BASE_URL}/settings")
    expect(page.get_by_text("Data & backups")).to_be_visible(timeout=10_000)

    toggle = page.get_by_role(
        "checkbox", name=re.compile("Automatic safety backup")
    )
    expect(toggle).not_to_be_checked()
    toggle.click()
    expect(toggle).to_be_checked()
    expect(page.get_by_text("Backup setting updated")).to_be_visible()

    toggle.click()
    expect(toggle).not_to_be_checked()

    page.get_by_role("button", name=f"Delete backup {name}").click()
    dialog = page.get_by_role("dialog")
    expect(dialog).to_be_visible()
    confirm = dialog.get_by_role("button", name="Delete backup")
    expect(confirm).to_be_disabled()
    dialog.get_by_label(re.compile("Type")).fill("DELETE")
    expect(confirm).to_be_enabled()
    confirm.click()

    expect(page.get_by_text("Backup deleted")).to_be_visible(timeout=10_000)
    expect(
        page.get_by_role("button", name=f"Delete backup {name}")
    ).to_have_count(0)
    names = {
        item["name"]
        for item in page.request.get(f"{BASE_URL}/api/data/backups").json()
    }
    assert name not in names
