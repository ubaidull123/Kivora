from __future__ import annotations

from typing import Any

from deepagents import create_deep_agent
from deepagents.backends import StateBackend
from langchain.agents.middleware import TodoListMiddleware
from langgraph.checkpoint.base import BaseCheckpointSaver

MAX_ACTION_TOOL_CALLS = 8
MAX_WALL_SECONDS = 180
MAX_NOTE_CHARS = 12_000

INTERRUPT_ON: dict[str, Any] = {
    "create_artifact": {"allowed_decisions": ["approve", "reject"]},
    "summarize_note": {"allowed_decisions": ["approve", "reject"]},
    "breakdown_assignment": {"allowed_decisions": ["approve", "reject"]},
    "update_note": {"allowed_decisions": ["approve", "reject"]},
    "write_file": {"allowed_decisions": ["approve", "reject"]},
    "edit_file": {"allowed_decisions": ["approve", "reject"]},
    "move_file": {"allowed_decisions": ["approve", "reject"]},
    "create_plan": {"allowed_decisions": ["approve", "reject"]},
    "execute_code": {"allowed_decisions": ["approve", "reject"]},
    "request_user_clarification": {"allowed_decisions": ["respond"]},
}


def thread_id(conversation_id: str, run_id: str | None = None) -> str:
    """One checkpoint thread per run.

    A thread per conversation would replay earlier attempts (retries) and
    duplicate history that is already rebuilt from the database.
    """
    if run_id:
        return f"kivora-agent-{conversation_id}-{run_id}"
    return f"kivora-agent-{conversation_id}"


def delete_thread(checkpoints_path: str, conversation_id: str, run_id: str) -> None:
    """Drop a finished run's checkpoints so the file does not grow forever."""
    from langgraph.checkpoint.sqlite import SqliteSaver

    try:
        with SqliteSaver.from_conn_string(checkpoints_path) as saver:
            saver.delete_thread(thread_id(conversation_id, run_id))
    except Exception:  # noqa: BLE001 - cleanup must never fail a run
        pass


def build_work_agent(
    *,
    model: Any,
    tools: list[Any],
    checkpointer: BaseCheckpointSaver[Any],
    system_prompt: str,
) -> Any:
    """Build the one Work-mode Deep Agent with Kivora's safety profile."""
    return create_deep_agent(
        model=model,
        tools=tools,
        system_prompt=system_prompt,
        backend=StateBackend(),
        middleware=[TodoListMiddleware()],
        interrupt_on=INTERRUPT_ON,
        checkpointer=checkpointer,
        name="kivora-work",
    )
