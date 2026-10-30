from __future__ import annotations

import base64
import binascii
from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal

from pydantic import AfterValidator, BaseModel, Field, StringConstraints, model_validator

from kivora.artifacts.types import Block
from kivora.core.config import ChatModelConfig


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
    plan_per_minute: int
    create_per_minute: int
    create_per_day: int
    daily_token_cap: int
    chat_models: list[ChatModelConfig]
    default_chat_model: str | None = None
    has_api_key: bool
    key_hint: str | None = None
    clerk_user_id: str | None = None
    clerk_user_email: str | None = None
    trial_started_at: int | None = None
    trial_expires_at: int | None = None
    trial_active: bool = False
    trial_expired: bool = False
    trial_days_remaining: int = 0
    # Tokens spent today, and a warning when a personal key is working hard.
    # Both are informational: nothing is blocked for a user's own key.
    input_tokens_today: int = 0
    output_tokens_today: int = 0
    usage_notice: str | None = None
    free_models: list[str] = Field(default_factory=list)


class StarterTrialActivateRequest(BaseModel):
    clerk_user_id: str = Field(min_length=2, max_length=128)
    clerk_user_email: str = Field(min_length=3, max_length=254)
    clerk_created_at: int | None = None
    clerk_session_token: str | None = Field(default=None, max_length=4096)


class ConfigOut(BaseModel):
    profile_name: str
    timezone: str
    theme: str
    locale: str
    backup_auto: bool
    backup_keep: int
    onboarding_completed: bool = False
    install_dir: str = ""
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
    chat_models: list[ChatModelConfig] | None = None
    default_chat_model: str | None = None


class ConfigUpdate(BaseModel):
    profile_name: str | None = None
    timezone: str | None = None
    theme: str | None = None
    locale: str | None = None
    backup_auto: bool | None = None
    backup_keep: int | None = Field(default=None, ge=1, le=50)
    onboarding_completed: bool | None = None
    install_dir: str | None = Field(default=None, max_length=500)
    ai: AIConfigUpdate | None = None


class SetupInstallRequest(BaseModel):
    install_mode: Literal["auto", "custom"] = "auto"
    install_dir: str | None = Field(default=None, max_length=500)
    workspace_mode: Literal["auto", "custom"] = "auto"
    workspace_dir: str | None = Field(default=None, max_length=500)


class SetupInstallResponse(BaseModel):
    install_dir: str
    workspace_dir: str
    path_configured: bool
    restart_required: bool = False
    data_migrated: bool = False


class FolderPickRequest(BaseModel):
    initial_dir: str | None = Field(default=None, max_length=500)


class FolderPickResponse(BaseModel):
    path: str | None = None
    cancelled: bool = False
    supported: bool = True
    message: str | None = None


class SignInStartOut(BaseModel):
    """How the wizard should reach the hosted sign-in page."""

    mode: Literal["external", "in_app"]
    url: str
    browser_opened: bool = True


class SupportReportRequest(BaseModel):
    kind: Literal["issue", "suggestion", "crash"] = "issue"
    title: str = Field(min_length=4, max_length=120)
    description: str = Field(min_length=8, max_length=3000)
    page: str = Field(default="/", max_length=200)
    error_type: str = Field(default="UserReport", max_length=80)
    # Who filed it, so a maintainer can follow up. Optional: the app sends the
    # signed-in account when there is one.
    reporter_name: str = Field(default="", max_length=80)
    reporter_email: str = Field(default="", max_length=254)


class SupportReportOut(BaseModel):
    report_id: int
    kind: Literal["issue", "suggestion", "crash"]
    github_issue_number: int | None = None
    github_issue_url: str | None = None
    created_at: datetime


class UpdateCheckOut(BaseModel):
    current_version: str
    latest_version: str
    update_available: bool
    release_url: str | None = None
    message: str
    # True only where Kivora owns an installer it can run itself.
    self_update_supported: bool = False


class UpdateInstallOut(BaseModel):
    status: Literal["installing"]
    version: str
    message: str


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


class AIModelsRequest(BaseModel):
    provider: str | None = None
    base_url: str | None = None
    api_key: str | None = Field(default=None, max_length=500)


class AIModelOptionOut(BaseModel):
    id: str
    name: str


class AIModelsResponse(BaseModel):
    models: list[AIModelOptionOut]
    message: str = ""


class AIModelProbeOut(BaseModel):
    model_id: str
    supports_tools: bool
    message: str


