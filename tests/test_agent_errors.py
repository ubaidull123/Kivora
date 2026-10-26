"""Gate 0 regression: a provider failure must not surface as a generic error.

Reproduces the observed production failure (``.kivora-data/logs/kivora.log``):
OpenRouter answered ``429`` during a Work run, ``langchain_openai`` re-raised it
as ``OpenAIRateLimitError`` and the chat service reported "The Agent failed
unexpectedly" with ``error_code=internal_error``.
"""

from __future__ import annotations

import json

import httpx
import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from langchain_openai.chat_models.base import (
    OpenAIAPIContextOverflowError,
    OpenAIAuthenticationError,
    OpenAIConnectionError,
    OpenAIModelNotFoundError,
    OpenAIRateLimitError,
)

from kivora.agent.errors import (
    CATEGORIES,
    AgentFailure,
    classify_exception,
    write_diagnostic,
)
from kivora.core.context import AppContext


def _response(status: int) -> httpx.Response:
    return httpx.Response(
        status, request=httpx.Request("POST", "https://provider.test/v1/chat/completions")
    )


def _rate_limit() -> OpenAIRateLimitError:
    return OpenAIRateLimitError(
        message="Provider returned error: shared pool is rate-limited",
        response=_response(429),
        body={"error": {"code": 429}},
    )


class RaisingToolModel(FakeMessagesListChatModel):
    """A tool-capable fake model whose provider call always fails."""

    error: Exception | None = None

    def bind_tools(self, tools, **kwargs):  # noqa: ANN001
        return self

    def _generate(self, *args, **kwargs):  # noqa: ANN002, ANN003
        assert self.error is not None
        raise self.error


def _enable_ai(client: TestClient) -> None:
    response = client.put(
        "/api/config",
        json={
            "ai": {
                "enabled": True,
                "provider": "ollama",
                "base_url": "http://127.0.0.1:11434/v1",
                "model": "test-model",
            }
        },
    )
    assert response.status_code == 200, response.text


def _run_failing(client: TestClient, monkeypatch, error: Exception, mode: str):  # noqa: ANN001
    _enable_ai(client)
    model = RaisingToolModel(responses=[AIMessage(content="unused")])
    model.error = error
    monkeypatch.setattr("kivora.services.chat.build_model", lambda *a, **k: model)
    conversation = client.post("/api/agent/conversations", json={}).json()
    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json={"content": "Summarise my algebra notes.", "mode": mode},
    )
    assert started.status_code == 202, started.text
    run_id = started.json()["run"]["id"]
    events = client.get(f"/api/agent/runs/{run_id}/events")
    assert events.status_code == 200
    run = client.get(f"/api/agent/runs/{run_id}").json()["run"]
    return run, events.text


def test_work_rate_limit_is_categorised_not_generic(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    run, events_text = _run_failing(client, monkeypatch, _rate_limit(), "work")

    assert run["status"] == "failed"
    assert run["error_code"] == "provider_rate_limit"
    assert "unexpectedly" not in (run["error_message"] or "").lower()

    failure = run["result"]["failure"]
    assert failure["category"] == "provider_rate_limit"
    assert failure["recoverable"] is True
    assert failure["next_step"]
    assert failure["trace_id"]

    # The same structured failure reaches the stream, so the UI can act on it.
    assert "event: message_failed" in events_text
    failed = next(
        json.loads(line[len("data: ") :])
        for block in events_text.split("\n\n")
        if "event: message_failed" in block
        for line in block.splitlines()
        if line.startswith("data: ")
    )
    assert failed["category"] == "provider_rate_limit"
    assert failed["trace_id"] == failure["trace_id"]
    assert failed["next_step"] == failure["next_step"]

    # The real traceback is preserved in redacted local diagnostics.
    log_path = app_context.paths.logs / "agent-diagnostics.jsonl"
    entries = [json.loads(line) for line in log_path.read_text().splitlines() if line]
    entry = next(item for item in entries if item["trace_id"] == failure["trace_id"])
    assert entry["category"] == "provider_rate_limit"
    assert entry["exception_type"] == "OpenAIRateLimitError"
    assert "Traceback" in entry["traceback"]
    assert "rate-limited" in entry["traceback"]


def test_ask_provider_failure_keeps_cause(
    client: TestClient, monkeypatch
) -> None:
    class FailingStream:
        def stream(self, messages):  # noqa: ANN001
            raise _rate_limit()
            yield  # pragma: no cover

    _enable_ai(client)
    monkeypatch.setattr(
        "kivora.services.chat.build_model", lambda *a, **k: FailingStream()
    )
    conversation = client.post("/api/agent/conversations", json={}).json()
    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json={"content": "Explain recursion.", "mode": "ask"},
    )
    run_id = started.json()["run"]["id"]
    client.get(f"/api/agent/runs/{run_id}/events")
    run = client.get(f"/api/agent/runs/{run_id}").json()["run"]
    assert run["status"] == "failed"
    # Previously: "The provider stopped before the reply was complete."
    assert run["error_code"] == "provider_rate_limit"
    assert run["result"]["failure"]["trace_id"]


@pytest.mark.parametrize(
    ("exc", "category", "recoverable"),
    [
        (_rate_limit(), "provider_rate_limit", True),
        (
            OpenAIAuthenticationError(message="bad key", response=_response(401), body=None),
            "provider_auth",
            False,
        ),
        (
            OpenAIModelNotFoundError(message="retired", response=_response(404), body=None),
            "provider_model_unavailable",
            False,
        ),
        (
            OpenAIAPIContextOverflowError(
                message="exceeds the context window",
                request=httpx.Request("POST", "https://p.test"),
                body=None,
            ),
            "context_length",
            True,
        ),
        (
            OpenAIConnectionError(
                message="Connection error.",
                request=httpx.Request("POST", "https://p.test"),
            ),
            "network_error",
            True,
        ),
        (NotImplementedError("bind_tools is not implemented"), "model_not_tool_capable", False),
        (RuntimeError("boom"), "unknown", False),
    ],
)
def test_classify_exception(exc: Exception, category: str, recoverable: bool) -> None:
    failure = classify_exception(exc)
    assert isinstance(failure, AgentFailure)
    assert failure.category == category
    assert failure.recoverable is recoverable
    assert failure.category in CATEGORIES
    assert failure.user_message
    assert failure.next_step
    assert failure.trace_id


def test_classify_walks_the_cause_chain() -> None:
    try:
        try:
            raise _rate_limit()
        except Exception as inner:
            raise RuntimeError("wrapper") from inner
    except RuntimeError as exc:
        assert classify_exception(exc).category == "provider_rate_limit"


def test_diagnostic_is_redacted(app_context: AppContext) -> None:
    failure = classify_exception(
        RuntimeError("leak sk-abcdefghijklmnopqrstuvwxyz0123456789 for a@b.com")
    )
    exc = RuntimeError("leak sk-abcdefghijklmnopqrstuvwxyz0123456789 for a@b.com")
    write_diagnostic(app_context.paths.logs, failure, exc, run_id="r1")
    text = (app_context.paths.logs / "agent-diagnostics.jsonl").read_text()
    assert "abcdefghijklmnopqrstuvwxyz0123456789" not in text
    assert "a@b.com" not in text
