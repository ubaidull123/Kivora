"""agent run journal, tool receipts and idempotent message submits

Revision ID: 0012_agent_run_journal
Revises: 0011_plan_deliverables
Create Date: 2026-10-26

Data preservation: nothing is dropped or rewritten. ``chat_runs.events_json``
stays in place; its events are copied into ``run_events`` so older runs keep
their tool history. ``chat_messages.client_request_id`` is nullable, so
existing messages are unaffected.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from kivora.models.base import UTCDateTime

revision: str = "0012_agent_run_journal"
down_revision: str | None = "0011_plan_deliverables"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "run_events",
        sa.Column("run_id", sa.String(length=26), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column("event", sa.String(length=48), nullable=False),
        sa.Column("data", sa.JSON(), nullable=False),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(["run_id"], ["chat_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("run_id", "seq"),
    )

    op.create_table(
        "tool_receipts",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("run_id", sa.String(length=26), nullable=False),
        sa.Column("conversation_id", sa.String(length=26), nullable=False),
        sa.Column("tool", sa.String(length=80), nullable=False),
        sa.Column("side_effect", sa.String(length=8), nullable=False),
        sa.Column("idempotency_key", sa.String(length=64), nullable=False),
        sa.Column("args_summary", sa.JSON(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("result_summary", sa.Text(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("started_at", UTCDateTime(), nullable=False),
        sa.Column("finished_at", UTCDateTime(), nullable=True),
        sa.ForeignKeyConstraint(["run_id"], ["chat_runs.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_tool_receipts_run_id", "tool_receipts", ["run_id"])
    op.create_index(
        "ix_tool_receipts_key", "tool_receipts", ["run_id", "idempotency_key"]
    )

    op.add_column(
        "chat_messages",
        sa.Column("client_request_id", sa.String(length=64), nullable=True),
    )
    op.create_index(
        "uq_chat_messages_client_request",
        "chat_messages",
        ["conversation_id", "client_request_id"],
        unique=True,
    )

    _backfill_run_events()


def _backfill_run_events() -> None:
    """Copy legacy ``events_json`` into the journal so history is preserved."""
    connection = op.get_bind()
    runs = connection.execute(
        sa.text(
            "SELECT id, events_json, COALESCE(finished_at, started_at) "
            "FROM chat_runs WHERE events_json IS NOT NULL"
        )
    ).fetchall()
    import json

    for run_id, raw, stamp in runs:
        try:
            events = json.loads(raw) if isinstance(raw, str) else (raw or [])
        except ValueError:
            continue
        seen: set[int] = set()
        for item in events:
            if not isinstance(item, dict):
                continue
            seq = item.get("seq")
            event = item.get("event")
            if not isinstance(seq, int) or not isinstance(event, str) or seq in seen:
                continue
            seen.add(seq)
            connection.execute(
                sa.text(
                    "INSERT INTO run_events (run_id, seq, event, data, created_at) "
                    "VALUES (:run_id, :seq, :event, :data, :created_at)"
                ),
                {
                    "run_id": run_id,
                    "seq": seq,
                    "event": event[:48],
                    "data": json.dumps(item.get("data") or {}),
                    "created_at": stamp,
                },
            )


def downgrade() -> None:
    op.drop_index("uq_chat_messages_client_request", table_name="chat_messages")
    with op.batch_alter_table("chat_messages", schema=None) as batch_op:
        batch_op.drop_column("client_request_id")
    op.drop_index("ix_tool_receipts_key", table_name="tool_receipts")
    op.drop_index("ix_tool_receipts_run_id", table_name="tool_receipts")
    op.drop_table("tool_receipts")
    op.drop_table("run_events")
