from __future__ import annotations

import json

import pytest
from playwright.sync_api import Page


@pytest.fixture(autouse=True)
def deterministic_config(page: Page):
    """Keep E2E runs off the user's real AI provider and quota.

    Individual tests can register a later /api/config route to opt into an
    AI-enabled configuration.
    """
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
    yield
