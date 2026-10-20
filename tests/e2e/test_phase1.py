from __future__ import annotations

import os
import re
import uuid

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.skipif(
    not os.environ.get("KIVORA_E2E_URL"),
    reason="Set KIVORA_E2E_URL to run the browser tests",
)


def test_course_assignment_and_weekly_views(page: Page) -> None:
    suffix = uuid.uuid4().hex[:8]
    course_name = f"E2E Course {suffix}"
    assignment_title = f"E2E Assignment {suffix}"
    base_url = os.environ["KIVORA_E2E_URL"]

    page.goto(f"{base_url}/courses")
    expect(
        page.get_by_role("heading", name="Your courses.")
    ).to_be_visible()

    page.get_by_role("button", name="New course").click()
    page.get_by_label("Course name").fill(course_name)
    page.get_by_label("Code").fill("E2E 101")
    page.get_by_role("button", name="Create course").click()

    expect(page.get_by_role("heading", name=course_name)).to_be_visible()
    expect(page.get_by_text("0 assignments")).to_be_visible()

    page.get_by_role("button", name="Add assignment").first.click()
    page.get_by_label("Title").fill(assignment_title)
    page.get_by_label("Checklist").fill("First step\nSecond step")
    page.get_by_role("button", name="Create assignment").click()

    expect(
        page.get_by_role("heading", name=assignment_title)
    ).to_be_visible()
    expect(page.get_by_text("0/2 checklist")).to_be_visible()

    page.get_by_role("button", name="Done").click()
    expect(page.get_by_role("button", name="Done")).to_be_disabled()

    page.get_by_label("New checklist item").fill("Review the draft")
    page.get_by_role("button", name="Add", exact=True).click()
    expect(page.get_by_text("Review the draft")).to_be_visible()

    page.get_by_role("link", name="Home").first.click()
    expect(
        page.get_by_role("heading", name="Good to see you,")
    ).to_be_visible()
    expect(page.get_by_text(assignment_title).first).to_be_visible()
    expect(
        page.get_by_role("heading", name="Next 7 days")
    ).to_be_visible()

    page.get_by_role("link", name="Upcoming").first.click()
    expect(
        page.get_by_role("heading", name="Today and the next seven days.")
    ).to_be_visible()
    expect(page.get_by_text(assignment_title).first).to_be_visible()

    page.get_by_role("link", name="Calendar").first.click()
    expect(
        page.get_by_role("heading", name=re.compile(r"[A-Z][a-z]+ \d{4}"))
    ).to_be_visible()
    expect(page.get_by_role("button", name="Today")).to_be_visible()

    # Keep successful runs from leaving test courses in the data folder.
    courses = page.request.get(f"{base_url}/api/courses").json()
    for course in courses:
        if course["name"] == course_name:
            page.request.delete(f"{base_url}/api/courses/{course['id']}")
