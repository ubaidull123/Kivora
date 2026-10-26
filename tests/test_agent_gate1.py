"""Gate 1 — durable conversations, resumable ordered streams, validated states.

Spec §12 Gate 1 PASS: two runs in one conversation, refresh while streaming,
restart, resume/approve, cancel, and inspect correct history/receipts.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from sqlalchemy import select
from test_chat import FakeModel, ToolModel, _enable_ai, _fake_chat_model

from alembic import command
from kivora.agent.guard import ToolLoopGuard
from kivora.agent.receipts import ReceiptStore, reconcile_interrupted
from kivora.agent.run_states import (
    TERMINAL_STATES,
    TRANSITIONS,
    InvalidRunTransition,
    can_transition,
    transition,
)
from kivora.core.context import AppContext
from kivora.models import ChatMessage, ChatRun, RunEvent, ToolReceipt
from kivora.services.chat import ChatService
from kivora.services.chat_runs import registry


def _parse_sse(text: str) -> list[dict]:
    events = []
    for block in text.split("\n\n"):
        fields = {}
        for line in block.splitlines():
            if line.startswith(("id: ", "event: ", "data: ")):
                key, _, value = line.partition(": ")
                fields[key] = value
        if "data" in fields:
            payload = json.loads(fields["data"])
            payload["_event"] = fields.get("event")
            payload["_id"] = fields.get("id")
            events.append(payload)
    return events


def _ask(client: TestClient, conversation_id: str, text: str, **extra) -> dict:  # noqa: ANN003
    response = client.post(
        f"/api/agent/conversations/{conversation_id}/messages",
        json={"content": text, "mode": "ask", **extra},
    )
    assert response.status_code == 202, response.text
    return response.json()


# --------------------------------------------------------------------------
# State machine
# --------------------------------------------------------------------------


class _Run:
    def __init__(self, status: str) -> None:
        self.status = status


def test_state_machine_covers_every_spec_state() -> None:
    spec = {
        "queued",
        "planning",
        "running",
        "awaiting_approval",
        "cancelling",
        "cancelled",
        "failed",
        "completed",
        "interrupted",
    }
    assert set(TRANSITIONS) == spec
    assert spec >= TERMINAL_STATES


@pytest.mark.parametrize("terminal", sorted(TERMINAL_STATES))
def test_terminal_states_never_move(terminal: str) -> None:
    for target in TRANSITIONS:
        if target != terminal:
            assert not can_transition(terminal, target)
    run = _Run(terminal)
    with pytest.raises(InvalidRunTransition):
        transition(run, "running")
    assert transition(run, "completed", strict=False) is (terminal == "completed")
    assert run.status == terminal


def test_valid_transition_path() -> None:
    run = _Run("queued")
    for step in ("running", "awaiting_approval", "running", "cancelling", "cancelled"):
        assert transition(run, step)
        assert run.status == step
    with pytest.raises(InvalidRunTransition):
        transition(_Run("queued"), "awaiting_approval")
    with pytest.raises(InvalidRunTransition):
        transition(_Run("queued"), "nonsense")


# --------------------------------------------------------------------------
# Two runs in one conversation, ordered journal, resumable stream
# --------------------------------------------------------------------------


def test_two_runs_share_one_conversation_with_ordered_journals(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    _enable_ai(client)
    _fake_chat_model(monkeypatch, FakeModel(["First", " answer."]))
    conversation = client.post("/api/agent/conversations", json={}).json()

    first = _ask(client, conversation["id"], "What is a derivative?")
    client.get(f"/api/agent/runs/{first['run']['id']}/events")
    _fake_chat_model(monkeypatch, FakeModel(["Second", " answer."]))
    second = _ask(client, conversation["id"], "And an integral?")
    client.get(f"/api/agent/runs/{second['run']['id']}/events")

    assert first["run"]["id"] != second["run"]["id"]
    detail = client.get(f"/api/agent/conversations/{conversation['id']}").json()
    assert [m["role"] for m in detail["messages"]] == ["user", "assistant"] * 2
    assert [m["content"] for m in detail["messages"] if m["role"] == "assistant"] == [
        "First answer.",
        "Second answer.",
    ]
    assert [r["status"] for r in detail["runs"]] == ["completed", "completed"]
    assert detail["active_run"] is None

    with app_context.db.session() as session:
        for run_id in (first["run"]["id"], second["run"]["id"]):
            seqs = list(
                session.scalars(
                    select(RunEvent.seq).where(RunEvent.run_id == run_id).order_by(RunEvent.seq)
                )
            )
            assert seqs, "journal must hold the run's events"
            assert seqs == sorted(set(seqs)), "seq is strictly increasing"


def test_sse_payload_has_canonical_envelope(client: TestClient, monkeypatch) -> None:
    _enable_ai(client)
    _fake_chat_model(monkeypatch, FakeModel())
    conversation = client.post("/api/agent/conversations", json={}).json()
    run_id = _ask(client, conversation["id"], "Explain recursion.")["run"]["id"]
    events = _parse_sse(client.get(f"/api/agent/runs/{run_id}/events").text)
    assert events
    for item in events:
        assert item["run_id"] == run_id
        assert item["event_id"] == item["seq"] == int(item["_id"])
        assert item["timestamp"].endswith("+00:00")
        assert "type" in item
    types = [item["type"] for item in events]
    assert "message_delta" in types
    assert types[-1] == "message_final"


def test_last_event_id_resumes_without_replaying_old_events(
    client: TestClient, monkeypatch
) -> None:
    _enable_ai(client)
    _fake_chat_model(monkeypatch, FakeModel(["a", "b", "c"]))
    conversation = client.post("/api/agent/conversations", json={}).json()
    run_id = _ask(client, conversation["id"], "Count.")["run"]["id"]
    everything = _parse_sse(client.get(f"/api/agent/runs/{run_id}/events").text)
    assert len(everything) >= 4
    cut = everything[1]["seq"]

    resumed = _parse_sse(
        client.get(
            f"/api/agent/runs/{run_id}/events", headers={"Last-Event-ID": str(cut)}
        ).text
    )
    assert [e["seq"] for e in resumed] == [e["seq"] for e in everything if e["seq"] > cut]
    assert resumed[-1]["type"] == "message_final"

    bad = client.get(
        f"/api/agent/runs/{run_id}/events", headers={"Last-Event-ID": "not-a-number"}
    )
    assert bad.status_code == 400


def test_stream_replays_from_journal_after_restart(
    client: TestClient, monkeypatch
) -> None:
    _enable_ai(client)
    _fake_chat_model(monkeypatch, FakeModel())
    conversation = client.post("/api/agent/conversations", json={}).json()
    run_id = _ask(client, conversation["id"], "Explain recursion.")["run"]["id"]
    live = _parse_sse(client.get(f"/api/agent/runs/{run_id}/events").text)

    registry._tasks.clear()  # a new server process has no in-memory tasks

    replay = client.get(f"/api/agent/runs/{run_id}/events")
    assert replay.status_code == 200
    events = _parse_sse(replay.text)
    assert events, "durable journal must answer after restart"
    assert events[-1]["type"] == "message_final"
    journaled = [e["seq"] for e in live if e["type"] != "message_delta"]
    assert [e["seq"] for e in events] == journaled
    assert client.get("/api/agent/runs/01HZZZZZZZZZZZZZZZZZZZZZZZ/events").status_code == 404


# --------------------------------------------------------------------------
# Idempotent submit
# --------------------------------------------------------------------------


def test_duplicate_client_request_id_does_not_start_a_second_run(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    _enable_ai(client)
    _fake_chat_model(monkeypatch, FakeModel())
    conversation = client.post("/api/agent/conversations", json={}).json()
    key = "req-12345678-aaaa"
    first = _ask(client, conversation["id"], "Explain recursion.", client_request_id=key)
    client.get(f"/api/agent/runs/{first['run']['id']}/events")
    again = _ask(client, conversation["id"], "Explain recursion.", client_request_id=key)

    assert first["duplicate"] is False
    assert again["duplicate"] is True
    assert again["run"]["id"] == first["run"]["id"]
    assert again["user_message"]["id"] == first["user_message"]["id"]
    with app_context.db.session() as session:
        assert len(session.scalars(select(ChatRun)).all()) == 1
        users = session.scalars(select(ChatMessage).where(ChatMessage.role == "user")).all()
        assert len(users) == 1


# --------------------------------------------------------------------------
# Cancel
# --------------------------------------------------------------------------


def test_cancel_persists_cancelling_then_cancelled(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    _enable_ai(client)
    release = threading.Event()
    _fake_chat_model(monkeypatch, FakeModel(["Start", " more"], blocker=release))
    conversation = client.post("/api/agent/conversations", json={}).json()
    run_id = _ask(client, conversation["id"], "Write a long answer.")["run"]["id"]
    for _ in range(60):
        if client.get(f"/api/agent/runs/{run_id}").json()["run"]["events"]:
            break
        threading.Event().wait(0.05)

    assert client.post(f"/api/agent/runs/{run_id}/cancel").status_code == 200
    with app_context.db.session() as session:
        assert session.get(ChatRun, run_id).status in {"cancelling", "cancelled"}
    release.set()
    events = _parse_sse(client.get(f"/api/agent/runs/{run_id}/events").text)
    assert events[-1]["type"] == "run_finished"
    with app_context.db.session() as session:
        assert session.get(ChatRun, run_id).status == "cancelled"
    # A cancelled run is terminal: later transitions are refused.
    assert not can_transition("cancelled", "completed")


# --------------------------------------------------------------------------
# Restart + approve + receipts (Work mode, real LangGraph checkpoint file)
# --------------------------------------------------------------------------


def _artifact_model() -> ToolModel:
    return ToolModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "create_artifact",
                        "args": {
                            "request": "Revision guide",
                            "format": "md",
                            "title": "Guide",
                            "content": "# Guide\n\nEigenvectors keep direction.",
                        },
                        "id": "call_artifact",
                    }
                ],
            ),
            AIMessage(content="The guide is ready."),
        ]
    )


def test_approval_survives_restart_and_leaves_receipts(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    _enable_ai(client)
    _fake_chat_model(monkeypatch, _artifact_model())
    conversation = client.post("/api/agent/conversations", json={}).json()
    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json={"content": "Make a revision guide.", "mode": "work"},
    )
    run_id = started.json()["run"]["id"]
    paused = _parse_sse(client.get(f"/api/agent/runs/{run_id}/events").text)
    assert any(e["type"] == "approval_required" for e in paused)
    last_before = max(e["seq"] for e in paused)

    # Simulate the app closing and reopening: no live tasks, startup recovery runs.
    registry._tasks.clear()
    assert ChatService(app_context).recover_interrupted_runs() == 0
    with app_context.db.session() as session:
        assert session.get(ChatRun, run_id).status == "awaiting_approval"
    pending = client.get(f"/api/agent/runs/{run_id}").json()["run"]
    assert pending["result"]["pending_approval"][0]["name"] == "create_artifact"
    # The paused stream is still inspectable from the journal.
    replay = _parse_sse(client.get(f"/api/agent/runs/{run_id}/events").text)
    assert any(e["type"] == "approval_required" for e in replay)

    approval = client.post(
        f"/api/agent/runs/{run_id}/approve", json={"decisions": [{"type": "approve"}]}
    )
    assert approval.status_code == 200, approval.text
    resumed = _parse_sse(
        client.get(
            f"/api/agent/runs/{run_id}/events", headers={"Last-Event-ID": str(last_before)}
        ).text
    )
    assert resumed and min(e["seq"] for e in resumed) > last_before
    assert resumed[-1]["type"] == "message_final"

    detail = client.get(f"/api/agent/conversations/{conversation['id']}").json()
    assert detail["messages"][-1]["status"] == "completed"
    assert detail["runs"][0]["status"] == "completed"

    receipts = client.get(f"/api/agent/runs/{run_id}/receipts").json()["receipts"]
    writes = [r for r in receipts if r["tool"] == "create_artifact"]
    assert len(writes) == 1
    assert writes[0]["status"] == "completed"
    assert writes[0]["side_effect"] == "write"
    assert client.get("/api/agent/runs/01HZZZZZZZZZZZZZZZZZZZZZZZ/receipts").status_code == 404


# --------------------------------------------------------------------------
# Receipts: idempotent writes and crash reconciliation
# --------------------------------------------------------------------------


def _run_row(app_context: AppContext) -> tuple[str, str]:
    from kivora.models import ChatConversation

    with app_context.db.session() as session:
        conversation = ChatConversation(title="Receipts")
        session.add(conversation)
        session.flush()
        run = ChatRun(conversation_id=conversation.id, mode="work", status="running")
        session.add(run)
        session.commit()
        return conversation.id, run.id


def test_completed_write_is_not_repeated_after_runtime_rebuild(
    app_context: AppContext,
) -> None:
    conversation_id, run_id = _run_row(app_context)
    calls: list[int] = []

    def action() -> str:
        calls.append(1)
        return json.dumps({"artifact": {"id": "a1"}})

    args = {"request": "r", "format": "md"}
    first = ToolLoopGuard(
        receipts=ReceiptStore(app_context, run_id=run_id, conversation_id=conversation_id)
    )
    assert "artifact" in first.run("create_artifact", args, action)

    # An approval resume rebuilds the runtime and guard: memory is gone.
    rebuilt = ToolLoopGuard(
        receipts=ReceiptStore(app_context, run_id=run_id, conversation_id=conversation_id)
    )
    result = json.loads(rebuilt.run("create_artifact", args, action))
    assert len(calls) == 1
    assert "already completed" in result["notice"]


def test_interrupted_write_is_reconciled_and_never_auto_repeated(
    app_context: AppContext,
) -> None:
    conversation_id, run_id = _run_row(app_context)
    store = ReceiptStore(app_context, run_id=run_id, conversation_id=conversation_id)
    args = {"note_id": "n1"}
    store.begin("summarize_note", args)  # crash: never finished

    assert reconcile_interrupted(app_context, run_id) == 1
    with app_context.db.session() as session:
        receipt = session.scalar(select(ToolReceipt))
        assert receipt.status == "interrupted"

    calls: list[int] = []
    guard = ToolLoopGuard(receipts=store)
    result = json.loads(guard.run("summarize_note", args, lambda: calls.append(1) or "{}"))
    assert calls == []
    assert "outcome is unknown" in result["error"]


def test_failed_tool_is_recorded_and_exception_is_marked(
    app_context: AppContext,
) -> None:
    conversation_id, run_id = _run_row(app_context)
    guard = ToolLoopGuard(
        receipts=ReceiptStore(app_context, run_id=run_id, conversation_id=conversation_id)
    )

    def boom() -> str:
        raise RuntimeError("disk full")

    with pytest.raises(RuntimeError):
        guard.run("read_note", {"note_id": "x"}, boom)
    guard.run("search_workspace", {"query": "q"}, lambda: json.dumps({"error": "bad"}))
    with app_context.db.session() as session:
        rows = {r.tool: r for r in session.scalars(select(ToolReceipt)).all()}
    assert rows["read_note"].status == "failed"
    assert "disk full" in rows["read_note"].error
    assert rows["search_workspace"].status == "failed"


# --------------------------------------------------------------------------
# Migration: history is preserved
# --------------------------------------------------------------------------


def test_migration_0012_backfills_legacy_events(tmp_path: Path) -> None:
    db = tmp_path / "legacy.db"
    config = Config()
    config.set_main_option(
        "script_location", str((Path(__file__).parents[1] / "alembic").resolve())
    )
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db}")
    command.upgrade(config, "0011_plan_deliverables")

    stamp = "2026-10-26 10:00:00.000000"
    events = json.dumps(
        [
            {"seq": 1, "event": "message_started", "data": {"run_id": "r1"}},
            {"seq": 2, "event": "tool_started", "data": {"tool": "read_note"}},
            {"seq": 3, "event": "message_completed", "data": {"content": "done"}},
        ]
    )
    with sqlite3.connect(db) as connection:
        connection.execute(
            "INSERT INTO chat_conversations (id, title, archived, created_at, updated_at) "
            "VALUES ('c1', 'Old chat', 0, ?, ?)",
            (stamp, stamp),
        )
        connection.execute(
            "INSERT INTO chat_runs (id, conversation_id, mode, status, plan_json, "
            "events_json, result_json, input_tokens, output_tokens, duration_ms, started_at) "
            "VALUES ('r1', 'c1', 'work', 'completed', '[]', ?, '{}', 0, 0, 0, ?)",
            (events, stamp),
        )

    command.upgrade(config, "0012_agent_run_journal")

    with sqlite3.connect(db) as connection:
        rows = connection.execute(
            "SELECT seq, event FROM run_events WHERE run_id = 'r1' ORDER BY seq"
        ).fetchall()
        assert rows == [(1, "message_started"), (2, "tool_started"), (3, "message_completed")]
        # The legacy column is untouched.
        assert connection.execute(
            "SELECT events_json FROM chat_runs WHERE id = 'r1'"
        ).fetchone()[0] == events
        assert connection.execute(
            "SELECT version_num FROM alembic_version"
        ).fetchone()[0] == "0012_agent_run_journal"
