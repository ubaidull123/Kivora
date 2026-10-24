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


def test_theme_choice_persists_across_reload(page: Page) -> None:
    page.goto(f"{BASE_URL}/settings")
    page.get_by_role("button", name="Dark", exact=True).click()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.reload()
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.get_by_role("button", name="Light", exact=True).click()
    expect(page.locator("html")).to_have_attribute("data-theme", "light")


def test_courses_pagination(page: Page) -> None:
    suffix = uuid.uuid4().hex[:6]
    created: list[str] = []
    try:
        for index in range(16):
            response = page.request.post(
                f"{BASE_URL}/api/courses",
                data=json.dumps({"name": f"Pagination {suffix} {index:02d}"}),
                headers={"Content-Type": "application/json"},
            )
            assert response.ok, response.text()
            created.append(response.json()["id"])

        total = len(page.request.get(f"{BASE_URL}/api/courses").json())
        pages = max(1, (total + 14) // 15)
        page.goto(f"{BASE_URL}/courses")
        expect(page.get_by_text(f"1 / {pages}")).to_be_visible(timeout=10_000)
        for _ in range(pages - 1):
            page.get_by_role("button", name="Next page").click()
        expect(page.get_by_text(f"{pages} / {pages}")).to_be_visible()
        expect(page.get_by_text(f"Pagination {suffix} 15")).to_be_visible()
    finally:
        for course_id in created:
            page.request.delete(f"{BASE_URL}/api/courses/{course_id}")


def test_no_horizontal_overflow_on_primary_screens(page: Page) -> None:
    for width, height in ((1440, 900), (768, 1024), (390, 844)):
        page.set_viewport_size({"width": width, "height": height})
        for path in ("/", "/courses", "/assignments", "/notes", "/artifacts", "/assistant", "/settings"):
            page.goto(f"{BASE_URL}{path}")
            overflow = page.evaluate(
                "() => document.documentElement.scrollWidth > window.innerWidth + 1"
            )
            assert not overflow, f"{path} overflows at {width}px"


def test_mobile_navigation_drawer(page: Page) -> None:
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(BASE_URL)
    page.get_by_role("button", name="Open navigation").click()
    drawer = page.get_by_role("navigation", name="Main navigation")
    expect(drawer).to_be_visible()
    drawer.get_by_role("link", name="Courses").click()
    expect(page.get_by_role("heading", name="Your courses")).to_be_visible()
    expect(page.get_by_role("button", name="Open navigation")).to_be_visible()


def test_keyboard_skip_link_is_first(page: Page) -> None:
    page.goto(BASE_URL)
    # The app must be interactive before the first Tab, or focus can land
    # nowhere while hydration is still settling.
    expect(
        page.get_by_role("heading", name=re.compile("Good to see you"))
    ).to_be_visible(timeout=10_000)
    page.keyboard.press("Tab")
    expect(page.get_by_role("link", name="Skip to content")).to_be_focused()
