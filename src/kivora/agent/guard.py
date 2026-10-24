from __future__ import annotations

import json
from collections.abc import Callable
from threading import Lock

from kivora.agent.config import MAX_ACTION_TOOL_CALLS


class ToolLoopGuard:
    """Stop repeated and unbounded action-tool calls inside a Work run."""

    def __init__(
        self, max_calls: int = MAX_ACTION_TOOL_CALLS, *, initial_calls: int = 0
    ) -> None:
        self.max_calls = max_calls
        # A run resumed after an approval keeps the calls it already spent.
        self.calls = max(0, initial_calls)
        self._results: dict[str, str] = {}
        self._lock = Lock()

    @staticmethod
    def _key(name: str, args: dict[str, object]) -> str:
        return json.dumps([name, args], sort_keys=True, default=str)

    def run(
        self,
        name: str,
        args: dict[str, object],
        action: Callable[[], str],
    ) -> str:
        key = self._key(name, args)
        with self._lock:
            previous = self._results.get(key)
        if previous is not None:
            try:
                parsed = json.loads(previous)
            except json.JSONDecodeError:
                parsed = previous[:2_000]
            return json.dumps(
                {
                    "notice": (
                        "This exact tool call already ran. Use the previous "
                        "result and finish the task; do not call it again."
                    ),
                    "previous_result": parsed,
                },
                ensure_ascii=False,
            )
        with self._lock:
            if self.calls >= self.max_calls:
                return json.dumps(
                    {
                        "error": (
                            "The Work tool budget is exhausted. Stop calling tools "
                            "and answer with the evidence already gathered."
                        )
                    }
                )
            self.calls += 1
        result = action()
        with self._lock:
            self._results[key] = result
        return result
