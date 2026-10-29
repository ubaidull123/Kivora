"""A user's own API key is never throttled by Kivora's local quotas."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from kivora.core import secrets
from kivora.models import AgentRun
from kivora.services.settings import USAGE_NOTICE_TOKENS


def _configure(client: TestClient) -> None:
    response = client.put(
        "/api/config",
        json={
            "ai": {
                "enabled": True,
                "provider": "openai",
                "base_url": "https://api.openai.com/v1",
                "model": "gpt-4.1-mini",
                "max_tokens": 2048,
            }
        },
    )
    assert response.status_code == 200, response.text


def _save_key(client: TestClient, key: str) -> None:
    response = client.put("/api/config/ai-key", json={"api_key": key})
    assert response.status_code == 200, response.text


def _spend_tokens(app_context, tokens: int) -> None:
    with app_context.db.session() as session:
        session.add(
            AgentRun(
                agent_type="summarize",
                prompt_hash="x" * 64,
                status="ok",
                started_at=datetime.now(UTC),
                input_tokens=tokens,
                output_tokens=0,
            )
        )
        session.commit()


def test_partial_ai_update_keeps_everything_else(client: TestClient) -> None:
    """Saving one field must not reset provider, model or quotas."""
    _configure(client)
    before = client.get("/api/config").json()["ai"]

    response = client.put("/api/config", json={"ai": {"temperature": 0.7}})
    assert response.status_code == 200, response.text
    after = response.json()["ai"]

    assert after["temperature"] == 0.7
    for field in (
        "provider",
        "base_url",
        "model",
        "max_tokens",
        "daily_token_cap",
        "create_per_day",
        "summary_per_minute",
    ):
        assert after[field] == before[field], field


def test_personal_key_is_never_rate_limited(
    client: TestClient, app_context, monkeypatch
) -> None:
    """The daily cap protects the hosted trial, not a user's own provider."""
    _configure(client)
    _save_key(client, "sk-proj-personal-key")
    cap = client.get("/api/config").json()["ai"]["daily_token_cap"]
    _spend_tokens(app_context, cap * 2)

    monkeypatch.setattr(
        "kivora.services.agents.build_model", lambda config, key: object()
    )
    note = client.post("/api/notes", json={"title": "Own key"}).json()
    response = client.post("/api/agents/summarize", json={"note_id": note["id"]})
    # Not 429: with a personal key the request proceeds to the provider.
    assert response.status_code != 429, response.text


def test_starter_key_still_respects_the_cap(
    client: TestClient, app_context, monkeypatch
) -> None:
    _configure(client)
    _save_key(client, "kivora_starter_v2.payload.signature")
    cap = client.get("/api/config").json()["ai"]["daily_token_cap"]
    _spend_tokens(app_context, cap * 2)

    monkeypatch.setattr(
        "kivora.services.agents.build_model", lambda config, key: object()
    )
    note = client.post("/api/notes", json={"title": "Trial"}).json()
    response = client.post("/api/agents/summarize", json={"note_id": note["id"]})
    assert response.status_code == 429, response.text


def test_usage_notice_appears_for_a_busy_personal_key(
    client: TestClient, app_context
) -> None:
    _configure(client)
    _save_key(client, "sk-proj-personal-key")
    _spend_tokens(app_context, USAGE_NOTICE_TOKENS + 1)

    ai = client.get("/api/config").json()["ai"]
    assert ai["usage_notice"]
    assert "heads-up" in ai["usage_notice"]
    assert ai["input_tokens_today"] >= USAGE_NOTICE_TOKENS


def test_no_usage_notice_under_the_threshold(
    client: TestClient, app_context
) -> None:
    _configure(client)
    _save_key(client, "sk-proj-personal-key")
    _spend_tokens(app_context, 1_000)

    ai = client.get("/api/config").json()["ai"]
    assert ai["usage_notice"] is None
    assert ai["input_tokens_today"] == 1_000


def test_usage_notice_is_silent_on_the_starter_trial(
    client: TestClient, app_context
) -> None:
    _configure(client)
    _save_key(client, "kivora_starter_v2.payload.signature")
    _spend_tokens(app_context, USAGE_NOTICE_TOKENS + 1)

    ai = client.get("/api/config").json()["ai"]
    assert ai["usage_notice"] is None


def test_own_key_does_not_clear_on_same_host_save(client: TestClient) -> None:
    """Editing temperature must not delete the stored key."""
    _configure(client)
    _save_key(client, "sk-proj-personal-key")
    client.put("/api/config", json={"ai": {"temperature": 0.5}})
    assert secrets.get_api_key() == "sk-proj-personal-key"
