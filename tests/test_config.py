from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from kivora.core import secrets
from kivora.core.config import ConfigWriteError
from kivora.core.context import AppContext
from kivora.core.secrets import SecretStoreError


def test_retired_openrouter_model_is_upgraded(client: TestClient) -> None:
    response = client.put(
        "/api/config",
        json={
            "ai": {
                "provider": "openrouter",
                "base_url": "https://openrouter.ai/api/v1",
                "model": "minimax/minimax-m3.1-flash:free",
            }
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["ai"]["model"] == "openai/gpt-4.1-mini"


def test_ai_cannot_be_switched_off(client: TestClient) -> None:
    response = client.put("/api/config", json={"ai": {"enabled": False}})
    assert response.status_code == 200, response.text
    assert response.json()["ai"]["enabled"] is True
    assert client.get("/api/config").json()["ai"]["enabled"] is True


def test_generous_limits_are_accepted_and_clamped(client: TestClient) -> None:
    accepted = client.put(
        "/api/config",
        json={
            "ai": {
                "summary_per_minute": 300,
                "breakdown_per_minute": 300,
                "plan_per_minute": 300,
                "create_per_minute": 300,
                "create_per_day": 5000,
                "daily_token_cap": 50_000_000,
            }
        },
    )
    assert accepted.status_code == 200, accepted.text
    rejected = client.put("/api/config", json={"ai": {"create_per_minute": 301}})
    assert rejected.status_code == 422, rejected.text


def test_config_round_trip(client: TestClient) -> None:
    response = client.get("/api/config")
    assert response.status_code == 200
    body = response.json()
    assert body["ai"]["enabled"] is True
    assert body["ai"]["has_api_key"] is False
    # Generous defaults; the Agent is always on.
    assert body["ai"]["summary_per_minute"] == 30
    assert body["ai"]["breakdown_per_minute"] == 20
    assert body["ai"]["plan_per_minute"] == 20
    assert body["ai"]["create_per_minute"] == 30
    assert body["ai"]["create_per_day"] == 500
    assert body["ai"]["daily_token_cap"] == 2_000_000
    assert body["data_dir"]

    response = client.put(
        "/api/config",
        json={
            "profile_name": "Maya",
            "timezone": "America/Toronto",
            "theme": "dark",
            "ai": {
                "enabled": True,
                "provider": "ollama",
                "base_url": "http://127.0.0.1:11434/v1",
                "model": "llama3.2",
                "temperature": 0.1,
                "max_tokens": 1024,
            },
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["profile_name"] == "Maya"
    assert body["timezone"] == "America/Toronto"
    assert body["theme"] == "dark"
    assert body["ai"]["provider"] == "ollama"
    assert body["ai"]["enabled"] is True
    assert body["ai"]["temperature"] == 0.1
    assert body["ai"]["max_tokens"] == 1024
    # A partial update must not reset the quota fields it did not mention.
    assert body["ai"]["summary_per_minute"] == 30
    assert body["ai"]["daily_token_cap"] == 2_000_000


def test_ai_quota_settings_round_trip(client: TestClient) -> None:
    response = client.put(
        "/api/config",
        json={
            "ai": {
                "enabled": True,
                "provider": "ollama",
                "base_url": "http://127.0.0.1:11434/v1",
                "model": "llama3.2",
                "temperature": 0.2,
                "max_tokens": 2048,
                "summary_per_minute": 8,
                "breakdown_per_minute": 4,
                "create_per_minute": 1,
                "create_per_day": 12,
                "daily_token_cap": 50_000,
            }
        },
    )
    assert response.status_code == 200, response.text
    ai = response.json()["ai"]
    assert ai["summary_per_minute"] == 8
    assert ai["breakdown_per_minute"] == 4
    assert ai["create_per_minute"] == 1
    assert ai["create_per_day"] == 12
    assert ai["daily_token_cap"] == 50_000


def test_api_key_is_never_returned(client: TestClient, monkeypatch) -> None:
    stored: dict[str, str] = {}
    monkeypatch.setattr(secrets, "available", lambda: True)
    monkeypatch.setattr(secrets, "set_api_key", lambda value: stored.setdefault("key", value))
    monkeypatch.setattr(secrets, "delete_api_key", lambda: stored.pop("key", None))
    monkeypatch.setattr(secrets, "get_api_key", lambda: stored.get("key"))

    response = client.put("/api/config/ai-key", json={"api_key": "sk-test-secret"})
    assert response.status_code == 200
    body = response.json()
    assert body["ai"]["has_api_key"] is True
    assert "sk-test-secret" not in response.text

    response = client.delete("/api/config/ai-key")
    assert response.status_code == 200
    assert response.json()["ai"]["has_api_key"] is False


def test_ai_test_requires_a_key_by_default(client: TestClient) -> None:
    response = client.post("/api/ai/test")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is False
    assert "API key" in body["message"]


def test_invalid_temperature_returns_422(client: TestClient) -> None:
    response = client.put(
        "/api/config",
        json={
            "ai": {
                "enabled": True,
                "provider": "openai",
                "base_url": "https://api.openai.com/v1",
                "model": "gpt-4.1-mini",
                "temperature": 9,
                "max_tokens": 2048,
            }
        },
    )
    assert response.status_code == 422
    body = response.json()
    assert body["detail"]["code"] == "invalid_config"
    assert any("temperature" in item["field"] for item in body["detail"]["errors"])


def test_ai_test_uses_unsaved_form_values(client: TestClient, monkeypatch) -> None:
    captured: dict = {}

    def fake_test_connection(config, key):  # noqa: ANN001
        captured["config"] = config
        captured["key"] = key
        return type(
            "Result",
            (),
            {"ok": True, "message": "OK", "latency_ms": 5, "model": "test-model"},
        )()

    monkeypatch.setattr("kivora.services.settings.test_connection", fake_test_connection)

    response = client.post(
        "/api/ai/test",
        json={
            "provider": "groq",
            "base_url": "https://api.groq.com/openai/v1",
            "model": "test-model",
            "temperature": 0.1,
            "max_tokens": 512,
            "api_key": "gsk_test_key",
        },
    )
    assert response.status_code == 200
    assert response.json()["ok"] is True
    assert captured["config"].provider == "groq"
    assert captured["config"].base_url == "https://api.groq.com/openai/v1"
    assert captured["config"].model == "test-model"
    assert captured["config"].temperature == 0.1
    assert captured["config"].max_tokens == 512
    assert captured["key"] == "gsk_test_key"


def test_ai_test_suggests_provider_for_mismatched_key(client: TestClient) -> None:
    response = client.post(
        "/api/ai/test",
        json={
            "provider": "openai",
            "base_url": "https://api.openai.com/v1",
            "model": "gpt-4.1-mini",
            "api_key": "sk-or-v1-test-key-long-enough",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is False
    assert body["suggested_provider"] == "openrouter"
    assert "OpenRouter" in body["message"]


def test_saving_a_key_records_the_provider_hint(client: TestClient) -> None:
    response = client.put(
        "/api/config/ai-key",
        json={"api_key": "sk-or-v1-test-key-long-enough"},
    )
    assert response.status_code == 200
    assert response.json()["ai"]["key_hint"] == "openrouter"
    assert "sk-or-v1-test-key-long-enough" not in response.text


def test_ai_test_requires_a_key_for_remote_providers(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(secrets, "available", lambda: True)
    monkeypatch.setattr(secrets, "get_api_key", lambda: None)

    response = client.put(
        "/api/config",
        json={
            "ai": {
                "enabled": True,
                "provider": "openai",
                "base_url": "https://api.openai.com/v1",
                "model": "gpt-4.1-mini",
                "temperature": 0.2,
                "max_tokens": 2048,
            }
        },
    )
    assert response.status_code == 200

    response = client.post("/api/ai/test")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is False
    assert "API key" in body["message"]


def test_provider_presets_are_available(client: TestClient) -> None:
    response = client.get("/api/ai/providers")
    assert response.status_code == 200
    providers = {item["id"]: item for item in response.json()}
    assert {"openai", "openrouter", "groq", "ollama", "lmstudio", "custom"} <= set(providers)
    assert providers["openrouter"]["base_url"] == "https://openrouter.ai/api/v1"
    assert providers["openrouter"]["model"] == "openai/gpt-4.1-mini"


def test_ai_test_works_before_saving_settings(client: TestClient, mock_openai_server: str) -> None:
    # Testing the typed-in connection must work before it is saved.
    response = client.post(
        "/api/ai/test",
        json={
            "provider": "custom",
            "base_url": mock_openai_server,
            "model": "mock-model",
            "temperature": 0.2,
            "max_tokens": 64,
            "api_key": "test-key",
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is True, body
    assert "OK" in body["message"]
    assert body["suggested_provider"] is None


def test_ai_test_does_not_read_keyring_for_a_local_provider(
    client: TestClient, mock_openai_server: str, monkeypatch
) -> None:
    def fail_read() -> str | None:
        raise AssertionError("The keyring should not be read for a local provider")

    monkeypatch.setattr("kivora.services.settings.secrets.get_api_key", fail_read)
    response = client.post(
        "/api/ai/test",
        json={
            "provider": "custom",
            "base_url": mock_openai_server,
            "model": "mock-model",
            "temperature": 0.2,
            "max_tokens": 64,
        },
    )
    assert response.status_code == 200
    assert response.json()["ok"] is True


def test_ai_test_rejects_out_of_range_values(client: TestClient) -> None:
    response = client.post(
        "/api/ai/test",
        json={
            "provider": "custom",
            "base_url": "http://127.0.0.1:9/v1",
            "model": "mock-model",
            "temperature": 9,
            "max_tokens": 64,
        },
    )
    assert response.status_code == 422
    body = response.json()
    assert body["detail"]["code"] == "invalid_config"


def test_config_write_failure_returns_json_instead_of_plain_500(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    def fail_save(_config):  # noqa: ANN001
        raise ConfigWriteError("disk is full")

    monkeypatch.setattr(app_context.config_store, "save", fail_save)
    response = client.put("/api/config", json={"profile_name": "Maya"})
    assert response.status_code == 500
    body = response.json()
    assert body["detail"]["code"] == "config_write_failed"
    assert "disk is full" in body["detail"]["message"]


def test_secret_store_failure_returns_400(client: TestClient, monkeypatch) -> None:
    def fail_store(_value: str) -> None:
        raise SecretStoreError("credential store is locked")

    monkeypatch.setattr("kivora.services.settings.secrets.set_api_key", fail_store)
    response = client.put("/api/config/ai-key", json={"api_key": "sk-or-v1-test-key"})
    assert response.status_code == 400
    body = response.json()
    assert body["detail"]["code"] == "secret_store_failed"


def test_unhandled_exception_returns_json(client: TestClient, monkeypatch) -> None:
    def fail_config(_context):  # noqa: ANN001
        raise RuntimeError("unexpected")

    monkeypatch.setattr("kivora.services.settings.config_out", fail_config)
    response = client.get("/api/config")
    assert response.status_code == 500
    body = response.json()
    assert body["detail"]["code"] == "internal_error"


def test_existing_key_hint_is_backfilled(
    client: TestClient,
    app_context: AppContext,
    fake_secrets: dict[str, str],
) -> None:
    fake_secrets["key"] = "sk-or-v1-existing-key-long-enough"
    app_context.config_store.update({"ai": {"key_saved": True, "key_hint": None}})

    response = client.get("/api/config")
    assert response.status_code == 200
    assert response.json()["ai"]["key_hint"] == "openrouter"
    assert app_context.config.ai.key_hint == "openrouter"


def test_open_data_dir_endpoint(client: TestClient, monkeypatch) -> None:
    called: list[str] = []
    monkeypatch.setattr(
        "kivora.api.routes.diagnostics.subprocess.Popen", lambda args: called.append(args[0])
    )
    started: list[str] = []
    # Windows opens the folder through os.startfile, not a subprocess.
    monkeypatch.setattr("os.startfile", lambda path: started.append(path), raising=False)
    response = client.post("/api/diagnostics/open-data-dir")
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert called or started


def test_timezone_validation_survives_a_missing_database(monkeypatch) -> None:
    from kivora.services import time as time_service

    def missing(_name: str):
        raise time_service.ZoneInfoNotFoundError("no timezone database")

    monkeypatch.setattr(time_service, "ZoneInfo", missing)
    # Windows ships no IANA database; a real zone must not block setup.
    assert time_service.validate_timezone("America/Toronto") == "America/Toronto"
    assert time_service.validate_timezone("UTC") == "UTC"
    with pytest.raises(ValueError):
        time_service.validate_timezone("../escape")


def test_time_helpers_degrade_to_utc_without_a_database(monkeypatch) -> None:
    from datetime import UTC, datetime

    from kivora.services import time as time_service

    def missing(_name: str):
        raise time_service.ZoneInfoNotFoundError("no timezone database")

    monkeypatch.setattr(time_service, "ZoneInfo", missing)
    now = time_service.local_now("America/Toronto")
    assert now.tzinfo is not None
    assert time_service.to_local(datetime(2026, 1, 1, tzinfo=UTC), "America/Toronto").year == 2026


def test_old_limit_defaults_are_upgraded_once(tmp_path) -> None:
    import json
    from pathlib import Path

    from kivora.core.config import ConfigStore

    path = Path(tmp_path) / "config.json"
    path.write_text(
        json.dumps(
            {
                "ai": {
                    "summary_per_minute": 5,
                    "breakdown_per_minute": 3,
                    "plan_per_minute": 5,
                    "create_per_minute": 2,
                    "create_per_day": 99,
                    "daily_token_cap": 100_000,
                }
            }
        ),
        encoding="utf-8",
    )
    config = ConfigStore(path).load()
    # Values still on the old default move to the generous defaults.
    assert config.ai.summary_per_minute == 30
    assert config.ai.create_per_minute == 30
    assert config.ai.daily_token_cap == 2_000_000
    # A deliberate custom value survives.
    assert config.ai.create_per_day == 99
    saved = json.loads(path.read_text(encoding="utf-8"))
    assert saved["ai"]["limits_version"] == 2

    # After the one-time upgrade, choosing the old-looking value is respected.
    store = ConfigStore(path)
    store.load()
    store.update({"ai": {"create_per_day": 20}})
    assert ConfigStore(path).load().ai.create_per_day == 20


def test_starter_trial_requires_clerk_login_enforces_free_models_and_auto_revokes(
    client: TestClient,
    app_context: AppContext,
    fake_secrets: dict[str, str],
    monkeypatch,
) -> None:
    import time

    now = int(time.time())
    minted_with: list[str] = []

    def fake_mint(session_token: str) -> dict:
        minted_with.append(session_token)
        return {
            "token": "kivora_starter_v2.signed-payload.signature",
            "user_id": "user_2clerk999",
            "email": "student@university.edu",
            "started_at": now,
            "expires_at": now + 7 * 86_400,
        }

    monkeypatch.setattr("kivora.services.settings._mint_starter_session", fake_mint)

    # 0. Reject fake or invalid Clerk user IDs
    bad_id = client.post(
        "/api/config/starter-trial",
        json={
            "clerk_user_id": "fake_user",
            "clerk_user_email": "student@university.edu",
        },
    )
    assert bad_id.status_code == 422
    assert "clerk" in str(bad_id.json()).lower() or "authentication" in str(bad_id.json()).lower()

    # 0b. A Clerk user id without a real session token cannot activate anything
    no_token = client.post(
        "/api/config/starter-trial",
        json={
            "clerk_user_id": "user_2clerk999",
            "clerk_user_email": "student@university.edu",
        },
    )
    assert no_token.status_code == 422
    assert "sign-in" in str(no_token.json()).lower()
    assert minted_with == []

    # 1. Activate 7-day starter trial with Clerk login
    res = client.post(
        "/api/config/starter-trial",
        json={
            "clerk_user_id": "user_2clerk999",
            "clerk_user_email": "student@university.edu",
            "clerk_session_token": "sess_tok_123",
        },
    )
    assert res.status_code == 200
    ai = res.json()["ai"]
    assert ai["trial_active"] is True
    assert ai["trial_expired"] is False
    assert ai["trial_days_remaining"] == 7
    assert ai["clerk_user_id"] == "user_2clerk999"
    assert ai["clerk_user_email"] == "student@university.edu"
    assert ai["model"] == "openrouter/free"
    assert minted_with == ["sess_tok_123"]
    assert fake_secrets["key"] == "kivora_starter_v2.signed-payload.signature"

    # 2. Attempting to switch to a paid model while on starter trial is rejected
    bad = client.put(
        "/api/config",
        json={
            "ai": {
                "enabled": True,
                "provider": "openrouter",
                "base_url": "https://openrouter.ai/api/v1",
                "model": "openai/gpt-4.1",
            }
        },
    )
    assert bad.status_code == 422
    assert "free models" in str(bad.json()).lower()

    # 3. Switching to another :free model is allowed
    ok_free = client.put(
        "/api/config",
        json={
            "ai": {
                "enabled": True,
                "provider": "openrouter",
                "base_url": "https://openrouter.ai/api/v1",
                "model": "google/gemma-4-31b-it:free",
            }
        },
    )
    assert ok_free.status_code == 200
    assert ok_free.json()["ai"]["model"] == "google/gemma-4-31b-it:free"

    # 4. Fast-forward past 7 days: auto-revokes starter access
    past = int(time.time()) - 10
    app_context.config_store.update(
        {
            "ai": {
                "trial_started_at": past - 7 * 86_400,
                "trial_expires_at": past,
            }
        }
    )
    expired = client.get("/api/config")
    assert expired.status_code == 200
    exp_ai = expired.json()["ai"]
    assert exp_ai["trial_active"] is False
    assert exp_ai["trial_expired"] is True
    assert exp_ai["has_api_key"] is False
    assert "key" not in fake_secrets

    # 5. Adding a personal API key clears starter restrictions and allows paid models
    client.put("/api/config/ai-key", json={"api_key": "sk-or-v1-personal-key-12345"})
    paid_ok = client.put(
        "/api/config",
        json={
            "ai": {
                "enabled": True,
                "provider": "openrouter",
                "base_url": "https://openrouter.ai/api/v1",
                "model": "openai/gpt-4.1",
            }
        },
    )
    assert paid_ok.status_code == 200
    assert paid_ok.json()["ai"]["trial_active"] is False
    assert paid_ok.json()["ai"]["trial_expired"] is False
    assert paid_ok.json()["ai"]["model"] == "openai/gpt-4.1"


def test_starter_activation_forwards_the_session_to_the_hosted_proxy(
    client: TestClient, monkeypatch
) -> None:
    captured: dict = {}

    class FakeResponse:
        status_code = 403

        @staticmethod
        def json() -> dict:
            return {
                "error": {
                    "message": "Your 7-day free starter access has ended."
                }
            }

    def fake_post(url, **kwargs):  # noqa: ANN001
        captured["url"] = url
        captured.update(kwargs)
        return FakeResponse()

    monkeypatch.setattr("httpx.post", fake_post)
    response = client.post(
        "/api/config/starter-trial",
        json={
            "clerk_user_id": "user_2clerk999",
            "clerk_user_email": "student@university.edu",
            "clerk_session_token": "session-token-from-clerk",
        },
    )
    assert response.status_code == 422
    assert "ended" in str(response.json()).lower()
    assert captured["url"].endswith("/api/v1/starter/session")
    assert captured["headers"]["Authorization"] == "Bearer session-token-from-clerk"


def test_legacy_unsigned_starter_key_is_dropped(
    client: TestClient,
    app_context: AppContext,
    fake_secrets: dict[str, str],
) -> None:
    import time

    now = int(time.time())
    fake_secrets["key"] = "kivora_starter_v1:user_2clerk999:1700000000:verified"
    app_context.config_store.update(
        {
            "ai": {
                "key_saved": True,
                "key_hint": "openrouter",
                "clerk_user_id": "user_2clerk999",
                "clerk_user_email": "student@university.edu",
                "trial_started_at": now,
                "trial_expires_at": now + 7 * 86_400,
            }
        }
    )

    response = client.get("/api/config")
    assert response.status_code == 200
    assert response.json()["ai"]["has_api_key"] is False
    assert response.json()["ai"]["trial_active"] is False
    assert "key" not in fake_secrets
