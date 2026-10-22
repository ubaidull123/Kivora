from __future__ import annotations

import json
from collections.abc import Callable

from kivora.agent.config import MAX_ACTION_TOOL_CALLS


class ToolLoopGuard:
    """Stop repeated and unbounded action-tool calls inside a Work run."""

    def __init__(self, max_calls: int = MAX_ACTION_TOOL_CALLS) -> None:
        self.max_calls = max_calls
        self.calls = 0
        self._results: dict[str, str] = {}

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
        self._results[key] = result
        return result
