from __future__ import annotations

from fastapi.testclient import TestClient

from kivora.core import secrets


def test_config_round_trip(client: TestClient) -> None:
    response = client.get("/api/config")
    assert response.status_code == 200
    body = response.json()
    assert body["ai"]["enabled"] is False
    assert body["ai"]["has_api_key"] is False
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


def test_api_key_is_never_returned(
    client: TestClient, monkeypatch
) -> None:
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


def test_ai_test_is_disabled_by_default(client: TestClient) -> None:
    response = client.post("/api/ai/test")
    assert response.status_code == 200
    body = response.json()
    assert body["ok"] is False
    assert "Enable AI" in body["message"]


def test_ai_test_requires_a_key_for_remote_providers(
    client: TestClient, monkeypatch
) -> None:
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
    ids = {item["id"] for item in response.json()}
    assert {"openai", "openrouter", "groq", "ollama", "lmstudio", "custom"} <= ids


def test_open_data_dir_endpoint(client: TestClient, monkeypatch) -> None:
    called: list[str] = []
    monkeypatch.setattr("kivora.api.routes.diagnostics.subprocess.Popen", lambda args: called.append(args[0]))
    response = client.post("/api/diagnostics/open-data-dir")
    assert response.status_code == 200
    assert response.json() == {"ok": True}
    assert called
