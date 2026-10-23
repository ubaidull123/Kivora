from __future__ import annotations

import threading

from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage
from sqlalchemy import select

from kivora.core.context import AppContext
from kivora.models import ChatConversation, ChatMessage, ChatRun
from kivora.services.chat import ChatService


class FakeChunk:
    def __init__(self, text: str) -> None:
        self.content = text
        self.usage_metadata = {"input_tokens": 4, "output_tokens": 2}


class FakeModel:
    def __init__(self, chunks: list[str] | None = None, blocker: threading.Event | None = None) -> None:
        self.chunks = chunks or ["Hello", " from Kivora."]
        self.blocker = blocker

    def stream(self, messages):  # noqa: ANN001
        for chunk in self.chunks:
            yield FakeChunk(chunk)
            if self.blocker is not None:
                self.blocker.wait(timeout=5)


class ToolModel(FakeMessagesListChatModel):
    """A fake Deep Agents model that supports tool binding."""

    def bind_tools(self, tools, **kwargs):  # noqa: ANN001
        return self


def _enable_ai(
    client: TestClient,
    *,
    chat_models: list[dict[str, str]] | None = None,
    default_chat_model: str | None = None,
) -> None:
    response = client.put(
        "/api/config",
        json={
            "ai": {
                "enabled": True,
                "provider": "ollama",
                "base_url": "http://127.0.0.1:11434/v1",
                "model": "test-model",
                "chat_models": chat_models or [],
                "default_chat_model": default_chat_model,
            }
        },
    )
    assert response.status_code == 200, response.text


def _fake_chat_model(monkeypatch, model) -> None:  # noqa: ANN001
    monkeypatch.setattr(
        "kivora.services.chat.build_model", lambda *args, **kwargs: model
    )


def test_chat_config_accepts_one_to_five_models(client: TestClient) -> None:
    models = [
        {"id": f"model-{index}", "label": f"Model {index}", "model": f"m-{index}"}
        for index in range(5)
    ]
    _enable_ai(client, chat_models=models, default_chat_model="model-0")
    response = client.get("/api/config")
    assert response.status_code == 200
    assert len(response.json()["ai"]["chat_models"]) == 5
    assert response.json()["ai"]["default_chat_model"] == "model-0"

    too_many = client.put(
        "/api/config",
        json={
            "ai": {
                "chat_models": [
                    {
                        "id": f"extra-{index}",
                        "label": f"Extra {index}",
                        "model": f"extra-{index}",
                    }
                    for index in range(6)
                ]
            }
        },
    )
    assert too_many.status_code == 422

    duplicate = client.put(
        "/api/config",
        json={
            "ai": {
                "chat_models": [
                    {"id": "same", "label": "One", "model": "same-model"},
                    {"id": "same-2", "label": "Two", "model": "same-model"},
                ]
            }
        },
    )
    assert duplicate.status_code == 422


def test_conversation_crud_and_search(client: TestClient) -> None:
    created = client.post("/api/agent/conversations", json={})
    assert created.status_code == 201, created.text
    conversation = created.json()
    assert conversation["title"] == "New conversation"

    updated = client.patch(
        f"/api/agent/conversations/{conversation['id']}",
        json={"title": "Biology revision"},
    )
    assert updated.status_code == 200
    assert updated.json()["title"] == "Biology revision"

    listed = client.get("/api/agent/conversations?q=Biology")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1

    archived = client.patch(
        f"/api/agent/conversations/{conversation['id']}",
        json={"archived": True},
    )
    assert archived.status_code == 200
    assert client.get("/api/agent/conversations").json()["total"] == 0
    assert (
        client.get("/api/agent/conversations?archived=true").json()["total"] == 1
    )

    deleted = client.delete(f"/api/agent/conversations/{conversation['id']}")
    assert deleted.status_code == 204
    assert client.get(f"/api/agent/conversations/{conversation['id']}").status_code == 404


def test_ask_message_streams_and_persists(client: TestClient, monkeypatch) -> None:
    _enable_ai(client)
    _fake_chat_model(monkeypatch, FakeModel())
    conversation = client.post("/api/agent/conversations", json={}).json()

    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json={"content": "Explain recursion.", "mode": "ask"},
    )
    assert started.status_code == 202, started.text
    payload = started.json()
    run_id = payload["run"]["id"]
    assert payload["assistant_message"]["status"] == "streaming"

    events = client.get(f"/api/agent/runs/{run_id}/events")
    assert events.status_code == 200
    assert "event: message_started" in events.text
    assert "event: message_delta" in events.text
    assert "event: message_completed" in events.text
    assert "Hello" in events.text

    detail = client.get(f"/api/agent/conversations/{conversation['id']}").json()
    assistant = detail["messages"][-1]
    assert assistant["status"] == "completed"
    assert assistant["content"] == "Hello from Kivora."
    assert detail["active_run"] is None
    assert detail["title"] == "Explain recursion."


