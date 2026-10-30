from __future__ import annotations

import json
import os
from urllib.parse import urlparse

import pytest
from playwright.sync_api import Page, Route


@pytest.fixture(autouse=True)
def no_production_network(page: Page):
    """Browser tests must never reach the production service.

    The packaged app posts support reports to the hosted endpoint, so an
    unmocked run was filing real GitHub issues from CI. Blocking only the
    production hosts leaves every other route (including the config mock)
    untouched, and exercises the offline fallback those reports already have.
    """
    for pattern in (
        "https://kivora.ubaidullahsaeed.me/**",
        "https://*.vercel.app/**",
    ):
        page.route(pattern, lambda route: route.abort())
    yield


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
        "backup_auto": False,
        "backup_keep": 10,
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
            "chat_models": [],
            "default_chat_model": None,
            "has_api_key": False,
            "key_hint": None,
        },
        "keyring_available": True,
        "data_dir": "/tmp/kivora-test",
    }
    def handle_config(route: Route) -> None:
        if route.request.method == "PUT":
            payload = route.request.post_data_json or {}
            keys = (
                "profile_name",
                "timezone",
                "theme",
                "locale",
                "backup_auto",
                "backup_keep",
            )
            for key in keys:
                if key in payload:
                    config[key] = payload[key]
        elif route.request.method != "GET":
            route.continue_()
            return
        route.fulfill(
            status=200,
            content_type="application/json",
            body=json.dumps(config),
        )

    page.route("**/api/config", handle_config)
    yield
