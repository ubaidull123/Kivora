from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from kivora.core.ids import new_id
from kivora.models.base import Base, TimestampMixin, UTCDateTime, utcnow


class Profile(Base, TimestampMixin):
    __tablename__ = "profiles"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(80), default="Student")
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")


class Course(Base, TimestampMixin):
    __tablename__ = "courses"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    name: Mapped[str] = mapped_column(String(120))
    code: Mapped[str | None] = mapped_column(String(24), nullable=True)
    term: Mapped[str | None] = mapped_column(String(32), nullable=True)
    color: Mapped[str] = mapped_column(String(7), default="#6B7280")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    assignments: Mapped[list[Assignment]] = relationship(
        back_populates="course", cascade="all, delete-orphan"
    )
    notes: Mapped[list[Note]] = relationship(back_populates="course")

    __table_args__ = (
        Index("ix_courses_deleted_at", "deleted_at"),
        Index(
            "ux_courses_active_name",
            func.lower(name),
            unique=True,
            sqlite_where=deleted_at.is_(None),
        ),
    )


class Assignment(Base, TimestampMixin):
    __tablename__ = "assignments"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    course_id: Mapped[str] = mapped_column(
        ForeignKey("courses.id", ondelete="RESTRICT"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(160))
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC")
    status: Mapped[str] = mapped_column(String(16), default="todo")
    priority: Mapped[str] = mapped_column(String(16), default="med")
    position: Mapped[int] = mapped_column(Integer, default=0)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    course: Mapped[Course] = relationship(back_populates="assignments")
    checklist: Mapped[list[ChecklistItem]] = relationship(
        back_populates="assignment",
        cascade="all, delete-orphan",
        order_by="ChecklistItem.position",
    )
    notes: Mapped[list[Note]] = relationship(back_populates="assignment")
    artifacts: Mapped[list[Artifact]] = relationship(back_populates="assignment")

    __table_args__ = (
        Index("ix_assignments_course_id", "course_id"),
        Index("ix_assignments_due_at", "due_at"),
        Index("ix_assignments_status", "status"),
        Index("ix_assignments_deleted_at", "deleted_at"),
        Index(
            "ux_assignments_active_course_title",
            course_id,
            func.lower(title),
            unique=True,
            sqlite_where=deleted_at.is_(None),
        ),
    )


class ChecklistItem(Base, TimestampMixin):
    __tablename__ = "checklist_items"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    assignment_id: Mapped[str] = mapped_column(
        ForeignKey("assignments.id", ondelete="CASCADE"), nullable=False
    )
    text: Mapped[str] = mapped_column(String(280))
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    position: Mapped[int] = mapped_column(Integer, default=0)

    assignment: Mapped[Assignment] = relationship(back_populates="checklist")


class Note(Base, TimestampMixin):
    __tablename__ = "notes"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    course_id: Mapped[str | None] = mapped_column(
        ForeignKey("courses.id", ondelete="SET NULL"), nullable=True
    )
    assignment_id: Mapped[str | None] = mapped_column(
        ForeignKey("assignments.id", ondelete="SET NULL"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), default="Untitled")
    lecture_title: Mapped[str | None] = mapped_column(String(160), nullable=True)
    body: Mapped[str] = mapped_column(Text, default="")
    body_bytes: Mapped[int] = mapped_column(Integer, default=0)
    version: Mapped[int] = mapped_column(Integer, default=1)
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    summary_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    last_saved_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    course: Mapped[Course | None] = relationship(back_populates="notes")
    assignment: Mapped[Assignment | None] = relationship(back_populates="notes")
    attachments: Mapped[list[Attachment]] = relationship(
        back_populates="note",
        cascade="all, delete-orphan",
        order_by="Attachment.created_at",
    )
    artifacts: Mapped[list[Artifact]] = relationship(back_populates="note")
    summary_history: Mapped[list[NoteSummaryRecord]] = relationship(
        back_populates="note",
        cascade="all, delete-orphan",
        order_by="NoteSummaryRecord.created_at.desc()",
    )

    __table_args__ = (
        Index("ix_notes_course_id", "course_id"),
        Index("ix_notes_assignment_id", "assignment_id"),
        Index("ix_notes_updated_at", "updated_at"),
        Index("ix_notes_deleted_at", "deleted_at"),
    )


class NoteSummaryRecord(Base):
    __tablename__ = "note_summaries"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    note_id: Mapped[str] = mapped_column(
        ForeignKey("notes.id", ondelete="CASCADE"), nullable=False
    )
    summary: Mapped[str] = mapped_column(Text)
    source_version: Mapped[int] = mapped_column(Integer)
    agent_run_id: Mapped[str | None] = mapped_column(String(26), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    note: Mapped[Note] = relationship(back_populates="summary_history")

    __table_args__ = (Index("ix_note_summaries_note_id", "note_id"),)


class Attachment(Base):
    __tablename__ = "attachments"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    note_id: Mapped[str | None] = mapped_column(
        ForeignKey("notes.id", ondelete="CASCADE"), nullable=True
    )
    target_type: Mapped[str] = mapped_column(String(16), default="note")
    target_id: Mapped[str] = mapped_column(String(26), default="")
    purpose: Mapped[str] = mapped_column(String(24), default="reference")
    file_name: Mapped[str] = mapped_column(String(255))
    mime: Mapped[str] = mapped_column(String(120))
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    storage_path: Mapped[str] = mapped_column(String(500))
    sha256: Mapped[str] = mapped_column(String(64))
    preview_safe: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    note: Mapped[Note | None] = relationship(back_populates="attachments")

    __table_args__ = (
        Index("ix_attachments_sha256", "sha256"),
        Index("ix_attachments_target", "target_type", "target_id"),
    )


class Artifact(Base, TimestampMixin):
    __tablename__ = "artifacts"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    note_id: Mapped[str | None] = mapped_column(
        ForeignKey("notes.id", ondelete="SET NULL"), nullable=True
    )
    assignment_id: Mapped[str | None] = mapped_column(
        ForeignKey("assignments.id", ondelete="SET NULL"), nullable=True
    )
    capability_run_id: Mapped[str | None] = mapped_column(String(26), nullable=True)
    chat_run_id: Mapped[str | None] = mapped_column(String(26), nullable=True)
    format: Mapped[str] = mapped_column(String(16))
    title: Mapped[str] = mapped_column(String(200))
    storage_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    mime: Mapped[str] = mapped_column(String(120))
    checksum_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="ready")
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    validation_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    note: Mapped[Note | None] = relationship(back_populates="artifacts")
    assignment: Mapped[Assignment | None] = relationship(back_populates="artifacts")

    __table_args__ = (
        Index("ix_artifacts_created_at", "created_at"),
        Index("ix_artifacts_format", "format"),
        Index("ix_artifacts_chat_run_id", "chat_run_id"),
    )


class AgentRun(Base):
    __tablename__ = "agent_runs"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    agent_type: Mapped[str] = mapped_column(String(32))
    input_ref_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    input_ref_id: Mapped[str | None] = mapped_column(String(26), nullable=True)
    prompt_hash: Mapped[str] = mapped_column(String(64))
    provider: Mapped[str | None] = mapped_column(String(64), nullable=True)
    model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="ok")
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    __table_args__ = (Index("ix_agent_runs_started_at", "started_at"),)


