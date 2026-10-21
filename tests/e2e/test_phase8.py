from __future__ import annotations

import json
import os
import uuid
from datetime import UTC, datetime, timedelta

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.skipif(
    not os.environ.get("KIVORA_E2E_URL"),
    reason="Set KIVORA_E2E_URL to run the browser tests",
)

BASE_URL = os.environ.get("KIVORA_E2E_URL", "")


def test_manual_assignment_order_persists(page: Page) -> None:
    suffix = uuid.uuid4().hex[:8]
    course_id = ""
    try:
        course = page.request.post(
            f"{BASE_URL}/api/courses",
            data=json.dumps({"name": f"Order course {suffix}"}),
            headers={"Content-Type": "application/json"},
        )
        assert course.ok, course.text()
        course_id = course.json()["id"]

        now = datetime.now(UTC)
        for index, title in enumerate(("First task", "Second task", "Third task")):
            response = page.request.post(
                f"{BASE_URL}/api/assignments",
                data=json.dumps(
                    {
                        "course_id": course_id,
                        "title": f"{title} {suffix}",
                        "due_at": (now + timedelta(days=index + 1)).isoformat(),
                    }
                ),
                headers={"Content-Type": "application/json"},
            )
            assert response.ok, response.text()

        page.goto(f"{BASE_URL}/courses/{course_id}")
        page.get_by_label("Assignment order").select_option("manual")
        links = page.locator('main a[href^="/assignments/"]')
        expect(links).to_have_count(3)
        expect(links.nth(0)).to_contain_text(f"First task {suffix}")

        page.get_by_role("button", name=f"Move First task {suffix} down").click()
        expect(links.nth(0)).to_contain_text(f"Second task {suffix}")
        expect(links.nth(1)).to_contain_text(f"First task {suffix}")

        page.reload()
        page.get_by_label("Assignment order").select_option("manual")
        links = page.locator('main a[href^="/assignments/"]')
        expect(links.nth(0)).to_contain_text(f"Second task {suffix}")
        expect(links.nth(1)).to_contain_text(f"First task {suffix}")
    finally:
        if course_id:
            page.request.delete(f"{BASE_URL}/api/courses/{course_id}")
