from __future__ import annotations

import json
import os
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


def test_summary_history_and_stale_state(page: Page) -> None:
    if not AXE_PATH.is_file():
        pytest.skip("axe-core is not installed in web/node_modules")
    page.add_init_script(path=str(AXE_PATH))
    suffix = uuid.uuid4().hex[:8]
    note = page.request.post(
        f"{BASE_URL}/api/notes",
        data=json.dumps(
            {
                "title": f"Summary history {suffix}",
                "body": "Original body for the summary.",
            }
        ),
        headers={"Content-Type": "application/json"},
    )
    assert note.ok, note.text()
    note_body = note.json()
    summary = "- First point\n- Second point\n- Third point"
    history = [
        {
            "id": "summary-history-1",
            "summary": summary,
            "source_version": note_body["version"],
            "agent_run_id": "run-summary-history",
            "created_at": "2026-10-22T00:00:00Z",
        }
    ]

    page.route(
        "**/api/config",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(
                {
                    "profile_name": "Test",
                    "timezone": "UTC",
                    "theme": "system",
                    "locale": "en-US",
                    "ai": {
                        "enabled": True,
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
                        "has_api_key": True,
                        "key_hint": "test",
                    },
                    "keyring_available": True,
                    "data_dir": "/tmp/kivora-test",
                }
            ),
        ),
    )
    page.route(
        "**/api/agents/summarize",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(
                {
                    "agent_run_id": "run-summary-history",
                    "summary": summary,
                    "note_version": note_body["version"],
                }
            ),
        ),
    )
    page.route(
        f"**/api/notes/{note_body['id']}/summaries*",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(history),
        ),
    )

    def update_note(route) -> None:  # noqa: ANN001
        if route.request.method != "PATCH":
            route.continue_()
            return
        payload = route.request.post_data_json
        updated = {
            **note_body,
            **payload,
            "version": note_body["version"] + 1,
            "summary": summary,
            "summary_version": note_body["version"],
            "summary_stale": True,
            "last_saved_at": "2026-10-22T00:00:01Z",
        }
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(updated),
        )

    page.route(f"**/api/notes/{note_body['id']}", update_note)
    page.goto(f"{BASE_URL}/notes/{note_body['id']}")
    page.get_by_role("button", name="Summarize").click()
    expect(page.get_by_text("AI summary")).to_be_visible(timeout=10_000)
    expect(page.get_by_text("Summary history (1)")).to_be_visible()
    page.get_by_text("Summary history (1)").click()
    expect(page.get_by_text("from version 1")).to_be_visible()

    page.get_by_label("Note body").fill("Revised body after the summary.")
    expect(page.get_by_text("Stale")).to_be_visible(timeout=10_000)
    expect(
        page.get_by_text("This summary was generated from an older version")
    ).to_be_visible()
    # The axe pass needs settled controls: while autosave is in flight the
    # secondary buttons are disabled (45% opacity), which axe reports as low
    # contrast even though disabled controls are exempt from WCAG 1.4.3.
    expect(page.get_by_role("button", name="Save", exact=True)).to_be_disabled(
        timeout=10_000
    )
    expect(page.get_by_role("button", name="Summarize")).to_be_enabled(
        timeout=10_000
    )
    # Let the 150 ms enabled-state colour transition finish before sampling.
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
            nodes: violation.nodes.map((node) => ({
              target: node.target,
              summary: node.failureSummary,
            })),
          }));
        }
        """
    )
    assert not violations, json.dumps(violations, indent=2)