class CapabilityRun(Base):
    __tablename__ = "capability_runs"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    capability_id: Mapped[str] = mapped_column(String(64))
    format: Mapped[str] = mapped_column(String(16))
    input_ref_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    input_ref_id: Mapped[str | None] = mapped_column(String(26), nullable=True)
    artifact_id: Mapped[str | None] = mapped_column(
        ForeignKey("artifacts.id", ondelete="SET NULL"), nullable=True
    )
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(16), default="ready")
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    __table_args__ = (Index("ix_capability_runs_started_at", "started_at"),)


class ChatConversation(Base, TimestampMixin):
    __tablename__ = "chat_conversations"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    title: Mapped[str] = mapped_column(String(160), default="New conversation")
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    deleted_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    messages: Mapped[list[ChatMessage]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="ChatMessage.created_at",
    )
    runs: Mapped[list[ChatRun]] = relationship(
        back_populates="conversation",
        cascade="all, delete-orphan",
        order_by="ChatRun.started_at",
    )

    __table_args__ = (
        Index("ix_chat_conversations_updated_at", "updated_at"),
        Index("ix_chat_conversations_deleted_at", "deleted_at"),
        Index("ix_chat_conversations_archived", "archived"),
    )


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("chat_conversations.id", ondelete="CASCADE"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(16), default="user")
    content: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="completed")
    mode: Mapped[str] = mapped_column(String(16), default="ask")
    provider: Mapped[str | None] = mapped_column(String(64), nullable=True)
    model_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    model_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    context_type: Mapped[str | None] = mapped_column(String(16), nullable=True)
    context_id: Mapped[str | None] = mapped_column(String(26), nullable=True)
    context_label: Mapped[str | None] = mapped_column(String(200), nullable=True)
    attachment_ids: Mapped[list[str]] = mapped_column(JSON, default=list)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Client-generated idempotency key: a duplicate submit with the same key
    # in the same conversation returns the original run instead of a new one.
    client_request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, default=utcnow, onupdate=utcnow
    )

    conversation: Mapped[ChatConversation] = relationship(back_populates="messages")

    __table_args__ = (
        Index(
            "uq_chat_messages_client_request",
            "conversation_id",
            "client_request_id",
            unique=True,
        ),
        Index("ix_chat_messages_conversation_id", "conversation_id"),
        Index("ix_chat_messages_created_at", "created_at"),
        Index("ix_chat_messages_status", "status"),
    )


