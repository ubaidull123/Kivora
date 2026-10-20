from __future__ import annotations

import os
import re

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.skipif(
    not os.environ.get("KIVORA_E2E_URL"),
    reason="Set KIVORA_E2E_URL to run the browser tests",
)


def test_home_creates_a_real_file(page: Page) -> None:
    base_url = os.environ["KIVORA_E2E_URL"]
    page.goto(base_url)

    expect(
        page.get_by_role("heading", name=re.compile("Good to see you"))
    ).to_be_visible()
    expect(page.get_by_text("Create a real file")).to_be_visible()

    page.get_by_role("button", name="Create file").click()
    expect(page.get_by_role("link", name="Download", exact=True)).to_be_visible(
        timeout=15_000
    )
    expect(page.get_by_text("validation passed")).to_be_visible()


def test_settings_page_has_profile_and_ai(page: Page) -> None:
    base_url = os.environ["KIVORA_E2E_URL"]
    page.goto(base_url)

    page.get_by_role("link", name="Settings").first.click()
    expect(
        page.get_by_role("heading", name="Everything stays on this device.")
    ).to_be_visible()
    expect(page.get_by_text("AI provider")).to_be_visible()
    expect(page.get_by_text("Local data")).to_be_visible()
