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
}


def thread_id(conversation_id: str) -> str:
    return f"kivora-agent-{conversation_id}"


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