class ChatRun(Base):
    __tablename__ = "chat_runs"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    conversation_id: Mapped[str] = mapped_column(
        ForeignKey("chat_conversations.id", ondelete="CASCADE"), nullable=False
    )
    user_message_id: Mapped[str | None] = mapped_column(String(26), nullable=True)
    assistant_message_id: Mapped[str | None] = mapped_column(
        String(26), nullable=True
    )
    mode: Mapped[str] = mapped_column(String(16), default="ask")
    provider: Mapped[str | None] = mapped_column(String(64), nullable=True)
    model_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    model_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    model: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="queued")
    plan_json: Mapped[list[Any]] = mapped_column(JSON, default=list)
    events_json: Mapped[list[Any]] = mapped_column(JSON, default=list)
    result_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int] = mapped_column(Integer, default=0)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    conversation: Mapped[ChatConversation] = relationship(back_populates="runs")

    __table_args__ = (
        Index("ix_chat_runs_conversation_id", "conversation_id"),
        Index("ix_chat_runs_started_at", "started_at"),
        Index("ix_chat_runs_status", "status"),
    )


class RunEvent(Base):
    """Durable, ordered journal of a run's typed events.

    ``seq`` increases monotonically per run, including across approval resumes,
    and is the SSE ``id`` clients send back as ``Last-Event-ID``. Text deltas
    are not journaled: the message row holds the saved content.
    """

    __tablename__ = "run_events"

    run_id: Mapped[str] = mapped_column(
        ForeignKey("chat_runs.id", ondelete="CASCADE"), primary_key=True
    )
    seq: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    event: Mapped[str] = mapped_column(String(48), nullable=False)
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ToolReceipt(Base):
    """One executed (or interrupted) tool call, used for audit and idempotency.

    ``idempotency_key`` is a hash of run + tool + canonical arguments. A
    ``completed`` write receipt stops the same write running twice; a write
    left ``started`` by a crash becomes ``interrupted`` and is never re-run
    automatically because its outcome is unknown.
    """

    __tablename__ = "tool_receipts"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("chat_runs.id", ondelete="CASCADE"), nullable=False
    )
    conversation_id: Mapped[str] = mapped_column(String(26), nullable=False)
    tool: Mapped[str] = mapped_column(String(80), nullable=False)
    side_effect: Mapped[str] = mapped_column(String(8), default="read")
    idempotency_key: Mapped[str] = mapped_column(String(64), nullable=False)
    args_summary: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(16), default="started")
    result_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    __table_args__ = (
        Index("ix_tool_receipts_run_id", "run_id"),
        Index("ix_tool_receipts_key", "run_id", "idempotency_key"),
    )


class PermissionGrant(Base, TimestampMixin):
    """Scoped filesystem or capability grant (Spec §4)."""

    __tablename__ = "permission_grants"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    grant_type: Mapped[str] = mapped_column(String(32), default="folder")
    scope: Mapped[str] = mapped_column(String(16), default="READ")  # READ, READ_WRITE
    target_path: Mapped[str] = mapped_column(String(1024), nullable=False)
    label: Mapped[str | None] = mapped_column(String(255), nullable=True)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    expires_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)

    __table_args__ = (
        Index("ix_permission_grants_target_path", "target_path"),
        Index("ix_permission_grants_revoked_at", "revoked_at"),
    )