def test_work_uses_deep_agents_tool_loop(
    client: TestClient, monkeypatch
) -> None:
    _enable_ai(client)
    note = client.post(
        "/api/notes",
        json={"title": "Algebra notes", "body": "Linear equations and eigenvectors."},
    ).json()
    model = ToolModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "search_workspace",
                        "args": {"query": "algebra"},
                        "id": "call_search",
                    }
                ],
            ),
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "read_note",
                        "args": {"note_id": note["id"]},
                        "id": "call_read",
                    }
                ],
            ),
            AIMessage(content="I read the algebra note."),
        ]
    )
    _fake_chat_model(monkeypatch, model)
    conversation = client.post("/api/agent/conversations", json={}).json()

    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json={"content": "Find and read my algebra notes.", "mode": "work"},
    )
    assert started.status_code == 202, started.text
    run_id = started.json()["run"]["id"]
    events = client.get(f"/api/agent/runs/{run_id}/events")
    assert events.status_code == 200
    assert events.text.count("event: tool_started") >= 2
    assert events.text.count("event: tool_completed") >= 2
    assert "search_workspace" in events.text
    assert "read_note" in events.text
    assert "event: message_completed" in events.text
    assert "Linear equations and eigenvectors." not in events.text

    detail = client.get(f"/api/agent/conversations/{conversation['id']}").json()
    assert detail["messages"][-1]["status"] == "completed"
    assert detail["messages"][-1]["mode"] == "work"
    assert detail["messages"][-1]["content"] == "I read the algebra note."


def test_work_resolves_pinned_chat_models(
    client: TestClient, monkeypatch
) -> None:
    """Work mode resolves the run's pinned model without crashing (B-071)."""
    _enable_ai(
        client,
        chat_models=[
            {"id": "model-0", "label": "Model 0", "model": "m-0"},
            {"id": "model-1", "label": "Model 1", "model": "m-1"},
        ],
        default_chat_model="model-0",
    )
    model = ToolModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "search_workspace",
                        "args": {"query": "algebra"},
                        "id": "call_search",
                    }
                ],
            ),
            AIMessage(content="Found it via the pinned model."),
        ]
    )
    _fake_chat_model(monkeypatch, model)
    conversation = client.post("/api/agent/conversations", json={}).json()

    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json={
            "content": "Find my algebra notes.",
            "mode": "work",
            "model_id": "model-1",
        },
    )
    assert started.status_code == 202, started.text
    run_id = started.json()["run"]["id"]
    events = client.get(f"/api/agent/runs/{run_id}/events")
    assert events.status_code == 200
    assert "event: tool_started" in events.text
    assert "search_workspace" in events.text
    assert "event: message_completed" in events.text

    detail = client.get(f"/api/agent/conversations/{conversation['id']}").json()
    assert detail["messages"][-1]["status"] == "completed"
    assert detail["messages"][-1]["model_id"] == "model-1"


def test_work_reports_models_without_tool_calling(
    client: TestClient, monkeypatch
) -> None:
    _enable_ai(client)
    _fake_chat_model(monkeypatch, FakeModel(["This should not be used."]))
    conversation = client.post("/api/agent/conversations", json={}).json()
    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json={"content": "Find my notes.", "mode": "work"},
    )
    assert started.status_code == 202, started.text
    run_id = started.json()["run"]["id"]
    events = client.get(f"/api/agent/runs/{run_id}/events")
    assert events.status_code == 200
    assert "event: message_failed" in events.text
    assert "tool_calling_unsupported" in events.text
    detail = client.get(f"/api/agent/conversations/{conversation['id']}").json()
    assert detail["messages"][-1]["status"] == "failed"


def test_cancel_stops_streaming_and_marks_message(
    client: TestClient, monkeypatch
) -> None:
    _enable_ai(client)
    release = threading.Event()
    _fake_chat_model(monkeypatch, FakeModel(["Start"], blocker=release))
    conversation = client.post("/api/agent/conversations", json={}).json()
    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json={"content": "Write a long answer.", "mode": "ask"},
    )
    assert started.status_code == 202
    run_id = started.json()["run"]["id"]

    # Wait until the worker has emitted at least the first delta.
    for _ in range(30):
        status = client.get(f"/api/agent/runs/{run_id}")
        if status.status_code == 200 and status.json()["run"]["events"]:
            break
        threading.Event().wait(0.05)
    cancelled = client.post(f"/api/agent/runs/{run_id}/cancel")
    assert cancelled.status_code == 200
    release.set()
    events = client.get(f"/api/agent/runs/{run_id}/events")
    assert "event: generation_cancelled" in events.text
    detail = client.get(f"/api/agent/conversations/{conversation['id']}").json()
    assert detail["messages"][-1]["status"] == "cancelled"
    assert detail["messages"][-1]["content"] == "Start"


def test_recovery_marks_stale_runs_interrupted(app_context: AppContext) -> None:
    with app_context.db.session() as session:
        conversation = ChatConversation(title="Stale")
        session.add(conversation)
        session.flush()
        message = ChatMessage(
            conversation_id=conversation.id,
            role="assistant",
            content="partial",
            status="streaming",
            mode="ask",
        )
        session.add(message)
        session.flush()
        run = ChatRun(
            conversation_id=conversation.id,
            assistant_message_id=message.id,
            mode="ask",
            status="running",
        )
        session.add(run)
        session.commit()

    count = ChatService(app_context).recover_interrupted_runs()
    assert count == 1
    with app_context.db.session() as session:
        run = session.scalar(select(ChatRun))
        message = session.scalar(select(ChatMessage))
        assert run is not None and run.status == "interrupted"
        assert message is not None and message.status == "interrupted"


