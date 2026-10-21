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


def _config(*, ai_enabled: bool = False) -> dict:
    return {
        "profile_name": "Test",
        "timezone": "UTC",
        "theme": "system",
        "locale": "en-US",
        "ai": {
            "enabled": ai_enabled,
            "provider": "openrouter",
            "base_url": "https://openrouter.ai/api/v1",
            "model": "test-model",
            "temperature": 0.2,
            "max_tokens": 2048,
            "summary_per_minute": 5,
            "breakdown_per_minute": 3,
            "create_per_minute": 2,
            "create_per_day": 20,
            "daily_token_cap": 100000,
            "has_api_key": ai_enabled,
            "key_hint": "test" if ai_enabled else None,
        },
        "keyring_available": True,
        "data_dir": "/tmp/kivora-test",
    }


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
    page.keyboard.press("Tab")
    expect(page.get_by_role("link", name="Skip to content")).to_be_focused()


def test_assistant_reviews_runs_and_keeps_history(page: Page) -> None:
    artifact = {
        "id": "artifact-assistant-test",
        "title": "Assistant plan",
        "format": "docx",
        "mime": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "size_bytes": 2048,
        "status": "ready",
        "created_at": "2026-10-21T00:00:00Z",
        "download_url": "/api/artifacts/artifact-assistant-test/download",
        "validation": {"ok": True},
    }
    captured: dict = {}
    page.route(
        "**/api/config",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(_config(ai_enabled=True)),
        ),
    )

    def start_task(route) -> None:  # noqa: ANN001
        captured["payload"] = route.request.post_data_json
        route.fulfill(
            status=202,
            content_type="application/json",
            body=json.dumps(
                {
                    "task_id": "task-assistant",
                    "kind": "create",
                    "provider": "openrouter",
                    "model": "test-model",
                }
            ),
        )

    page.route("**/api/agents/tasks", start_task)
    page.route(
        re.compile(r".*/api/agents/tasks/task-assistant/events"),
        lambda route: route.fulfill(
            status=200,
            content_type="text/event-stream",
            body=(
                'event: stage\n'
                'data: {"stage":"provider","message":"Waiting for the provider"}\n\n'
                'event: completed\n'
                f'data: {json.dumps({"agent_run_id": "run-assistant", "artifact": artifact, "ai_used": True, "notice": None})}\n\n'
            ),
        ),
    )
    page.goto(f"{BASE_URL}/assistant")
    page.get_by_label("What do you need?").fill(
        "Make a concise revision plan for a biology exam."
    )
    page.get_by_label("Format").select_option("docx")
    page.get_by_role("button", name="Review task").click()
    expect(page.get_by_text(re.compile("Review:"))).to_be_visible()
    page.get_by_role("button", name="Run task").click()

    expect(page.get_by_text("Assistant plan").first).to_be_visible(timeout=10_000)
    expect(page.get_by_role("link", name="Download", exact=True)).to_be_visible()
    assert captured["payload"]["format"] == "docx"
    assert captured["payload"]["request"] == (
        "Make a concise revision plan for a biology exam."
    )

    page.reload()
    expect(page.get_by_text("Assistant plan").first).to_be_visible(timeout=10_000)
