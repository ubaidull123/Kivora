"""agent chat conversations, messages, and runs

Revision ID: 0008_agent_chat
Revises: 0007_note_tags
Create Date: 2026-10-22
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from kivora.models.base import UTCDateTime

revision: str = "0008_agent_chat"
down_revision: str | None = "0007_note_tags"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "chat_conversations",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("archived", sa.Boolean(), nullable=False),
        sa.Column("deleted_at", UTCDateTime(), nullable=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("updated_at", UTCDateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_chat_conversations_updated_at", "chat_conversations", ["updated_at"]
    )
    op.create_index(
        "ix_chat_conversations_deleted_at", "chat_conversations", ["deleted_at"]
    )
    op.create_index(
        "ix_chat_conversations_archived", "chat_conversations", ["archived"]
    )

    op.create_table(
        "chat_messages",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("conversation_id", sa.String(length=26), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("mode", sa.String(length=16), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=True),
        sa.Column("model_id", sa.String(length=64), nullable=True),
        sa.Column("model_label", sa.String(length=120), nullable=True),
        sa.Column("model", sa.String(length=120), nullable=True),
        sa.Column("context_type", sa.String(length=16), nullable=True),
        sa.Column("context_id", sa.String(length=26), nullable=True),
        sa.Column("context_label", sa.String(length=200), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", UTCDateTime(), nullable=False),
        sa.Column("updated_at", UTCDateTime(), nullable=False),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["chat_conversations.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_chat_messages_conversation_id",
        "chat_messages",
        ["conversation_id"],
    )
    op.create_index("ix_chat_messages_created_at", "chat_messages", ["created_at"])
    op.create_index("ix_chat_messages_status", "chat_messages", ["status"])

    op.create_table(
        "chat_runs",
        sa.Column("id", sa.String(length=26), nullable=False),
        sa.Column("conversation_id", sa.String(length=26), nullable=False),
        sa.Column("user_message_id", sa.String(length=26), nullable=True),
        sa.Column("assistant_message_id", sa.String(length=26), nullable=True),
        sa.Column("mode", sa.String(length=16), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=True),
        sa.Column("model_id", sa.String(length=64), nullable=True),
        sa.Column("model_label", sa.String(length=120), nullable=True),
        sa.Column("model", sa.String(length=120), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("plan_json", sa.JSON(), nullable=False),
        sa.Column("events_json", sa.JSON(), nullable=False),
        sa.Column("result_json", sa.JSON(), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=False),
        sa.Column("output_tokens", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", UTCDateTime(), nullable=False),
        sa.Column("finished_at", UTCDateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["conversation_id"], ["chat_conversations.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_chat_runs_conversation_id", "chat_runs", ["conversation_id"]
    )
    op.create_index("ix_chat_runs_started_at", "chat_runs", ["started_at"])
    op.create_index("ix_chat_runs_status", "chat_runs", ["status"])

    op.add_column(
        "artifacts", sa.Column("chat_run_id", sa.String(length=26), nullable=True)
    )
    op.create_index("ix_artifacts_chat_run_id", "artifacts", ["chat_run_id"])


def downgrade() -> None:
    op.drop_index("ix_artifacts_chat_run_id", table_name="artifacts")
    with op.batch_alter_table("artifacts", schema=None) as batch_op:
        batch_op.drop_column("chat_run_id")
    op.drop_index("ix_chat_runs_status", table_name="chat_runs")
    op.drop_index("ix_chat_runs_started_at", table_name="chat_runs")
    op.drop_index("ix_chat_runs_conversation_id", table_name="chat_runs")
    op.drop_table("chat_runs")
    op.drop_index("ix_chat_messages_status", table_name="chat_messages")
    op.drop_index("ix_chat_messages_created_at", table_name="chat_messages")
    op.drop_index(
        "ix_chat_messages_conversation_id", table_name="chat_messages"
    )
    op.drop_table("chat_messages")
    op.drop_index("ix_chat_conversations_archived", table_name="chat_conversations")
    op.drop_index(
        "ix_chat_conversations_deleted_at", table_name="chat_conversations"
    )
    op.drop_index(
        "ix_chat_conversations_updated_at", table_name="chat_conversations"
    )
    op.drop_table("chat_conversations")
