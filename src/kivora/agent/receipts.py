"""Tool receipts: audit trail and write idempotency for Work runs.

Every guarded tool call is recorded in ``tool_receipts``. Write tools are
protected against duplicates:

* a ``completed`` receipt with the same idempotency key short-circuits the call
  (this also survives an approval resume, which rebuilds the runtime);
* a ``started`` receipt left behind by a crash is reconciled to ``interrupted``
  and a later identical write is refused rather than blindly repeated, because
  its outcome is unknown.
"""

from __future__ import annotations

import hashlib
import json
import logging
from typing import Any

from sqlalchemy import select, update

from kivora.core.context import AppContext
from kivora.core.ids import new_id
from kivora.models import ToolReceipt, utcnow

logger = logging.getLogger(__name__)

WRITE_TOOLS = frozenset({
    "create_artifact",
    "summarize_note",
    "breakdown_assignment",
    "update_note",
    "write_file",
    "edit_file",
    "move_file",
    "create_plan",
    "update_plan_step",
    "execute_code",
})
_SUMMARY_CHARS = 2_000


def idempotency_key(run_id: str, tool: str, args: dict[str, Any]) -> str:
    canonical = json.dumps([run_id, tool, args], sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _args_summary(args: dict[str, Any], limit: int = 300) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for key, value in args.items():
        if isinstance(value, str):
            summary[key] = value[:limit]
        elif isinstance(value, (int, float, bool)) or value is None:
            summary[key] = value
        else:
            summary[key] = str(value)[:limit]
    return summary


def _outcome(result: str) -> tuple[str, str | None]:
    """Classify a tool's JSON result as completed or failed."""
    try:
        parsed = json.loads(result)
    except (TypeError, ValueError):
        return "completed", None
    if isinstance(parsed, dict) and parsed.get("error"):
        return "failed", str(parsed["error"])[:500]
    return "completed", None


class ReceiptStore:
    """Receipt reads/writes for one run. Never raises into a tool call."""

    def __init__(self, context: AppContext, *, run_id: str, conversation_id: str) -> None:
        self.context = context
        self.run_id = run_id
        self.conversation_id = conversation_id

    def key(self, tool: str, args: dict[str, Any]) -> str:
        return idempotency_key(self.run_id, tool, args)

    def find(self, tool: str, args: dict[str, Any], status: str) -> ToolReceipt | None:
        key = self.key(tool, args)
        with self.context.db.session() as session:
            receipt = session.scalars(
                select(ToolReceipt)
                .where(
                    ToolReceipt.run_id == self.run_id,
                    ToolReceipt.idempotency_key == key,
                    ToolReceipt.status == status,
                )
                .order_by(ToolReceipt.started_at.desc())
                .limit(1)
            ).first()
            if receipt is not None:
                session.expunge(receipt)
            return receipt

    def begin(self, tool: str, args: dict[str, Any]) -> str:
        receipt_id = new_id()
        try:
            with self.context.db.session() as session:
                session.add(
                    ToolReceipt(
                        id=receipt_id,
                        run_id=self.run_id,
                        conversation_id=self.conversation_id,
                        tool=tool,
                        side_effect="write" if tool in WRITE_TOOLS else "read",
                        idempotency_key=self.key(tool, args),
                        args_summary=_args_summary(args),
                        status="started",
                        started_at=utcnow(),
                    )
                )
                session.commit()
        except Exception:  # noqa: BLE001 - auditing must not break the tool
            logger.warning("Could not record tool receipt", exc_info=True)
        return receipt_id

    def finish(
        self,
        receipt_id: str,
        result: str | dict[str, Any] | None,
        error: str | None = None,
        status: str | None = None,
    ) -> None:
        if isinstance(result, dict):
            res_str = json.dumps(result, ensure_ascii=False)
        else:
            res_str = result or ""
        if status is None:
            calc_status, parsed_error = _outcome(res_str) if error is None else ("failed", error)
        else:
            calc_status, parsed_error = status, error
        try:
            with self.context.db.session() as session:
                session.execute(
                    update(ToolReceipt)
                    .where(ToolReceipt.id == receipt_id)
                    .values(
                        status=calc_status,
                        result_summary=res_str[:_SUMMARY_CHARS] or None,
                        error=(error or parsed_error),
                        finished_at=utcnow(),
                    )
                )
                session.commit()
        except Exception:  # noqa: BLE001
            logger.warning("Could not finish tool receipt", exc_info=True)

    def record_denial(self, tool: str, args: dict[str, Any], reason: str) -> str:
        receipt_id = new_id()
        try:
            with self.context.db.session() as session:
                session.add(
                    ToolReceipt(
                        id=receipt_id,
                        run_id=self.run_id,
                        conversation_id=self.conversation_id,
                        tool=tool,
                        side_effect="write" if tool in WRITE_TOOLS else "read",
                        idempotency_key=self.key(tool, args),
                        args_summary=_args_summary(args),
                        status="denied",
                        error=reason[:_SUMMARY_CHARS],
                        started_at=utcnow(),
                        finished_at=utcnow(),
                    )
                )
                session.commit()
        except Exception:  # noqa: BLE001
            logger.warning("Could not record denial receipt", exc_info=True)
        return receipt_id


def reconcile_interrupted(context: AppContext, run_id: str | None = None) -> int:
    """Mark receipts left ``started`` as ``interrupted`` (outcome unknown).

    Called on startup recovery and when a paused run resumes, so a half-finished
    write is visible and is never silently repeated.
    """
    with context.db.session() as session:
        stmt = (
            update(ToolReceipt)
            .where(ToolReceipt.status == "started")
            .values(
                status="interrupted",
                error="The run stopped before this tool reported a result.",
                finished_at=utcnow(),
            )
        )
        if run_id is not None:
            stmt = stmt.where(ToolReceipt.run_id == run_id)
        result = session.execute(stmt)
        session.commit()
        return int(result.rowcount or 0)  # type: ignore[attr-defined]
