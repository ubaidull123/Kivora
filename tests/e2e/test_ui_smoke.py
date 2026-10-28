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


def test_home_creates_a_real_file(page: Page) -> None:
    base_url = os.environ["KIVORA_E2E_URL"]
    config = {
        "profile_name": "Test",
        "timezone": "UTC",
        "theme": "system",
        "locale": "en-US",
        "ai": {
            "enabled": False,
            "provider": "openai",
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-4.1-mini",
            "temperature": 0.2,
            "max_tokens": 2048,
            "summary_per_minute": 5,
            "breakdown_per_minute": 3,
            "create_per_minute": 2,
            "create_per_day": 20,
            "daily_token_cap": 100000,
            "has_api_key": False,
            "key_hint": None,
        },
        "keyring_available": True,
        "data_dir": "/tmp/kivora-test",
    }
    page.route(
        "**/api/config",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(config),
        ),
    )
    page.goto(base_url)

    expect(page.get_by_role("heading", name=re.compile("Good to see you"))).to_be_visible()
    expect(page.get_by_text("Create a real file")).to_be_visible()

    page.get_by_role("button", name="Create file").click()
    expect(page.get_by_role("link", name="Download", exact=True)).to_be_visible(timeout=15_000)
    expect(page.get_by_text("validation passed")).to_be_visible()


def test_settings_page_has_profile_and_ai(page: Page) -> None:
    base_url = os.environ["KIVORA_E2E_URL"]
    page.goto(base_url)

    page.get_by_role("link", name="Settings").first.click()
    expect(page.get_by_role("heading", name="Settings")).to_be_visible()
    expect(page.get_by_text("AI provider")).to_be_visible()
    expect(page.get_by_text("Local data")).to_be_visible()


def test_openrouter_preset_fills_a_live_model(page: Page) -> None:
    base_url = os.environ["KIVORA_E2E_URL"]
    page.goto(f"{base_url}/settings")

    provider = page.get_by_label("Provider")
    expect(provider.locator("option")).to_have_count(7)
    provider.select_option("openai")
    provider.select_option("openrouter")

    expect(page.get_by_label("Base URL")).to_have_value("https://openrouter.ai/api/v1")
    expect(page.get_by_label("Model")).to_have_value("openai/gpt-4.1-mini")
    # The Agent is always available; there is no on/off switch.
    expect(page.get_by_role("switch", name="Enable AI")).to_have_count(0)
    expect(page.get_by_text("Always on", exact=True)).to_be_visible()


def test_ai_connection_with_mock_provider(page: Page, mock_openai_server: str) -> None:
    base_url = os.environ["KIVORA_E2E_URL"]
    page.goto(f"{base_url}/settings")

    provider = page.get_by_label("Provider")
    expect(provider.locator("option")).to_have_count(7)
    provider.select_option("custom")

    page.get_by_label("Base URL").fill(mock_openai_server)
    page.get_by_label("Model").fill("mock-model")
    page.get_by_label("API key").fill("test-key")

    page.get_by_role("button", name="Load models").click()
    expect(page.get_by_text("Pick a model from the list")).to_be_visible(timeout=20_000)

    page.get_by_role("button", name="Test connection").click()
    expect(page.get_by_text("Connection works", exact=True)).to_be_visible(timeout=20_000)
    expect(page.get_by_text("Save the AI settings to use this connection.")).to_be_visible()


def test_saved_key_mismatch_shows_a_switch_action(page: Page) -> None:
    config = {
        "profile_name": "Test",
        "timezone": "UTC",
        "theme": "system",
        "locale": "en-US",
        "ai": {
            "enabled": False,
            "provider": "openai",
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-4.1-mini",
            "temperature": 0.2,
            "max_tokens": 2048,
            "summary_per_minute": 5,
            "breakdown_per_minute": 3,
            "create_per_minute": 2,
            "create_per_day": 20,
            "daily_token_cap": 100000,
            "has_api_key": True,
            "key_hint": "openrouter",
        },
        "keyring_available": True,
        "data_dir": "/tmp/kivora-test",
    }
    page.route(
        "**/api/config",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(config),
        ),
    )

    base_url = os.environ["KIVORA_E2E_URL"]
    page.goto(f"{base_url}/settings")

    expect(page.get_by_text("Your saved key looks like it belongs to OpenRouter")).to_be_visible()
    page.get_by_role("button", name="Use OpenRouter").click()
    expect(page.get_by_text("Your saved key looks like it belongs to OpenRouter")).to_have_count(0)
    expect(page.get_by_label("Provider")).to_have_value("openrouter")


