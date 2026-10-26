"""Normalise internal run events to the spec's stable event vocabulary (§3).

The service still emits its original event names (the web client and stored
journals depend on them). This adapter adds the canonical ``type`` plus the
envelope fields every consumer needs (``event_id``, ``run_id``, ``step_id``,
``timestamp``) without inventing events: each canonical event is a relabel of a
real runtime event, never a synthesised progress signal.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

# internal event name -> canonical spec event type
CANONICAL_TYPES: dict[str, str] = {
    "message_started": "message_started",
    "message_delta": "message_delta",
    "message_completed": "message_final",
    "plan_updated": "plan_updated",
    "status_changed": "status_changed",
    "tool_started": "tool_started",
    "tool_progress": "tool_progress",
    "tool_completed": "tool_finished",
    "tool_failed": "tool_failed",
    "approval_required": "approval_required",
    "artifact_created": "artifact_added",
    "learning_item_created": "learning_item_created",
    "validation_result": "validation_result",
    "usage_updated": "usage_updated",
    "message_failed": "run_error",
    "generation_cancelled": "run_finished",
    "subagent_started": "subagent_started",
}

# Events that mark the end of a stream for the current run segment.
TERMINAL_TYPES = frozenset({"message_final", "run_error", "run_finished"})

_SECRET_KEYS = frozenset({"api_key", "authorization", "token", "secret", "password"})


def canonical_type(event: str, data: dict[str, Any] | None = None) -> str:
    # The runtime reports plan changes as a status_changed event that carries
    # the real plan list; relabel it, never fabricate one.
    if event == "status_changed" and data and isinstance(data.get("plan"), list):
        return "plan_updated"
    return CANONICAL_TYPES.get(event, event)


def _scrub(value: Any) -> Any:
    """Drop secret-looking keys; hidden reasoning is never part of a payload."""
    if isinstance(value, dict):
        return {
            key: _scrub(item)
            for key, item in value.items()
            if str(key).lower() not in _SECRET_KEYS and str(key) != "reasoning"
        }
    if isinstance(value, list):
        return [_scrub(item) for item in value]
    return value


def step_id_for(event: str, data: dict[str, Any]) -> str | None:
    """A stable step id derived from real identifiers in the payload."""
    for key in ("call_id", "step_id"):
        value = data.get(key)
        if isinstance(value, str) and value:
            return value
    tool = data.get("tool")
    if isinstance(tool, str) and event.startswith(("tool_", "subagent_")):
        return f"tool:{tool}"
    return None


def envelope(
    *,
    run_id: str,
    seq: int,
    event: str,
    data: dict[str, Any],
    timestamp: datetime | None = None,
) -> dict[str, Any]:
    """The SSE payload: original fields plus the canonical envelope."""
    stamp = (timestamp or datetime.now(UTC)).astimezone(UTC).isoformat()
    payload = _scrub(dict(data))
    payload.update(
        {
            "seq": seq,
            "event_id": seq,
            "run_id": run_id,
            "type": canonical_type(event, data),
            "step_id": step_id_for(event, data),
            "timestamp": stamp,
        }
    )
    return payload
