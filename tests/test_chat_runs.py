from __future__ import annotations

import json

from kivora.agent.guard import ToolLoopGuard
from kivora.services.chat_runs import ChatTask


def test_chat_event_sequence_stays_monotonic_after_trim() -> None:
    task = ChatTask(run_id="run", conversation_id="conversation")
    for index in range(1_100):
        task.add_event("message_delta", {"text": str(index)})

    assert task.next_seq == 1_101
    assert len(task.events) <= 1_000
    assert task.events[-1].seq == 1_100
    assert [event.seq for event in task.after(1_098)] == [1_099, 1_100]


def test_tool_loop_guard_caches_duplicates_and_stops_after_budget() -> None:
    guard = ToolLoopGuard(max_calls=2)

    assert guard.run("search", {"q": "a"}, lambda: '{"results": ["one"]}') == (
        '{"results": ["one"]}'
    )
    duplicate = json.loads(guard.run("search", {"q": "a"}, lambda: '{"results": []}'))
    assert "notice" in duplicate
    assert duplicate["previous_result"] == {"results": ["one"]}

    assert guard.run("read", {"id": "1"}, lambda: '{"text": "hello"}')
    exhausted = json.loads(guard.run("read", {"id": "2"}, lambda: '{"text": "no"}'))
    assert "error" in exhausted
    assert guard.calls == 2