def test_first_run_setup_pipeline_redirects_and_completes(page: Page) -> None:
    base_url = os.environ["KIVORA_E2E_URL"]
    config = {
        "profile_name": "",
        "timezone": "UTC",
        "theme": "system",
        "locale": "en-US",
        "backup_auto": False,
        "backup_keep": 10,
        "onboarding_completed": False,
        "install_dir": "/tmp/kivora-app",
        "ai": {
            "enabled": True,
            "provider": "openai",
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-4.1-mini",
            "temperature": 0.2,
            "max_tokens": 2048,
            "summary_per_minute": 30,
            "breakdown_per_minute": 20,
            "plan_per_minute": 20,
            "create_per_minute": 30,
            "create_per_day": 500,
            "daily_token_cap": 2000000,
            "chat_models": [],
            "default_chat_model": None,
            "has_api_key": False,
            "key_hint": None,
        },
        "keyring_available": True,
        "data_dir": "/tmp/kivora-test",
    }

    def handle_config(route) -> None:  # noqa: ANN001
        if route.request.method == "PUT":
            payload = route.request.post_data_json or {}
            for key in ("profile_name", "timezone", "onboarding_completed", "install_dir"):
                if key in payload:
                    config[key] = payload[key]
            if "ai" in payload and isinstance(payload["ai"], dict):
                config["ai"].update(payload["ai"])
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(config),
        )

    def handle_starter_trial(route) -> None:  # noqa: ANN001
        config["ai"]["trial_active"] = True
        config["ai"]["trial_days_remaining"] = 7
        config["ai"]["clerk_user_email"] = "ubaidi@university.edu"
        config["ai"]["provider"] = "openrouter"
        config["ai"]["model"] = "openrouter/free"
        config["ai"]["has_api_key"] = True
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(config),
        )

    page.route("**/api/config", handle_config)
    page.route("**/api/config/starter-trial", handle_starter_trial)
    page.route(
        "**/api/setup/pick-folder",
        lambda route: route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(
                {
                    "path": "/tmp/kivora-e2e-workspace",
                    "cancelled": False,
                    "supported": True,
                    "message": None,
                }
            ),
        ),
    )
    install_payloads: list[dict] = []
    page.route(
        "**/api/setup/install",
        lambda route: (
            install_payloads.append(route.request.post_data_json or {}),
            route.fulfill(
                status=200,
                content_type="application/json",
                body=json.dumps(
                    {
                        "install_dir": "/tmp/kivora-app",
                        "workspace_dir": "/tmp/kivora-test",
                        "path_configured": True,
                        "restart_required": False,
                        "data_migrated": False,
                    }
                ),
            ),
        ),
    )

    page.goto(base_url)
    expect(page.get_by_role("heading", name="Sign in to Kivora")).to_be_visible()
    # Sign-in itself happens on the hosted Clerk page; verify the hand-off
    # button exists, then walk the wizard through its local no-AI path.
    expect(page.get_by_role("button", name="Verify Email & Sign In")).to_be_visible()
    page.get_by_role("button", name="Continue without sign-in →").click()

    expect(page.get_by_role("heading", name="What should we call you?")).to_be_visible()

    # The workspace folder has a real picker, not a blank text box.
    page.get_by_role("button", name="Custom folder").click()
    page.get_by_role("button", name="Browse…").click()
    expect(
        page.get_by_role("textbox", name="Workspace Folder", exact=True)
    ).to_have_value("/tmp/kivora-e2e-workspace")
    page.get_by_role("button", name="Default", exact=True).click()

    page.get_by_label("Your Name").fill("Ubaidullah")
    page.get_by_role("button", name="Next", exact=True).click()

    expect(page.get_by_role("heading", name="Setup AI Model")).to_be_visible()
    page.get_by_label("Personal API Key").fill("sk-or-v1-testkey1234567890")
    expect(page.get_by_label("AI Provider")).to_have_value("openrouter")

    page.get_by_role("button", name="Skip AI Setup", exact=True).click()
    expect(page.get_by_role("heading", name="Good to see you, Ubaidullah.")).to_be_visible()
    assert install_payloads and install_payloads[-1]["workspace_mode"] == "auto"


def test_help_and_support_allows_reporting_issue_or_suggestion(
    page: Page,
) -> None:
    base_url = os.environ["KIVORA_E2E_URL"]
    page.goto(f"{base_url}/help")
    expect(page.get_by_role("heading", name="Help & support")).to_be_visible()

    page.get_by_role("button", name="Check for updates").click()
    expect(page.get_by_text("You're on the latest version of Kivora")).to_be_visible()

    expect(page.get_by_role("heading", name=re.compile("Hi, I'm Ubaidi"))).to_be_visible()
    expect(page.get_by_text(re.compile("mostly vibe coded"))).to_be_visible()
    expect(page.get_by_role("button", name="Tell Ubaidi what's missing")).to_be_visible()

    page.get_by_role("button", name="Send a suggestion").click()
    expect(page.get_by_role("heading", name="Send a suggestion")).to_be_visible()

    page.get_by_label("Short summary").fill("Keyboard shortcut for quizzes")
    page.get_by_label("How should it work?").fill(
        "Pressing 1-4 should select the quiz option directly."
    )
    page.get_by_role("button", name="Send suggestion").click()
    expect(page.get_by_role("heading", name="Suggestion recorded")).to_be_visible()
    # Without remote reporting configured, the dialog must say so and offer a
    # GitHub issue instead of pretending the report was filed.
    expect(page.get_by_text(re.compile("Saved on this device"))).to_be_visible()
    expect(page.get_by_role("link", name="Open a GitHub issue")).to_be_visible()
    page.get_by_role("button", name="Done").click()
