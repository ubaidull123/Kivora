from __future__ import annotations

import threading

from fastapi.testclient import TestClient
from sqlalchemy import select

from kivora.core.context import AppContext
from kivora.models import AgentRun, Note
from kivora.services.agents import SummaryOutput


class FakeRaw:
    usage_metadata = {"input_tokens": 12, "output_tokens": 6}


def _enable_ai(client: TestClient) -> None:
    response = client.put(
        "/api/config",
        json={
            "ai": {
                "enabled": True,
                "provider": "ollama",
                "base_url": "http://127.0.0.1:11434/v1",
                "model": "test-model",
                "temperature": 0.2,
                "max_tokens": 2048,
            }
        },
    )
    assert response.status_code == 200, response.text


def _fake_model(monkeypatch) -> None:
    monkeypatch.setattr(
        "kivora.services.agents.build_model", lambda config, key: object()
    )


def test_streaming_task_emits_stages_and_completed_result(
    client: TestClient, monkeypatch
) -> None:
    _enable_ai(client)
    _fake_model(monkeypatch)

    def fake(model, schema, messages):  # noqa: ANN001
        return SummaryOutput(bullets=["One", "Two", "Three"]), FakeRaw()

    monkeypatch.setattr("kivora.services.agents.invoke_structured", fake)
    note = client.post(
        "/api/notes", json={"title": "Streamed", "body": "Stream this note."}
    ).json()

    started = client.post(
        "/api/agents/tasks",
        json={"kind": "summarize", "note_id": note["id"]},
    )
    assert started.status_code == 202, started.text
    task_id = started.json()["task_id"]

    events = client.get(f"/api/agents/tasks/{task_id}/events")
    assert events.status_code == 200
    assert "event: stage" in events.text
    assert "event: completed" in events.text
    assert "- One\\n- Two\\n- Three" in events.text


def test_cancel_stops_before_result_is_saved(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    _enable_ai(client)
    _fake_model(monkeypatch)
    provider_started = threading.Event()
    release_provider = threading.Event()

    def blocking(model, schema, messages):  # noqa: ANN001
        provider_started.set()
        assert release_provider.wait(timeout=5)
        return SummaryOutput(bullets=["One", "Two", "Three"]), FakeRaw()

    monkeypatch.setattr("kivora.services.agents.invoke_structured", blocking)
    note = client.post(
        "/api/notes", json={"title": "Cancel me", "body": "Do not save this."}
    ).json()

    started = client.post(
        "/api/agents/tasks",
        json={"kind": "summarize", "note_id": note["id"]},
    )
    assert started.status_code == 202
    task_id = started.json()["task_id"]
    assert provider_started.wait(timeout=5)

    cancelled = client.post(f"/api/agents/tasks/{task_id}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["cancelled"] is True
    release_provider.set()

    events = client.get(f"/api/agents/tasks/{task_id}/events")
    assert "event: cancelled" in events.text
    with app_context.db.session() as session:
        stored = session.get(Note, note["id"])
        assert stored is not None
        assert stored.summary is None
        run = session.scalar(select(AgentRun).order_by(AgentRun.started_at.desc()))
        assert run is not None
        assert run.status == "cancelled"

    missing = client.post("/api/agents/tasks/missing/cancel")
    assert missing.status_code == 404
