from __future__ import annotations

import json
import os
import re

import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.skipif(
    not os.environ.get("KIVORA_E2E_URL"),
    reason="Set KIVORA_E2E_URL to run the browser tests",
)

BASE_URL = os.environ.get("KIVORA_E2E_URL", "")


def _config(*, enabled: bool = True) -> dict:
    return {
        "profile_name": "Test",
        "timezone": "UTC",
        "theme": "system",
        "locale": "en-US",
        "ai": {
            "enabled": enabled,
            "provider": "openai",
            "base_url": "https://api.openai.com/v1",
            "model": "test-model",
            "temperature": 0.2,
            "max_tokens": 2048,
            "summary_per_minute": 5,
            "breakdown_per_minute": 3,
            "create_per_minute": 2,
            "create_per_day": 20,
            "daily_token_cap": 100000,
            "has_api_key": True,
            "key_hint": "test",
        },
        "keyring_available": True,
        "data_dir": "/tmp/kivora-test",
    }


def test_note_summarize_uses_the_agent_response(page: Page) -> None:
    response = page.request.post(
        f"{BASE_URL}/api/notes",
        data=json.dumps(
            {
                "title": "Phase 4 summary note",
                "body": "A note that should be summarized by the mocked agent.",
            }
        ),
        headers={"Content-Type": "application/json"},
    )
    assert response.ok
    note = response.json()
    captured: dict = {}

    page.route(
        "**/api/config",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(_config()),
        ),
    )

    def summarize(route) -> None:  # noqa: ANN001
        captured["payload"] = route.request.post_data_json
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(
                {
                    "agent_run_id": "run-test",
                    "summary": (
                        "- First bullet from AI\n"
                        "- Second bullet from AI\n"
                        "- Third bullet from AI"
                    ),
                    "note_version": note["version"] + 1,
                }
            ),
        )

    page.route("**/api/agents/summarize", summarize)
    try:
        page.goto(f"{BASE_URL}/notes/{note['id']}")
        expect(page.get_by_label("Note title")).to_have_value(note["title"])
        page.get_by_role("button", name="Summarize").click()

        expect(page.get_by_text("AI summary")).to_be_visible(timeout=10_000)
        expect(page.get_by_text("First bullet from AI")).to_be_visible()
        expect(page.get_by_text("Third bullet from AI")).to_be_visible()
        assert captured["payload"]["note_id"] == note["id"]
    finally:
        page.request.delete(f"{BASE_URL}/api/notes/{note['id']}")


def test_home_uses_ai_creator_when_enabled(page: Page) -> None:
    captured: dict = {}
    note_response = page.request.post(
        f"{BASE_URL}/api/notes",
        data=json.dumps(
            {
                "title": "Creator source note",
                "body": "Use the biology exam objectives from this note.",
            }
        ),
        headers={"Content-Type": "application/json"},
    )
    assert note_response.ok
    note = note_response.json()
    artifact = {
        "id": "artifact-ai-test",
        "title": "AI plan",
        "format": "docx",
        "mime": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "size_bytes": 4096,
        "status": "ready",
        "created_at": "2026-10-21T00:00:00Z",
        "download_url": "/api/artifacts/artifact-ai-test/download",
        "validation": {"ok": True},
    }

    page.route(
        "**/api/config",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(_config()),
        ),
    )

    def create(route) -> None:  # noqa: ANN001
        captured["payload"] = route.request.post_data_json
        route.fulfill(
            status=201,
            content_type="application/json",
            body=json.dumps(
                {
                    "agent_run_id": "run-create",
                    "artifact": artifact,
                    "ai_used": True,
                    "notice": None,
                }
            ),
        )

    page.route("**/api/agents/create", create)
    try:
        page.goto(BASE_URL)

        expect(page.get_by_text("Use AI planning")).to_be_visible(timeout=10_000)
        source = page.get_by_label("Source note (optional)")
        expect(source).to_contain_text("Creator source note", timeout=10_000)
        source.select_option(note["id"])
        page.get_by_role("button", name="Create file").click()
        expect(page.get_by_text("AI plan").first).to_be_visible(timeout=10_000)
        expect(page.get_by_role("link", name="Download", exact=True)).to_be_visible()
        assert captured["payload"]["format"] == "docx"
        assert captured["payload"]["request"]
        assert captured["payload"]["title"] == "Kivora sample"
        assert captured["payload"]["note_id"] == note["id"]
    finally:
        page.request.delete(f"{BASE_URL}/api/notes/{note['id']}")


def test_home_falls_back_when_ai_creator_is_unavailable(page: Page) -> None:
    page.route(
        "**/api/config",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(_config()),
        ),
    )
    page.route(
        "**/api/agents/create",
        lambda route: route.fulfill(
            status=503,
            content_type="application/json",
            body=json.dumps(
                {
                    "detail": {
                        "code": "ai_unavailable",
                        "message": "AI is unavailable right now.",
                    }
                }
            ),
        ),
    )

    page.goto(BASE_URL)
    expect(page.get_by_text("Use AI planning")).to_be_visible(timeout=10_000)
    page.get_by_role("button", name="Create file").click()

    expect(page.get_by_role("link", name="Download", exact=True)).to_be_visible(
        timeout=15_000
    )
    expect(
        page.get_by_text(re.compile("AI was unavailable"))
    ).to_be_visible(timeout=10_000)
