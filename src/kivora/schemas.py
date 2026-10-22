from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, Field, StringConstraints

from kivora.artifacts.types import Block


def _aware_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise ValueError("Include a UTC offset in the due date")
    return value.astimezone(UTC)


AwareDateTime = Annotated[datetime, AfterValidator(_aware_utc)]
NoteTag = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=24),
]
AssignmentStatus = Literal["todo", "doing", "done"]
AssignmentPriority = Literal["low", "med", "high"]


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    version: str
    checks: dict[str, str]


class AIConfigOut(BaseModel):
    enabled: bool
    provider: str
    base_url: str
    model: str
    temperature: float
    max_tokens: int
    summary_per_minute: int
    breakdown_per_minute: int
    create_per_minute: int
    create_per_day: int
    daily_token_cap: int
    has_api_key: bool
    key_hint: str | None = None


class ConfigOut(BaseModel):
    profile_name: str
    timezone: str
    theme: str
    locale: str
    backup_auto: bool
    backup_keep: int
    ai: AIConfigOut
    keyring_available: bool
    data_dir: str


class AIConfigUpdate(BaseModel):
    enabled: bool = False
    provider: str = "openai"
    base_url: str = ""
    model: str = ""
    temperature: float = 0.2
    max_tokens: int = 2048
    summary_per_minute: int = 5
    breakdown_per_minute: int = 3
    create_per_minute: int = 2
    create_per_day: int = 20
    daily_token_cap: int = 100_000


class ConfigUpdate(BaseModel):
    profile_name: str | None = None
    timezone: str | None = None
    theme: str | None = None
    locale: str | None = None
    backup_auto: bool | None = None
    backup_keep: int | None = Field(default=None, ge=1, le=50)
    ai: AIConfigUpdate | None = None


class APIKeyUpdate(BaseModel):
    api_key: str = Field(min_length=1, max_length=500)


class AITestRequest(BaseModel):
    provider: str | None = None
    base_url: str | None = None
    model: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    api_key: str | None = Field(default=None, max_length=500)


class AITestResponse(BaseModel):
    ok: bool
    message: str
    latency_ms: int = 0
    model: str = ""
    suggested_provider: str | None = None


class CreateArtifactRequest(BaseModel):
    title: str = Field(default="Untitled", max_length=200)
    format: str = "docx"
    prompt: str = Field(default="", max_length=20_000)
    blocks: list[Block] = Field(default_factory=list)
    source_note_id: str | None = None
    source_assignment_id: str | None = None
    options: dict = Field(default_factory=dict)


class ArtifactOut(BaseModel):
    id: str
    title: str
    format: str
    mime: str
    size_bytes: int
    status: str
    created_at: datetime
    download_url: str
    validation: dict


class FormatOut(BaseModel):
    format: str
    label: str
    extension: str
    mime: str
    preview: str


class DiagnosticsOut(BaseModel):
    data_dir: str
    database_bytes: int
    artifacts_bytes: int
    disk_free_bytes: int
    keyring_available: bool
    version: str


class CourseCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    code: str | None = Field(default=None, max_length=24)
    term: str | None = Field(default=None, max_length=32)
    color: str = Field(default="#6B7280", pattern=r"^#[0-9A-Fa-f]{6}$")
    description: str | None = Field(default=None, max_length=2000)
    position: int | None = Field(default=None, ge=0, le=10_000)


class CourseUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    code: str | None = Field(default=None, max_length=24)
    term: str | None = Field(default=None, max_length=32)
    color: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    description: str | None = Field(default=None, max_length=2000)
    position: int | None = Field(default=None, ge=0, le=10_000)


class CourseOut(BaseModel):
    id: str
    name: str
    code: str | None
    term: str | None
    color: str
    description: str | None
    position: int
    assignment_count: int
    open_assignment_count: int
    created_at: datetime
    updated_at: datetime


class AssignmentCreate(BaseModel):
    course_id: str
    title: str = Field(min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=20_000)
    due_at: AwareDateTime
    timezone: str | None = None
    status: AssignmentStatus = "todo"
    priority: AssignmentPriority = "med"
    position: int | None = Field(default=None, ge=0, le=10_000)
    checklist: list[str] = Field(default_factory=list, max_length=50)


class AssignmentUpdate(BaseModel):
    course_id: str | None = None
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=20_000)
    due_at: AwareDateTime | None = None
    timezone: str | None = None
    status: AssignmentStatus | None = None
    priority: AssignmentPriority | None = None
    position: int | None = Field(default=None, ge=0, le=10_000)


class ChecklistItemCreate(BaseModel):
    text: str = Field(min_length=1, max_length=280)
    position: int | None = Field(default=None, ge=0, le=10_000)


class ChecklistItemUpdate(BaseModel):
    text: str | None = Field(default=None, min_length=1, max_length=280)
    done: bool | None = None
    position: int | None = Field(default=None, ge=0, le=10_000)


class ChecklistItemOut(BaseModel):
    id: str
    text: str
    done: bool
    position: int


class AssignmentSummary(BaseModel):
    id: str
    course_id: str
    course_name: str
    course_color: str
    title: str
    due_at: datetime
    priority: AssignmentPriority
    status: AssignmentStatus
    position: int
    checklist_done: int
    checklist_total: int


class AssignmentOut(BaseModel):
    id: str
    course_id: str
    course_name: str
    course_color: str
    title: str
    description: str | None
    due_at: datetime
    timezone: str
    status: AssignmentStatus
    priority: AssignmentPriority
    position: int
    checklist: list[ChecklistItemOut]
    created_at: datetime
    updated_at: datetime


class StatusUpdate(BaseModel):
    status: AssignmentStatus


class AssignmentReorder(BaseModel):
    course_id: str
    assignment_ids: list[str] = Field(min_length=1, max_length=500)


