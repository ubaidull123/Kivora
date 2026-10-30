from __future__ import annotations

import json
import os
import re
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


def _axe_violations(page: Page) -> list[dict]:
    return page.evaluate(
        """
        async () => {
          const result = await axe.run(document, {
            runOnly: {
              type: "tag",
              values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"],
            },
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


def _config(mock_url: str) -> dict:
    models = [
        {"id": "fast", "label": "Fast study model", "model": "mock-model"},
        {
            "id": "deep",
            "label": "Deep reasoning",
            "model": "mock-model-deep",
        },
    ]
    return {
        "profile_name": "Test",
        "timezone": "UTC",
        "theme": "system",
        "locale": "en-US",
        "backup_auto": False,
        "backup_keep": 10,
        "ai": {
            "enabled": True,
            "provider": "custom",
            "base_url": f"{mock_url}/v1",
            "model": "mock-model",
            "temperature": 0.2,
            "max_tokens": 2048,
            "summary_per_minute": 5,
            "breakdown_per_minute": 3,
            "create_per_minute": 2,
            "create_per_day": 20,
            "daily_token_cap": 100000,
            "chat_models": models,
            "default_chat_model": "fast",
            "has_api_key": False,
            "key_hint": None,
        },
        "keyring_available": True,
        "data_dir": "/tmp/kivora-test",
    }


def test_agent_streams_ask_and_work_and_persists(
    page: Page, mock_openai_server: str
) -> None:
    suffix = uuid.uuid4().hex[:8]
    config = _config(mock_openai_server)

    def handle_config(route) -> None:  # noqa: ANN001
        if route.request.method == "PUT":
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(config),
            )
            return
        if route.request.method != "GET":
            route.continue_()
            return
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(config),
        )

    if AXE_PATH.is_file():
        page.add_init_script(path=str(AXE_PATH))
    page.route("**/api/config", handle_config)
    page.request.put(
        f"{BASE_URL}/api/config",
        data=json.dumps({"ai": config["ai"]}),
        headers={"Content-Type": "application/json"},
    )
    note = page.request.post(
        f"{BASE_URL}/api/notes",
        data=json.dumps(
            {
                "title": f"Algebra notes {suffix}",
                "body": "Eigenvectors keep their direction under a linear map.",
            }
        ),
        headers={"Content-Type": "application/json"},
    )
    assert note.ok, note.text()

    try:
        page.goto(f"{BASE_URL}/assistant")
        expect(page.get_by_role("heading", name="Chat")).to_be_visible(
            timeout=10_000
        )
        expect(page.get_by_text("AI is off")).to_have_count(0)
        page.get_by_role("button", name="New chat").click()
        expect(page.get_by_role("heading", name="New conversation")).to_be_visible()
        expect(page.get_by_role("heading", name="Kivora Agent Workspace")).to_be_visible()
        page.get_by_role("button", name="New conversation").click()
        expect(page.get_by_role("heading", name="Kivora Agent Workspace")).to_be_visible()
        model = page.get_by_label("Chat model")
        expect(model.locator("option")).to_have_count(2)

        page.get_by_label("Message the Agent").fill(
            "Explain eigenvectors in one sentence."
        )
        page.get_by_role("button", name="Send message").click()
        expect(
            page.get_by_text(
                "The mock Agent streamed this answer for the test.", exact=False
            ).first
        ).to_be_visible(timeout=20_000)
        expect(page.get_by_text("completed", exact=True).first).to_be_visible()

        page.get_by_role("button", name="Work", exact=True).click()
        page.get_by_role("button", name=re.compile("^Workspace context:")).click()
        expect(page.get_by_role("listbox", name="Context options")).to_be_visible()
        page.get_by_label("Search context").fill("algebra")
        expect(
            page.get_by_role("option", name=f"Note · Algebra notes {suffix}", exact=True)
        ).to_be_visible()
        page.keyboard.press("Escape")
        expect(page.get_by_role("listbox", name="Context options")).to_have_count(0)
        page.get_by_label("Message the Agent").fill("Find my algebra notes.")
        page.get_by_role("button", name="Send message").click()
        expect(
            page.locator("summary").filter(has_text="Task Execution").filter(has_text="1 tool").first
        ).to_be_visible(timeout=20_000)
        expect(
            page.get_by_text(
                "The mock Agent streamed this answer for the test.", exact=False
            ).first
        ).to_be_visible(timeout=20_000)

        page.reload()
        expect(page.get_by_text("Find my algebra notes.").first).to_be_visible(
            timeout=10_000
        )
        expect(
            page.locator("summary").filter(has_text="Task Execution").filter(has_text="1 tool").first
        ).to_be_visible(timeout=10_000)
        expect(
            page.get_by_text(
                "The mock Agent streamed this answer for the test.", exact=False
            ).first
        ).to_be_visible(timeout=10_000)
        if AXE_PATH.is_file():
            violations = _axe_violations(page)
            assert not violations, json.dumps(violations, indent=2)

            page.goto(f"{BASE_URL}/settings")
            page.get_by_text("Chat models", exact=True).wait_for(timeout=10_000)
            page.mouse.wheel(0, 650)
            page.wait_for_timeout(300)
            violations = _axe_violations(page)
            assert not violations, json.dumps(violations, indent=2)
    finally:
        disabled = {
            **config,
            "ai": {
                **config["ai"],
                "enabled": False,
                "chat_models": [],
                "default_chat_model": None,
            },
        }
        page.request.put(
            f"{BASE_URL}/api/config",
            data=json.dumps({"ai": disabled["ai"]}),
            headers={"Content-Type": "application/json"},
        )


def test_conversation_rename_archive_and_delete(page: Page) -> None:
    suffix = uuid.uuid4().hex[:8]
    title = f"Agent CRUD {suffix}"
    created = page.request.post(
        f"{BASE_URL}/api/agent/conversations",
        data=json.dumps({}),
        headers={"Content-Type": "application/json"},
    )
    assert created.ok, created.text()
    page.goto(f"{BASE_URL}/assistant")
    expect(page.get_by_role("heading", name="Chat")).to_be_visible(
        timeout=10_000
    )

    page.get_by_role("button", name="Rename conversation").click()
    page.get_by_label("Conversation title").fill(title)
    page.get_by_role("button", name="Save", exact=True).click()
    expect(page.get_by_role("heading", name=title)).to_be_visible(timeout=10_000)

    page.get_by_role("button", name="Conversation options").click()
    page.get_by_role("menuitem", name="Archive conversation").click()
    expect(page.get_by_text("Conversation archived")).to_be_visible(timeout=10_000)
    page.get_by_role("button", name="Archived", exact=True).click()
    expect(page.get_by_role("button", name=re.compile(title))).to_be_visible(
        timeout=10_000
    )
    page.get_by_role("button", name=re.compile(title)).click()
    page.get_by_role("button", name="Conversation options").click()
    page.get_by_role("menuitem", name="Restore conversation").click()
    expect(page.get_by_text("Conversation restored")).to_be_visible(timeout=10_000)
    page.get_by_role("button", name="Active", exact=True).click()
    expect(page.get_by_role("button", name=re.compile(title))).to_be_visible(
        timeout=10_000
    )
    page.get_by_role("button", name=re.compile(title)).click()

    page.get_by_role("button", name="Conversation options").click()
    page.get_by_role("menuitem", name="Delete conversation").click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_label(re.compile("Type")).fill("DELETE")
    dialog.get_by_role("button", name="Delete conversation").click()
    expect(page.get_by_text("Conversation deleted")).to_be_visible(timeout=10_000)
    expect(page.get_by_role("button", name=re.compile(title))).to_have_count(0)