def test_work_artifact_requires_approval_and_resumes(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    from kivora.artifacts import Block
    from kivora.models import Artifact
    from kivora.services.agents import CreatorOutput

    _enable_ai(client)
    model = ToolModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "create_artifact",
                        "args": {
                            "request": "Create a short linear algebra revision guide.",
                            "format": "md",
                            "title": "Linear algebra revision",
                        },
                        "id": "call_artifact",
                    }
                ],
            ),
            AIMessage(content="The revision guide is ready."),
        ]
    )
    _fake_chat_model(monkeypatch, model)
    monkeypatch.setattr(
        "kivora.services.agents.build_model", lambda *args, **kwargs: object()
    )

    def fake_creator(model, schema, messages):  # noqa: ANN001
        return (
            CreatorOutput(
                title="Linear algebra revision",
                blocks=[
                    Block(
                        type="paragraph",
                        text="Eigenvectors keep their direction under a linear map.",
                    )
                ],
            ),
            None,
        )

    monkeypatch.setattr("kivora.services.agents.invoke_structured", fake_creator)
    conversation = client.post("/api/agent/conversations", json={}).json()
    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json={"content": "Make a revision guide.", "mode": "work"},
    )
    assert started.status_code == 202, started.text
    run_id = started.json()["run"]["id"]

    approval_events = client.get(f"/api/agent/runs/{run_id}/events")
    assert approval_events.status_code == 200
    assert "event: approval_required" in approval_events.text
    detail = client.get(f"/api/agent/conversations/{conversation['id']}").json()
    assert detail["runs"][0]["status"] == "awaiting_approval"
    assert detail["runs"][0]["result"]["pending_approval"][0]["name"] == "create_artifact"

    approval = client.post(
        f"/api/agent/runs/{run_id}/approve",
        json={"decisions": [{"type": "approve"}]},
    )
    assert approval.status_code == 200, approval.text
    completed = client.get(f"/api/agent/runs/{run_id}/events")
    assert "event: artifact_created" in completed.text
    assert "event: message_completed" in completed.text
    detail = client.get(f"/api/agent/conversations/{conversation['id']}").json()
    assert detail["messages"][-1]["status"] == "completed"

    with app_context.db.session() as session:
        artifact = session.scalar(select(Artifact))
        assert artifact is not None
        assert artifact.chat_run_id == run_id
        assert (app_context.paths.artifacts / (artifact.storage_path or "")).is_file()


def test_work_summary_uses_selected_note_context(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    from kivora.models import Note
    from kivora.services.agents import SummaryOutput

    _enable_ai(client)
    note = client.post(
        "/api/notes",
        json={
            "title": "Eigenvalues",
            "body": "An eigenvector keeps its direction under a linear transformation.",
        },
    ).json()
    model = ToolModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "summarize_note",
                        "args": {"note_id": note["id"]},
                        "id": "call_summary",
                    }
                ],
            ),
            AIMessage(content="The note summary is saved."),
        ]
    )
    _fake_chat_model(monkeypatch, model)
    monkeypatch.setattr(
        "kivora.services.agents.build_model", lambda *args, **kwargs: object()
    )

    def fake_summary(model, schema, messages):  # noqa: ANN001
        assert "Eigenvalues" in str(messages)
        return SummaryOutput(bullets=["One", "Two", "Three"]), None

    monkeypatch.setattr("kivora.services.agents.invoke_structured", fake_summary)
    conversation = client.post("/api/agent/conversations", json={}).json()
    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json={
            "content": "Summarize this note.",
            "mode": "work",
            "context_type": "note",
            "context_id": note["id"],
        },
    )
    assert started.status_code == 202, started.text
    run_id = started.json()["run"]["id"]
    events = client.get(f"/api/agent/runs/{run_id}/events")
    assert "event: approval_required" in events.text
    approval = client.post(
        f"/api/agent/runs/{run_id}/approve",
        json={"decisions": [{"type": "approve"}]},
    )
    assert approval.status_code == 200, approval.text
    completed = client.get(f"/api/agent/runs/{run_id}/events")
    assert "event: tool_completed" in completed.text
    assert "summarize_note" in completed.text
    with app_context.db.session() as session:
        stored = session.get(Note, note["id"])
        assert stored is not None
        assert stored.summary == "- One\n- Two\n- Three"


def test_chat_task_sequence_numbers_stay_monotonic_after_trim() -> None:
    from kivora.services.chat_runs import ChatTask

    task = ChatTask(run_id="r", conversation_id="c")
    seen = 0
    delivered = 0
    for index in range(1_100):
        seq = task.add_event("message_delta", {"i": index})
        assert seq > seen
        for item in task.after(seen):
            seen = item.seq
            delivered += 1
    assert delivered == 1_100
    assert len(task.events) <= 1_000