class ReportTitlePage(BaseModel):
    enabled: bool = True
    mode: Literal["details", "image"] = "details"
    style: Literal["classic", "minimal"] = "classic"
    institution: str = Field(default="", max_length=160)
    department: str = Field(default="", max_length=160)
    document_type: str = Field(default="", max_length=100)
    subtitle: str = Field(default="", max_length=240)
    group_members: str = Field(default="", max_length=1200)
    student_name: str = Field(default="", max_length=160)
    degree_program: str = Field(default="", max_length=160)
    registration_number: str = Field(default="", max_length=100)
    supervisor: str = Field(default="", max_length=160)
    course: str = Field(default="", max_length=160)
    submission_date: str = Field(default="", max_length=100)
    image_data: str | None = Field(default=None, max_length=2_800_000)

    @model_validator(mode="after")
    def validate_cover_image(self) -> ReportTitlePage:
        if self.mode != "image":
            return self
        if not self.image_data:
            raise ValueError("Upload a PNG or JPEG image for the title page.")
        try:
            header, encoded = self.image_data.split(",", 1)
            if header not in {"data:image/png;base64", "data:image/jpeg;base64"}:
                raise ValueError("Title page images must be PNG or JPEG files.")
            decoded = base64.b64decode(encoded, validate=True)
        except (ValueError, binascii.Error) as exc:
            raise ValueError("The uploaded title page image is invalid.") from exc
        if not decoded or len(decoded) > 2_000_000:
            raise ValueError("Title page images must be 2 MB or smaller.")
        return self


class CreateArtifactRequest(BaseModel):
    title: str = Field(default="Untitled", max_length=200)
    format: str = "docx"
    prompt: str = Field(default="", max_length=20_000)
    blocks: list[Block] = Field(default_factory=list)
    source_note_id: str | None = None
    source_assignment_id: str | None = None
    options: dict = Field(default_factory=dict)
    report_title_page: ReportTitlePage | None = None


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
    assignment_id: str | None = None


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
    lecture_title: str | None = Field(default=None, max_length=160)
    tags: list[NoteTag] = Field(default_factory=list, max_length=8)


class NoteUpdate(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    body: str | None = None
    course_id: str | None = None
    assignment_id: str | None = None
    lecture_title: str | None = Field(default=None, max_length=160)
    tags: list[NoteTag] | None = Field(default=None, max_length=8)
    version: int = Field(ge=1)


class AttachmentOut(BaseModel):
    id: str
    note_id: str | None
    target_type: Literal["note", "course", "assignment", "conversation"]
    target_id: str
    purpose: str = "reference"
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
    lecture_title: str | None = None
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
    lecture_title: str | None = None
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
    report_title_page: ReportTitlePage | None = None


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


ChatMode = Literal["ask", "work"]
ChatContextType = Literal["workspace", "course", "assignment", "note"]


class ChatConversationCreate(BaseModel):
    title: str | None = Field(default=None, max_length=160)


class ChatConversationUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    archived: bool | None = None


class ChatMessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=20_000)
    mode: ChatMode = "ask"
    model_id: str | None = Field(default=None, max_length=64)
    context_type: ChatContextType | None = None
    context_id: str | None = Field(default=None, max_length=26)
    attachment_ids: list[str] = Field(default_factory=list, max_length=12)
    plan_step_id: str | None = Field(default=None, max_length=26)
    # Idempotency key. Re-sending the same key to the same conversation returns
    # the original run (``duplicate=true``) instead of starting another.
    client_request_id: str | None = Field(
        default=None, min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_.:-]+$"
    )


class ChatMessageOut(BaseModel):
    id: str
    conversation_id: str
    role: Literal["user", "assistant"]
    content: str
    status: str
    mode: ChatMode
    provider: str | None = None
    model_id: str | None = None
    model_label: str | None = None
    model: str | None = None
    context_type: str | None = None
    context_id: str | None = None
    context_label: str | None = None
    attachment_ids: list[str] = Field(default_factory=list)
    error_code: str | None = None
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class ChatRunOut(BaseModel):
    id: str
    conversation_id: str
    user_message_id: str | None = None
    assistant_message_id: str | None = None
    mode: ChatMode
    provider: str | None = None
    model_id: str | None = None
    model_label: str | None = None
    model: str | None = None
    status: str
    plan: list[str] = Field(default_factory=list)
    events: list[dict] = Field(default_factory=list)
    result: dict = Field(default_factory=dict)
    input_tokens: int = 0
    output_tokens: int = 0
    duration_ms: int = 0
    error_code: str | None = None
    error_message: str | None = None
    started_at: datetime
    finished_at: datetime | None = None


class ChatConversationSummary(BaseModel):
    id: str
    title: str
    archived: bool
    created_at: datetime
    updated_at: datetime
    message_count: int = 0
    preview: str = ""


class ChatConversationOut(ChatConversationSummary):
    messages: list[ChatMessageOut] = Field(default_factory=list)
    runs: list[ChatRunOut] = Field(default_factory=list)
    active_run: ChatRunOut | None = None


class ChatConversationList(BaseModel):
    conversations: list[ChatConversationSummary]
    total: int
    archived: bool = False


class ChatMessageStarted(BaseModel):
    conversation: ChatConversationSummary
    user_message: ChatMessageOut
    assistant_message: ChatMessageOut
    run: ChatRunOut
    # True when ``client_request_id`` matched an earlier submit: no new run.
    duplicate: bool = False


class ChatRunStatus(BaseModel):
    run: ChatRunOut


