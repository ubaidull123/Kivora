"""Phase 18: the retractable shell, always-on Agent, and calmer Files page."""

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


def _artifact(page: Page, fmt: str, title: str, body: str = "One paragraph.") -> str:
    response = page.request.post(
        f"{BASE_URL}/api/artifacts",
        data=json.dumps(
            {
                "format": fmt,
                "title": title,
                "prompt": f"# {title}\n\n{body}",
            }
        ),
        headers={"Content-Type": "application/json"},
    )
    assert response.ok, response.text()
    return response.json()["id"]


def test_sidebar_collapses_expands_and_remembers(page: Page) -> None:
    page.goto(f"{BASE_URL}/")
    expect(page.get_by_role("link", name="Home")).to_be_visible()

    page.get_by_role("button", name="Collapse sidebar").click()
    expand = page.get_by_role("button", name="Expand sidebar")
    expect(expand).to_be_visible()
    expect(expand).to_have_attribute("aria-expanded", "false")
    # The rail keeps navigation usable and adds native tooltips.
    home = page.get_by_role("link", name="Home")
    expect(home).to_have_attribute("title", "Home")
    expect(page.get_by_role("link", name="Settings")).to_have_attribute(
        "title", "Settings"
    )

    page.reload()
    expect(page.get_by_role("button", name="Expand sidebar")).to_be_visible()

    page.get_by_role("button", name="Expand sidebar").click()
    expect(page.get_by_role("button", name="Collapse sidebar")).to_be_visible()
    expect(page.get_by_role("link", name="Home")).not_to_have_attribute(
        "title", re.compile(".*")
    )


def test_command_k_opens_search(page: Page) -> None:
    page.goto(f"{BASE_URL}/")
    # Dispatch the shortcut directly: an OS-level ⌘K can be captured by the
    # browser chrome before the page sees it.
    page.evaluate(
        "window.dispatchEvent(new KeyboardEvent('keydown', "
        "{ key: 'k', ctrlKey: true, bubbles: true }))"
    )
    expect(page).to_have_url(re.compile(r"/search"))
    expect(page.get_by_role("heading", name="Find what you wrote")).to_be_visible()


def test_files_categories_search_and_sort(page: Page) -> None:
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    suffix = uuid.uuid4().hex[:6]
    _artifact(page, "md", f"Alpha short {suffix}", "Short body.")
    _artifact(
        page,
        "md",
        f"Zulu long {suffix}",
        "\n\n".join(
            f"Paragraph {index} with some real words." for index in range(40)
        ),
    )
    _artifact(page, "pdf", f"Big deck {suffix}")
    listing = page.request.get(f"{BASE_URL}/api/artifacts?limit=500").json()
    sizes = {
        item["title"]: item["size_bytes"]
        for item in listing
        if suffix in item["title"]
    }
    largest = max(sizes, key=sizes.get)

    page.goto(f"{BASE_URL}/artifacts")
    expect(page.get_by_role("button", name=re.compile("^All files"))).to_be_visible()

    # Scope everything to this run so older artifacts cannot skew the order.
    page.get_by_label("Search files").fill(suffix)
    rows = page.locator("ul > li")
    expect(rows).to_have_count(3)
    page.get_by_role("button", name=re.compile("^Documents")).click()
    expect(rows).to_have_count(3)
    page.get_by_role("button", name=re.compile("^Packages")).click()
    expect(page.get_by_text("No files match this filter.")).to_be_visible()
    page.get_by_role("button", name="Clear filters").click()
    page.get_by_label("Search files").fill(suffix)
    expect(rows).to_have_count(3)

    # Sorting: name, size, and age each reorder the scoped list.
    page.get_by_label("Sort files").select_option("name")
    expect(rows.first).to_contain_text(f"Alpha short {suffix}")
    page.get_by_label("Sort files").select_option("size")
    expect(rows.first).to_contain_text(largest)
    page.get_by_label("Sort files").select_option("oldest")
    expect(rows.first).to_contain_text(f"Alpha short {suffix}")
    page.get_by_label("Sort files").select_option("newest")
    expect(rows.first).to_contain_text(f"Big deck {suffix}")

    # Search narrows further on top of a sort.
    page.get_by_label("Search files").fill("zulu")
    expect(page.get_by_text(f"Zulu long {suffix}")).to_be_visible()
    expect(page.get_by_text(f"Big deck {suffix}")).to_have_count(0)
    page.get_by_label("Search files").fill(suffix)

    # Copying the download link is a first-class action.
    page.get_by_role("button", name=f"Copy link to Alpha short {suffix}").click()
    expect(page.get_by_text("Download link copied")).to_be_visible()

    # Clearing the search returns the full, categorised library.
    page.get_by_role("button", name="Clear file search").click()
    expect(page.get_by_role("button", name=re.compile("^All files"))).to_be_visible()
