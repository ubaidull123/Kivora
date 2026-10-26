"""Validated run state machine (spec §3).

Required states: queued, planning, running, awaiting_approval, cancelling,
cancelled, failed, completed, interrupted. The first terminal state wins: a late
worker must not overwrite ``cancelled`` or ``interrupted`` with ``completed``.
"""

from __future__ import annotations

import logging
from typing import Any, Protocol

logger = logging.getLogger(__name__)

RUN_STATES = frozenset(
    {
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
)
TERMINAL_STATES = frozenset({"cancelled", "failed", "completed", "interrupted"})

TRANSITIONS: dict[str, frozenset[str]] = {
    "queued": frozenset(
        {"planning", "running", "cancelling", "cancelled", "failed", "interrupted"}
    ),
    "planning": frozenset(
        {
            "running",
            "awaiting_approval",
            "cancelling",
            "completed",
            "failed",
            "interrupted",
        }
    ),
    "running": frozenset(
        {
            "planning",
            "awaiting_approval",
            "cancelling",
            "cancelled",
            "completed",
            "failed",
            "interrupted",
        }
    ),
    "awaiting_approval": frozenset(
        {"running", "cancelling", "cancelled", "failed", "interrupted"}
    ),
    # A run asked to stop can still finish if its last model call returned
    # before the stop flag was observed; that output is real, so it is kept.
    "cancelling": frozenset({"cancelled", "completed", "failed", "interrupted"}),
    "cancelled": frozenset(),
    "failed": frozenset(),
    "completed": frozenset(),
    "interrupted": frozenset(),
}


class InvalidRunTransition(RuntimeError):
    def __init__(self, current: str, target: str) -> None:
        super().__init__(f"Invalid run transition: {current} -> {target}")
        self.current = current
        self.target = target


class _HasStatus(Protocol):
    status: Any


def can_transition(current: str, target: str) -> bool:
    return target in TRANSITIONS.get(current, frozenset())


def transition(run: _HasStatus, target: str, *, strict: bool = True) -> bool:
    """Move ``run`` to ``target`` if the state machine allows it.

    ``strict=True`` raises :class:`InvalidRunTransition` (a programming error).
    ``strict=False`` is for finishing paths that can legitimately race with a
    cancel/shutdown: it leaves the existing terminal state untouched and returns
    ``False`` so the caller skips its side effects.
    """
    current = str(run.status)
    if current == target:
        return True
    if target not in RUN_STATES or not can_transition(current, target):
        if strict:
            raise InvalidRunTransition(current, target)
        logger.warning("Ignored run transition %s -> %s", current, target)
        return False
    run.status = target
    return True
