"""settings.json — user-adjustable Kivora limits (D-27)."""

from __future__ import annotations

import json
import threading
from pathlib import Path

from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage

from kivora.agent.runtime import WorkAgentRuntime
from kivora.api.app import create_app
from kivora.core.context import AppContext
from kivora.core.settings import SETTINGS_RANGES, load_settings

# --------------------------------------------------------------------------
# Loader
# --------------------------------------------------------------------------


def test_defaults_when_missing_and_file_created(tmp_path: Path) -> None:
    settings = load_settings(tmp_path / "settings.json")
    assert settings.chat_per_minute == 60
    assert settings.agent_tool_call_limit == 8
    assert settings.agent_wall_seconds == 180
    assert settings.agent_recursion_limit == 36

    created = json.loads((tmp_path / "settings.json").read_text(encoding="utf-8"))
    assert created["chat_per_minute"] == 60
    assert "_comment" in created


def test_values_are_clamped_to_safe_ranges(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps(
            {
                "chat_per_minute": 0,
                "agent_tool_call_limit": 10_000,
                "agent_wall_seconds": -5,
                "agent_recursion_limit": 1,
            }
        ),
        encoding="utf-8",
    )
    settings = load_settings(path)
    for key, value in {
        "chat_per_minute": settings.chat_per_minute,
        "agent_tool_call_limit": settings.agent_tool_call_limit,
        "agent_wall_seconds": settings.agent_wall_seconds,
        "agent_recursion_limit": settings.agent_recursion_limit,
    }.items():
        low, high = SETTINGS_RANGES[key]
        assert low <= value <= high


def test_mistyped_and_unknown_keys_are_ignored(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(
        json.dumps(
            {
                "chat_per_minute": "five",
                "agent_tool_call_limit": True,
                "agent_wall_seconds": 120.5,
                "unknown_key": 42,
            }
        ),
        encoding="utf-8",
    )
    settings = load_settings(path)
    assert settings.chat_per_minute == 60
    assert settings.agent_tool_call_limit == 8
    assert settings.agent_wall_seconds == 180


def test_malformed_file_falls_back_to_defaults(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text("{not json", encoding="utf-8")
    settings = load_settings(path)
    assert settings.chat_per_minute == 60


def test_editing_the_file_changes_limits(tmp_path: Path) -> None:
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"chat_per_minute": 25}), encoding="utf-8")
    assert load_settings(path).chat_per_minute == 25


# --------------------------------------------------------------------------
# Behavior: the limits the file controls
# --------------------------------------------------------------------------


class ToolModel(FakeMessagesListChatModel):
    """A fake Deep Agents model that supports tool binding."""

    def bind_tools(self, tools, **kwargs):  # noqa: ANN001
        return self


def _client_with_settings(tmp_path: Path, values: dict) -> TestClient:
    """A fresh app whose settings.json is written before startup."""
    (tmp_path / "settings.json").write_text(json.dumps(values), encoding="utf-8")
    context = AppContext.create(data_dir=tmp_path, debug=False)
    app = create_app(context)
    return TestClient(app, raise_server_exceptions=False)


def test_chat_rate_limit_comes_from_settings(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setattr(
        "kivora.services.chat.build_model",
        lambda *args, **kwargs: ToolModel(responses=[AIMessage(content="hi")]),
    )
    with _client_with_settings(tmp_path, {"chat_per_minute": 1}) as client:
        config = client.put(
            "/api/config",
            json={
                "ai": {
                    "enabled": True,
                    "provider": "ollama",
                    "base_url": "http://127.0.0.1:11434/v1",
                    "model": "test-model",
                    "chat_models": [],
                }
            },
        )
        assert config.status_code == 200, config.text

        first_conversation = client.post("/api/agent/conversations", json={}).json()
        first = client.post(
            f"/api/agent/conversations/{first_conversation['id']}/messages",
            json={"content": "one", "mode": "ask"},
        )
        assert first.status_code == 202, first.text

        second_conversation = client.post("/api/agent/conversations", json={}).json()
        second = client.post(
            f"/api/agent/conversations/{second_conversation['id']}/messages",
            json={"content": "two", "mode": "ask"},
        )
        assert second.status_code == 429, second.text
        assert second.json()["detail"]["code"] == "rate_limited", second.text


def test_agent_tool_budget_comes_from_settings(
    tmp_path: Path,
) -> None:
    with _client_with_settings(tmp_path, {"agent_tool_call_limit": 3}):
        context = AppContext.create(data_dir=tmp_path, debug=False)
        runtime = WorkAgentRuntime(
            context,
            model=FakeMessagesListChatModel(responses=[]),
            model_name="test-model",
            run_id="r",
            conversation_id="c",
            assistant_message_id="m",
            context_type=None,
            context_id=None,
            context_label=None,
            context_text="",
            history_text="",
            checkpoints_path=str(tmp_path / "ck.sqlite"),
            emit=lambda *args, **kwargs: None,
            cancel_event=threading.Event(),
        )
        assert runtime._tool_call_limit == 3
        assert runtime.guard.max_calls == 3