class DayGroup(BaseModel):
    date: date
    items: list[AssignmentSummary]


class RecentNote(BaseModel):
    id: str
    title: str
    updated_at: datetime
    course_id: str | None
    course_name: str | None
    course_color: str | None


class DashboardCounts(BaseModel):
    courses: int
    assignments: int
    due_this_week: int


class DashboardOut(BaseModel):
    timezone: str
    today: list[AssignmentSummary]
    next_days: list[DayGroup]
    recent_notes: list[RecentNote]
    counts: DashboardCounts


class UpcomingOut(BaseModel):
    timezone: str
    days: list[DayGroup]


class CalendarDay(BaseModel):
    date: date
    count: int
    items: list[AssignmentSummary]


class CalendarOut(BaseModel):
    month: str
    timezone: str
    days: list[CalendarDay]


class CalendarRangeOut(BaseModel):
    timezone: str
    days: list[DayGroup]


class NoteCreate(BaseModel):
    title: str = Field(default="Untitled", max_length=200)
    body: str = ""
    course_id: str | None = None
    assignment_id: str | None = None
    tags: list[NoteTag] = Field(default_factory=list, max_length=8)


class NoteUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    body: str | None = None
    course_id: str | None = None
    assignment_id: str | None = None
    tags: list[NoteTag] | None = Field(default=None, max_length=8)
    version: int = Field(ge=1)


class AttachmentOut(BaseModel):
    id: str
    note_id: str
    file_name: str
    mime: str
    size_bytes: int
    sha256: str
    preview_safe: bool
    created_at: datetime
    download_url: str


class NoteOut(BaseModel):
    id: str
    title: str
    body: str
    body_bytes: int
    version: int
    last_saved_at: datetime
    course_id: str | None
    course_name: str | None
    course_color: str | None
    assignment_id: str | None
    assignment_title: str | None
    attachments: list[AttachmentOut]
    attachment: AttachmentOut | None = None
    summary: str | None = None
    summary_version: int | None = None
    summary_stale: bool = False
    tags: list[str]
    created_at: datetime
    updated_at: datetime


class NoteSummaryRecordOut(BaseModel):
    id: str
    summary: str
    source_version: int
    agent_run_id: str | None
    created_at: datetime


class NoteSummary(BaseModel):
    id: str
    title: str
    updated_at: datetime
    course_id: str | None
    course_name: str | None
    course_color: str | None
    assignment_id: str | None
    assignment_title: str | None
    has_attachment: bool
    attachment_count: int
    tags: list[str]


class SearchResult(BaseModel):
    kind: Literal["note", "assignment", "course"]
    id: str
    title: str
    snippet: str
    rank: float
    updated_at: datetime | None = None
    due_at: datetime | None = None
    course_name: str | None = None
    course_color: str | None = None


class SearchResponse(BaseModel):
    results: list[SearchResult]
    total: int = 0
    offset: int = 0
    limit: int = 50
    fallback: bool = False


class SummarizeRequest(BaseModel):
    note_id: str


class SummarizeResponse(BaseModel):
    agent_run_id: str
    summary: str
    note_version: int


class BreakdownRequest(BaseModel):
    assignment_id: str


class BreakdownResponse(BaseModel):
    agent_run_id: str
    sub_tasks: list[ChecklistItemOut]
    checklist: list[ChecklistItemOut]


class AgentCreateRequest(BaseModel):
    request: str = Field(min_length=1, max_length=20_000)
    format: str
    title: str | None = Field(default=None, max_length=200)
    note_id: str | None = None
    assignment_id: str | None = None


class AgentCreateResponse(BaseModel):
    agent_run_id: str
    artifact: ArtifactOut
    ai_used: bool
    notice: str | None = None


class AgentTaskRequest(BaseModel):
    kind: Literal["summarize", "breakdown", "create"]
    note_id: str | None = None
    assignment_id: str | None = None
    request: str | None = Field(default=None, max_length=20_000)
    format: str | None = None
    title: str | None = Field(default=None, max_length=200)


class AgentTaskStarted(BaseModel):
    task_id: str
    kind: Literal["summarize", "breakdown", "create"]
    provider: str
    model: str


class DataCounts(BaseModel):
    courses: int = 0
    assignments: int = 0
    notes: int = 0
    artifacts: int = 0
    attachments: int = 0
    agent_runs: int = 0


class BackupOut(BaseModel):
    name: str
    size_bytes: int
    created_at: datetime
    download_url: str


class DataSummaryOut(BaseModel):
    counts: DataCounts
    backups: list[BackupOut]
    reset_phrase: str


class ImportResultOut(BaseModel):
    dry_run: bool
    courses_created: int
    courses_reused: int
    assignments_created: int
    notes_created: int
    checklist_created: int
    attachments_created: int = 0
    artifacts_created: int = 0
    summaries_created: int = 0
    warnings: list[str]


class RestoreResultOut(BaseModel):
    restored: bool
    counts: dict
    safety_backup: str | None
    message: str


class ResetRequest(BaseModel):
    confirmation: str = Field(min_length=1, max_length=100)


class AuditRunOut(BaseModel):
    id: str
    agent_type: str
    status: str
    input_ref_type: str | None
    input_ref_id: str | None
    input_title: str | None
    provider: str | None
    model: str | None
    input_tokens: int
    output_tokens: int
    duration_ms: int
    error_code: str | None
    started_at: datetime
    finished_at: datetime | None


class AuditArtifactOut(BaseModel):
    id: str
    title: str
    format: str
    status: str
    size_bytes: int
    created_at: datetime


class AuditOut(BaseModel):
    runs: list[AuditRunOut]
    artifacts: list[AuditArtifactOut]
