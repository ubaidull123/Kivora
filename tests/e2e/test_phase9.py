from __future__ import annotations

import json
import os
import re
import uuid
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qs, urlparse

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.skipif(
    not os.environ.get("KIVORA_E2E_URL"),
    reason="Set KIVORA_E2E_URL to run the browser tests",
)

BASE_URL = os.environ.get("KIVORA_E2E_URL", "")


def test_calendar_week_view_moves_deadlines_with_keyboard_and_drag(
    page: Page,
) -> None:
    suffix = uuid.uuid4().hex[:8]
    course_id = ""
    try:
        course = page.request.post(
            f"{BASE_URL}/api/courses",
            data=json.dumps({"name": f"Week course {suffix}"}),
            headers={"Content-Type": "application/json"},
        )
        assert course.ok, course.text()
        course_id = course.json()["id"]

        today = datetime.now(UTC).date()
        week_start = today - timedelta(days=today.weekday())
        due = datetime.combine(
            week_start + timedelta(days=2), datetime.min.time()
        ).replace(hour=12, tzinfo=UTC)
        assignment = page.request.post(
            f"{BASE_URL}/api/assignments",
            data=json.dumps(
                {
                    "course_id": course_id,
                    "title": f"Week deadline {suffix}",
                    "due_at": due.isoformat(),
                }
            ),
            headers={"Content-Type": "application/json"},
        )
        assert assignment.ok, assignment.text()
        assignment_id = assignment.json()["id"]
        title = assignment.json()["title"]

        page.goto(f"{BASE_URL}/calendar")
        page.get_by_role("button", name="Week", exact=True).click()
        expect(
            page.get_by_role("button", name="Week", exact=True)
        ).to_have_attribute("aria-pressed", "true")
        expect(page.get_by_role("heading", name=re.compile("–"))).to_be_visible()
        expect(page.get_by_text(title)).to_be_visible()

        with page.expect_response(
            lambda response: response.url.endswith(
                f"/api/assignments/{assignment_id}"
            )
            and response.request.method == "PATCH"
        ) as moved:
            page.get_by_role(
                "button", name=f"Move {title} one day later"
            ).click()
        assert moved.value.status == 200

        updated = page.request.get(
            f"{BASE_URL}/api/assignments/{assignment_id}"
        ).json()
        moved_day = datetime.fromisoformat(updated["due_at"]).date()
        assert moved_day == week_start + timedelta(days=3)
        page.wait_for_timeout(700)
        expect(page.get_by_text(title)).to_be_visible()

        target = week_start + timedelta(days=4)
        with page.expect_response(
            lambda response: response.url.endswith(
                f"/api/assignments/{assignment_id}"
            )
            and response.request.method == "PATCH"
        ) as dragged:
            page.get_by_title("Drag to another day").first.drag_to(
                page.locator(f'[data-date="{target.isoformat()}"]')
            )
        assert dragged.value.status == 200
        updated = page.request.get(
            f"{BASE_URL}/api/assignments/{assignment_id}"
        ).json()
        assert datetime.fromisoformat(updated["due_at"]).date() == target
    finally:
        if course_id:
            page.request.delete(f"{BASE_URL}/api/courses/{course_id}")


def test_activity_filters_are_sent_and_clearable(page: Page) -> None:
    captured: list[str] = []

    def audit(route) -> None:  # noqa: ANN001
        captured.append(route.request.url)
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(
                {
                    "runs": [
                        {
                            "id": "run-filter-test",
                            "agent_type": "summarize",
                            "status": "ok",
                            "input_ref_type": "note",
                            "input_ref_id": "note-1",
                            "input_title": "Filtered note",
                            "provider": "openrouter",
                            "model": "test-model",
                            "input_tokens": 10,
                            "output_tokens": 5,
                            "duration_ms": 120,
                            "error_code": None,
                            "started_at": "2026-10-22T12:00:00Z",
                            "finished_at": "2026-10-22T12:00:01Z",
                        }
                    ],
                    "artifacts": [],
                }
            ),
        )

    page.route(re.compile(r".*/api/audit\?.*"), audit)
    page.goto(f"{BASE_URL}/activity")
    expect(page.get_by_text("Filtered note")).to_be_visible(timeout=10_000)

    page.get_by_label("Filter by agent").select_option("summarize")
    page.get_by_label("Filter by run status").select_option("ok")
    page.get_by_label("Filter by date range").select_option("7")
    page.wait_for_timeout(500)

    query = parse_qs(urlparse(captured[-1]).query)
    assert query["agent_type"] == ["summarize"]
    assert query["status"] == ["ok"]
    assert query["days"] == ["7"]

    page.get_by_role("button", name="Clear filters").click()
    page.wait_for_timeout(500)
    query = parse_qs(urlparse(captured[-1]).query)
    assert "agent_type" not in query
    assert "status" not in query
    assert "days" not in query