class ChatApprovalDecision(BaseModel):
    type: Literal["approve", "reject", "respond"]
    message: str | None = Field(default=None, max_length=20_000)
    answers: dict[str, Any] | None = None


class ChatApprovalRequest(BaseModel):
    decisions: list[ChatApprovalDecision] = Field(min_length=1, max_length=10)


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


# --- Structured work plans (Phase 15 Task 2, B-083) ------------------------

PlanStatus = Literal["draft", "approved", "running", "completed", "failed", "cancelled"]
PlanStepStatus = Literal["pending", "in_progress", "done", "failed", "skipped"]
RubricStatus = Literal["unverified", "met", "unmet", "needs_review"]

PlanListItem = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=500),
]


class PlanStepIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    detail: str = Field(default="", max_length=5_000)
    depends_on: list[int] = Field(default_factory=list, max_length=12)
    acceptance: str = Field(default="", max_length=2_000)
    deliverable_path: str | None = Field(default=None, max_length=200)
    deliverable_format: str | None = Field(default=None, max_length=24)


class RubricCriterionIn(BaseModel):
    text: str = Field(min_length=1, max_length=2_000)
    step_position: int | None = Field(default=None, ge=0)


class PlanCreate(BaseModel):
    assignment_id: str | None = Field(default=None, max_length=26)
    title: str = Field(min_length=1, max_length=200)
    goal: str = Field(default="", max_length=20_000)
    constraints: list[PlanListItem] = Field(default_factory=list, max_length=20)
    assumptions: list[PlanListItem] = Field(default_factory=list, max_length=20)
    risks: list[PlanListItem] = Field(default_factory=list, max_length=20)
    deliverables: list[PlanListItem] = Field(default_factory=list, max_length=20)
    steps: list[PlanStepIn] = Field(default_factory=list, max_length=24)
    rubric: list[RubricCriterionIn] = Field(default_factory=list, max_length=40)


class PlanStepPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    detail: str | None = Field(default=None, max_length=5_000)
    depends_on: list[int] | None = Field(default=None, max_length=12)
    acceptance: str | None = Field(default=None, max_length=2_000)
    deliverable_path: str | None = Field(default=None, max_length=200)
    deliverable_format: str | None = Field(default=None, max_length=24)


class PlanPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    goal: str | None = Field(default=None, max_length=20_000)
    constraints: list[PlanListItem] | None = Field(default=None, max_length=20)
    assumptions: list[PlanListItem] | None = Field(default=None, max_length=20)
    risks: list[PlanListItem] | None = Field(default=None, max_length=20)
    deliverables: list[PlanListItem] | None = Field(default=None, max_length=20)


class StepStatusUpdate(BaseModel):
    status: PlanStepStatus
    output: str | None = Field(default=None, max_length=20_000)
    verification: dict[str, Any] | None = None


class PlanStepOut(BaseModel):
    id: str
    position: int
    title: str
    detail: str
    depends_on: list[int]
    status: PlanStepStatus
    output: str | None
    verification: dict[str, Any] | None
    deliverable_path: str | None = None
    deliverable_format: str | None = None
    acceptance: str
    attempts: int


class RubricCriterionOut(BaseModel):
    id: str
    position: int
    text: str
    step_position: int | None
    status: RubricStatus
    evidence: str


class PlanOut(BaseModel):
    id: str
    assignment_id: str | None
    title: str
    goal: str
    status: PlanStatus
    constraints: list[str]
    assumptions: list[str]
    risks: list[str]
    deliverables: list[str]
    steps: list[PlanStepOut]
    rubric: list[RubricCriterionOut]
    created_at: datetime
    updated_at: datetime


class PlanListOut(BaseModel):
    plans: list[PlanOut]
    total: int


# --- Sandbox execution records (Phase 15 Task 3, B-088) ---------------------

class ExecutionRecordIn(BaseModel):
    plan_id: str | None = Field(default=None, max_length=26)
    step_id: str | None = Field(default=None, max_length=26)
    assignment_id: str | None = Field(default=None, max_length=26)
    source_artifact_id: str | None = Field(default=None, max_length=26)
    title: str = Field(default="Executed notebook", max_length=200)
    notebook: str = Field(min_length=2, max_length=2_000_000)
    duration_ms: int = Field(default=0, ge=0, le=3_600_000)
    runner: str = Field(default="wasm", max_length=32)


class ExecutionOut(BaseModel):
    artifact: ArtifactOut
    evidence: dict[str, Any]
    plan: PlanOut | None = None


class PlanExtractRequest(BaseModel):
    assignment_id: str = Field(min_length=1, max_length=26)


class PlanExtractResponse(BaseModel):
    agent_run_id: str
    plan: PlanOut


class PlanStepRunOut(BaseModel):
    id: str
    status: str
    conversation_id: str


class PlanStepRunsOut(BaseModel):
    runs: list[PlanStepRunOut]


class PackageOut(BaseModel):
    artifact: ArtifactOut
    manifest: dict[str, Any]
