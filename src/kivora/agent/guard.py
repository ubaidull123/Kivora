from __future__ import annotations

import json
from collections.abc import Callable
from threading import Lock

from kivora.agent.config import MAX_ACTION_TOOL_CALLS
from kivora.agent.receipts import WRITE_TOOLS, ReceiptStore


class ToolLoopGuard:
    """Stop repeated and unbounded action-tool calls inside a Work run."""

    def __init__(
        self,
        max_calls: int = MAX_ACTION_TOOL_CALLS,
        *,
        initial_calls: int = 0,
        receipts: ReceiptStore | None = None,
    ) -> None:
        self.max_calls = max_calls
        # Durable receipts make write tools idempotent across approval resumes
        # and restarts, where this in-memory guard is rebuilt from scratch.
        self.receipts = receipts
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
                separators=(",", ":"),
            )
        if self.receipts is not None and name in WRITE_TOOLS:
            refused = self._refuse_repeat_write(name, args)
            if refused is not None:
                return refused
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
        receipt_id = self.receipts.begin(name, args) if self.receipts else None
        try:
            result = action()
        except BaseException as exc:
            if self.receipts is not None and receipt_id is not None:
                self.receipts.finish(
                    receipt_id, None, error=f"{type(exc).__name__}: {exc}"[:500]
                )
            raise
        if self.receipts is not None and receipt_id is not None:
            self.receipts.finish(receipt_id, result)
        with self._lock:
            self._results[key] = result
        return result

    def _refuse_repeat_write(self, name: str, args: dict[str, object]) -> str | None:
        assert self.receipts is not None
        done = self.receipts.find(name, args, "completed")
        if done is not None:
            return json.dumps(
                {
                    "notice": (
                        "This exact write already completed in this run. It was "
                        "not repeated; use the earlier result and finish the task."
                    ),
                    "previous_result": (done.result_summary or "")[:2_000],
                },
                ensure_ascii=False,
                separators=(",", ":"),
            )
        if self.receipts.find(name, args, "interrupted") is not None:
            return json.dumps(
                {
                    "error": (
                        "An earlier attempt of this write was interrupted and its "
                        "outcome is unknown. It was not repeated automatically. "
                        "Check the workspace and tell the user before trying again."
                    )
                },
                ensure_ascii=False,
                separators=(",", ":"),
            )
        return None