class SourceRef(Base):
    """Citation record linking an agent run to an exact source chunk (Spec §5)."""

    __tablename__ = "source_refs"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    run_id: Mapped[str] = mapped_column(
        ForeignKey("chat_runs.id", ondelete="CASCADE"), nullable=False
    )
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_id: Mapped[str] = mapped_column(String(255), nullable=False)
    reference: Mapped[str] = mapped_column(String(128), nullable=False)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    __table_args__ = (Index("ix_source_refs_run_id", "run_id"),)


class AgentMemory(Base, TimestampMixin):
    """User-controlled durable facts and preferences (Spec §5)."""

    __tablename__ = "agent_memories"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    category: Mapped[str] = mapped_column(String(32), default="preference")
    key: Mapped[str] = mapped_column(String(128), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    source_ref: Mapped[str | None] = mapped_column(String(255), nullable=True)

    __table_args__ = (
        Index("ix_agent_memories_category", "category"),
        Index("ix_agent_memories_key", "key"),
    )


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime, default=utcnow, onupdate=utcnow
    )


class WorkPlan(Base, TimestampMixin):
    """A structured, user-reviewable assignment work plan (B-083).

    A plan is data, not a prompt: the model may propose it, but the user
    approves it and the service enforces its lifecycle.
    """

    __tablename__ = "work_plans"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    assignment_id: Mapped[str | None] = mapped_column(
        ForeignKey("assignments.id", ondelete="CASCADE"), nullable=True
    )
    title: Mapped[str] = mapped_column(String(200))
    goal: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(16), default="draft")
    constraints: Mapped[list[Any]] = mapped_column(JSON, default=list)
    assumptions: Mapped[list[Any]] = mapped_column(JSON, default=list)
    risks: Mapped[list[Any]] = mapped_column(JSON, default=list)
    deliverables: Mapped[list[Any]] = mapped_column(JSON, default=list)

    steps: Mapped[list[PlanStep]] = relationship(
        back_populates="plan",
        cascade="all, delete-orphan",
        order_by="PlanStep.position",
    )
    rubric: Mapped[list[RubricCriterion]] = relationship(
        back_populates="plan",
        cascade="all, delete-orphan",
        order_by="RubricCriterion.position",
    )

    __table_args__ = (
        Index("ix_work_plans_assignment_id", "assignment_id"),
        Index("ix_work_plans_status", "status"),
    )


class PlanStep(Base):
    """One dependency-aware step with its own status and evidence (AG-004)."""

    __tablename__ = "plan_steps"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    plan_id: Mapped[str] = mapped_column(
        ForeignKey("work_plans.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, default=0)
    title: Mapped[str] = mapped_column(String(200))
    detail: Mapped[str] = mapped_column(Text, default="")
    depends_on: Mapped[list[Any]] = mapped_column(JSON, default=list)
    status: Mapped[str] = mapped_column(String(16), default="pending")
    output: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    acceptance: Mapped[str] = mapped_column(Text, default="")
    deliverable_path: Mapped[str | None] = mapped_column(String(200), nullable=True)
    deliverable_format: Mapped[str | None] = mapped_column(String(24), nullable=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)

    plan: Mapped[WorkPlan] = relationship(back_populates="steps")

    __table_args__ = (
        Index("ix_plan_steps_plan_id", "plan_id"),
        Index("ix_plan_steps_status", "status"),
    )


class RubricCriterion(Base):
    """One checkable grading criterion mapped to the step that satisfies it."""

    __tablename__ = "rubric_criteria"

    id: Mapped[str] = mapped_column(String(26), primary_key=True, default=new_id)
    plan_id: Mapped[str] = mapped_column(
        ForeignKey("work_plans.id", ondelete="CASCADE"), nullable=False
    )
    position: Mapped[int] = mapped_column(Integer, default=0)
    text: Mapped[str] = mapped_column(Text)
    step_position: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="unverified")
    evidence: Mapped[str] = mapped_column(Text, default="")

    plan: Mapped[WorkPlan] = relationship(back_populates="rubric")

    __table_args__ = (Index("ix_rubric_criteria_plan_id", "plan_id"),)
