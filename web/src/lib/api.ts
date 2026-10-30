export interface HealthResponse {
  status: "ok" | "degraded";
  version: string;
  checks: Record<string, string>;
}

export interface ChatModel {
  id: string;
  label: string;
  model: string;
  supports_tools?: boolean | null;
}

export interface AIConfig {
  enabled: boolean;
  provider: string;
  base_url: string;
  model: string;
  temperature: number;
  max_tokens: number;
  summary_per_minute: number;
  breakdown_per_minute: number;
  plan_per_minute?: number;
  create_per_minute: number;
  create_per_day: number;
  daily_token_cap: number;
  chat_models: ChatModel[];
  default_chat_model: string | null;
  has_api_key: boolean;
  key_hint: string | null;
  clerk_user_id?: string | null;
  clerk_user_email?: string | null;
  trial_started_at?: number | null;
  trial_expires_at?: number | null;
  trial_active?: boolean;
  trial_expired?: boolean;
  trial_days_remaining?: number;
  /** Tokens spent today; informational, never a limit on a personal key. */
  input_tokens_today?: number;
  output_tokens_today?: number;
  usage_notice?: string | null;
  free_models?: string[];
}

export interface StarterTrialActivatePayload {
  clerk_user_id: string;
  clerk_user_email: string;
  clerk_session_token?: string | null;
  account_created_at?: number | null;
}

export const FREE_STARTER_MODELS = [
  "openrouter/free",
  "google/gemma-4-31b-it:free",
  "google/gemma-4-26b-a4b-it:free",
  "nvidia/nemotron-3.5-lightning:free",
  "nvidia/nemotron-3-ultra-550b-a55b:free",
  "cohere/north-mini-code:free",
];

export interface ConfigResponse {
  profile_name: string;
  timezone: string;
  theme: string;
  locale: string;
  backup_auto: boolean;
  backup_keep: number;
  onboarding_completed?: boolean;
  install_dir?: string;
  ai: AIConfig;
  keyring_available: boolean;
  data_dir: string;
}

export interface SetupInstallPayload {
  install_mode: "auto" | "custom";
  install_dir?: string;
  workspace_mode: "auto" | "custom";
  workspace_dir?: string;
}

export interface SetupInstallResponse {
  install_dir: string;
  workspace_dir: string;
  path_configured: boolean;
  restart_required?: boolean;
  data_migrated?: boolean;
}

export interface FolderPickResponse {
  path: string | null;
  cancelled: boolean;
  supported: boolean;
  message?: string | null;
}

export interface SignInStart {
  /** "external" means the system browser was opened; poll for completion. */
  mode: "external" | "in_app";
  url: string;
  browser_opened: boolean;
}

export interface UpdateCheckResponse {
  current_version: string;
  latest_version: string;
  update_available: boolean;
  release_url: string | null;
  message: string;
  /** True only where Kivora can install its own update (Windows app). */
  self_update_supported?: boolean;
}

export interface UpdateInstallResponse {
  status: "installing";
  version: string;
  message: string;
}

export interface AIConfigUpdate {
  enabled: boolean;
  provider: string;
  base_url: string;
  model: string;
  temperature: number;
  max_tokens: number;
  summary_per_minute: number;
  breakdown_per_minute: number;
  plan_per_minute?: number;
  create_per_minute: number;
  create_per_day: number;
  daily_token_cap: number;
  chat_models?: ChatModel[];
  default_chat_model?: string | null;
}

export interface ConfigUpdate {
  profile_name?: string;
  timezone?: string;
  theme?: string;
  locale?: string;
  backup_auto?: boolean;
  backup_keep?: number;
  onboarding_completed?: boolean;
  install_dir?: string;
  ai?: AIConfigUpdate;
}

export interface AIProvider {
  id: string;
  label: string;
  base_url: string;
  model: string;
  requires_key: boolean;
}

export interface AITestPayload {
  provider?: string;
  base_url?: string;
  model?: string;
  temperature?: number;
  max_tokens?: number;
  api_key?: string;
}

export interface AIModelOption {
  id: string;
  name: string;
}

export interface AIModelsResponse {
  models: AIModelOption[];
  message: string;
}

export interface AITestResponse {
  ok: boolean;
  message: string;
  latency_ms: number;
  model: string;
  suggested_provider: string | null;
}

export interface Format {
  format: string;
  label: string;
  extension: string;
  mime: string;
  preview: string;
}

export interface ArtifactValidation {
  ok?: boolean;
  details?: Record<string, unknown>;
  errors?: string[];
}

export interface Artifact {
  id: string;
  title: string;
  format: string;
  mime: string;
  size_bytes: number;
  status: string;
  created_at: string;
  download_url: string;
  validation: ArtifactValidation;
  assignment_id?: string | null;
}

export interface CreateArtifactPayload {
  title: string;
  format: string;
  prompt?: string;
  blocks?: unknown[];
  options?: Record<string, unknown>;
  report_title_page?: ReportTitlePagePayload;
  source_note_id?: string | null;
  source_assignment_id?: string | null;
}

export interface Diagnostics {
  data_dir: string;
  database_bytes: number;
  artifacts_bytes: number;
  disk_free_bytes: number;
  keyring_available: boolean;
  version: string;
}

export type AssignmentStatus = "todo" | "doing" | "done";
export type AssignmentPriority = "low" | "med" | "high";

export interface Course {
  id: string;
  name: string;
  code: string | null;
  term: string | null;
  color: string;
  description: string | null;
  position: number;
  assignment_count: number;
  open_assignment_count: number;
  created_at: string;
  updated_at: string;
}

export interface CoursePayload {
  name: string;
  code?: string;
  term?: string;
  color?: string;
  description?: string;
  position?: number;
}

export type AttachmentPurpose = "reference" | "course_book" | "lecture_slides" | "assignment_brief" | "agent_upload";

export interface ChecklistItem {
  id: string;
  text: string;
  done: boolean;
  position: number;
}

export interface AssignmentSummary {
  id: string;
  course_id: string;
  course_name: string;
  course_color: string;
  title: string;
  due_at: string;
  priority: AssignmentPriority;
  status: AssignmentStatus;
  position: number;
  checklist_done: number;
  checklist_total: number;
}

export interface Assignment {
  id: string;
  course_id: string;
  course_name: string;
  course_color: string;
  title: string;
  description: string | null;
  due_at: string;
  timezone: string;
  status: AssignmentStatus;
  priority: AssignmentPriority;
  position: number;
  checklist: ChecklistItem[];
  created_at: string;
  updated_at: string;
}

export interface AssignmentPayload {
  course_id: string;
  title: string;
  description?: string;
  due_at: string;
  timezone?: string;
  status?: AssignmentStatus;
  priority?: AssignmentPriority;
  position?: number;
  checklist?: string[];
}

export interface AssignmentUpdatePayload {
  course_id?: string;
  title?: string;
  description?: string;
  due_at?: string;
  timezone?: string;
  status?: AssignmentStatus;
  priority?: AssignmentPriority;
  position?: number;
}

export interface DayGroup {
  date: string;
  items: AssignmentSummary[];
}

export interface RecentNote {
  id: string;
  title: string;
  updated_at: string;
  course_id: string | null;
  course_name: string | null;
  course_color: string | null;
}

export interface Dashboard {
  timezone: string;
  today: AssignmentSummary[];
  next_days: DayGroup[];
  recent_notes: RecentNote[];
  counts: {
    courses: number;
    assignments: number;
    due_this_week: number;
  };
}

export interface Upcoming {
  timezone: string;
  days: DayGroup[];
}

export interface CalendarDay {
  date: string;
  count: number;
  items: AssignmentSummary[];
}

export interface CalendarResponse {
  month: string;
  timezone: string;
  days: CalendarDay[];
}

export interface CalendarRangeResponse {
  timezone: string;
  days: DayGroup[];
}

export interface Attachment {
  id: string;
  note_id: string | null;
  target_type: "note" | "course" | "assignment" | "conversation";
  target_id: string;
  purpose: AttachmentPurpose;
  file_name: string;
  mime: string;
  size_bytes: number;
  sha256: string;
  preview_safe: boolean;
  created_at: string;
  download_url: string;
}

export type PlanStatus =
  | "draft"
  | "approved"
  | "running"
  | "completed"
  | "failed"
  | "cancelled";
export type PlanStepStatus =
  | "pending"
  | "in_progress"
  | "done"
  | "failed"
  | "skipped";
export type RubricStatus = "unverified" | "met" | "unmet" | "needs_review";

export interface PlanStep {
  id: string;
  position: number;
  title: string;
  detail: string;
  depends_on: number[];
  status: PlanStepStatus;
  output: string | null;
  verification: Record<string, unknown> | null;
  acceptance: string;
  deliverable_path: string | null;
  deliverable_format: string | null;
  attempts: number;
}

export interface RubricCriterion {
  id: string;
  position: number;
  text: string;
  step_position: number | null;
  status: RubricStatus;
  evidence: string;
}

export interface WorkPlan {
  id: string;
  assignment_id: string | null;
  title: string;
  goal: string;
  status: PlanStatus;
  constraints: string[];
  assumptions: string[];
  risks: string[];
  deliverables: string[];
  steps: PlanStep[];
  rubric: RubricCriterion[];
  created_at: string;
  updated_at: string;
}

export interface PlanStepIn {
  title: string;
  detail?: string;
  depends_on?: number[];
  acceptance?: string;
  deliverable_path?: string | null;
  deliverable_format?: string | null;
}

export interface PlanCreate {
  assignment_id?: string | null;
  title: string;
  goal?: string;
  constraints?: string[];
  assumptions?: string[];
  risks?: string[];
  deliverables?: string[];
  steps?: PlanStepIn[];
  rubric?: Array<{ text: string; step_position: number }>;
}

export interface PlanPatch {
  title?: string;
  goal?: string;
  constraints?: string[];
  assumptions?: string[];
  risks?: string[];
  deliverables?: string[];
}

export interface PlanStepPatch {
  title?: string;
  detail?: string;
  depends_on?: number[];
  acceptance?: string;
  deliverable_path?: string | null;
  deliverable_format?: string | null;
}

export interface PlanListOut {
  plans: WorkPlan[];
  total: number;
}

export interface PackageOut {
  artifact: Artifact;
  manifest: {
    title: string;
    goal: string;
    assignment_id: string | null;
    created_at: string;
    steps: Array<Record<string, unknown>>;
    rubric: Array<Record<string, unknown>>;
    unresolved: string[];
    files: Array<Record<string, unknown>>;
  };
}

export interface PlanExtractResponse {
  agent_run_id: string;
  plan: WorkPlan;
}

export interface ExecutionOut {
  artifact: Artifact;
  evidence: {
    cells: number;
    code_cells: number;
    clean_cells: number;
    error_cells: number;
    output_chars: number;
    plots: number;
    ok: boolean;
    detail: string;
    runner: string;
    duration_ms: number;
  };
  plan: WorkPlan | null;
}

export interface Note {
  id: string;
  title: string;
  body: string;
  body_bytes: number;
  version: number;
  last_saved_at: string;
  course_id: string | null;
  course_name: string | null;
  course_color: string | null;
  assignment_id: string | null;
  assignment_title: string | null;
  lecture_title: string | null;
  attachments: Attachment[];
  attachment: Attachment | null;
  summary: string | null;
  summary_version: number | null;
  summary_stale: boolean;
  tags: string[];
  created_at: string;
  updated_at: string;
}

export interface NoteSummaryRecord {
  id: string;
  summary: string;
  source_version: number;
  agent_run_id: string | null;
  created_at: string;
}

export interface NoteSummary {
  id: string;
  title: string;
  updated_at: string;
  course_id: string | null;
  course_name: string | null;
  course_color: string | null;
  assignment_id: string | null;
  assignment_title: string | null;
  lecture_title: string | null;
  has_attachment: boolean;
  attachment_count: number;
  tags: string[];
}

export interface NotePayload {
  title?: string;
  body?: string;
  course_id?: string | null;
  assignment_id?: string | null;
  lecture_title?: string | null;
  tags?: string[];
}

export interface NoteUpdatePayload extends NotePayload {
  version: number;
}

export interface SearchResult {
  kind: "note" | "assignment" | "course";
  id: string;
  title: string;
  snippet: string;
  rank: number;
  updated_at: string | null;
  due_at: string | null;
  course_name: string | null;
  course_color: string | null;
}

export interface SearchResponse {
  results: SearchResult[];
  total: number;
  offset: number;
  limit: number;
  fallback: boolean;
}

export interface SummarizeResponse {
  agent_run_id: string;
  summary: string;
  note_version: number;
}

export interface BreakdownResponse {
  agent_run_id: string;
  sub_tasks: ChecklistItem[];
  checklist: ChecklistItem[];
}

export interface AgentCreatePayload {
  request: string;
  format: string;
  title?: string;
  note_id?: string;
  assignment_id?: string;
  report_title_page?: ReportTitlePagePayload;
}

export interface ReportTitlePagePayload {
  enabled: boolean;
  mode: "details" | "image";
  style: "classic" | "minimal";
  institution: string;
  department: string;
  document_type: string;
  subtitle: string;
  group_members: string;
  student_name: string;
  degree_program: string;
  registration_number: string;
  supervisor: string;
  course: string;
  submission_date: string;
  image_data?: string;
}

export interface AgentCreateResponse {
  agent_run_id: string;
  artifact: Artifact;
  ai_used: boolean;
  notice: string | null;
}

export type AgentTaskKind = "summarize" | "breakdown" | "create";

export interface AgentTaskPayload {
  kind: AgentTaskKind;
  note_id?: string;
  assignment_id?: string;
  request?: string;
  format?: string;
  title?: string;
}

export interface AgentTaskStarted {
  task_id: string;
  kind: AgentTaskKind;
  provider: string;
  model: string;
}

export interface AgentTaskEvent {
  event: "stage" | "completed" | "failed" | "cancelled";
  data: Record<string, unknown>;
}

export type ChatMode = "ask" | "work";
export type ChatContextType = "workspace" | "course" | "assignment" | "note";

export interface ChatConversationSummary {
  id: string;
  title: string;
  archived: boolean;
  created_at: string;
  updated_at: string;
  message_count: number;
  preview: string;
}

export interface ChatMessage {
  id: string;
  conversation_id: string;
  role: "user" | "assistant";
  content: string;
  status: string;
  mode: ChatMode;
  provider: string | null;
  model_id: string | null;
  model_label: string | null;
  model: string | null;
  context_type: string | null;
  context_id: string | null;
  context_label: string | null;
  attachment_ids: string[];
  error_code: string | null;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface ChatRun {
  id: string;
  conversation_id: string;
  user_message_id: string | null;
  assistant_message_id: string | null;
  mode: ChatMode;
  provider: string | null;
  model_id: string | null;
  model_label: string | null;
  model: string | null;
  status: string;
  plan: string[];
  events: Array<{ seq: number; event: string; data: Record<string, unknown> }>;
  result: Record<string, unknown>;
  input_tokens: number;
  output_tokens: number;
  duration_ms: number;
  error_code: string | null;
  error_message: string | null;
  started_at: string;
  finished_at: string | null;
}

export interface ChatConversation extends ChatConversationSummary {
  messages: ChatMessage[];
  runs: ChatRun[];
  active_run: ChatRun | null;
}

export interface ChatConversationList {
  conversations: ChatConversationSummary[];
  total: number;
  archived: boolean;
}

export interface ChatMessageStarted {
  conversation: ChatConversationSummary;
  user_message: ChatMessage;
  assistant_message: ChatMessage;
  run: ChatRun;
  /** True when the request id matched an earlier submit (no new run). */
  duplicate?: boolean;
}

/** Structured failure attached to a failed run (spec §11). */
export interface AgentFailure {
  category: string;
  message: string;
  next_step: string;
  recoverable: boolean;
  trace_id: string;
}

export interface ToolReceipt {
  id: string;
  tool: string;
  side_effect: "read" | "write" | string;
  status: "started" | "completed" | "failed" | "interrupted" | string;
  args: Record<string, unknown>;
  result_summary: string | null;
  error: string | null;
  started_at: string;
  finished_at: string | null;
}

export interface ChatRunEvent {
  event:
    | "message_started"
    | "message_delta"
    | "status_changed"
    | "tool_started"
    | "tool_progress"
    | "tool_completed"
    | "tool_failed"
    | "approval_required"
    | "artifact_created"
    | "usage_updated"
    | "message_completed"
    | "message_failed"
    | "generation_cancelled"
    | string;
  data: Record<string, unknown>;
}

export interface ChatApprovalDecision {
  type: "approve" | "reject" | "respond";
  message?: string;
  answers?: Record<string, unknown>;
}

export type QuestionType =
  | "single_select"
  | "multi_select"
  | "dropdown"
  | "short_text"
  | "long_text"
  | "numeric"
  | "date";

export interface QuestionOption {
  value: string;
  label: string;
  description?: string;
}

export interface ClarificationQuestion {
  id: string;
  label: string;
  type: QuestionType;
  required?: boolean;
  options?: QuestionOption[];
  default?: unknown;
  placeholder?: string;
  min_value?: number;
  max_value?: number;
  help_text?: string;
}

export interface ClarificationPayload {
  type?: "clarification";
  title?: string;
  description?: string;
  artifact_type?: string;
  questions: ClarificationQuestion[];
}

export interface ChatCapability {
  id: string;
  label: string;
  description: string;
  permission: "read" | "write";
  external: boolean;
}

export interface ChatCapabilities {
  tools: ChatCapability[];
  external_integrations: boolean;
  note: string;
}

export interface DataCounts {
  courses: number;
  assignments: number;
  notes: number;
  artifacts: number;
  attachments: number;
  agent_runs: number;
}

export interface Backup {
  name: string;
  size_bytes: number;
  created_at: string;
  download_url: string;
}

export interface DataSummary {
  counts: DataCounts;
  backups: Backup[];
  reset_phrase: string;
}

export interface ImportResult {
  dry_run: boolean;
  courses_created: number;
  courses_reused: number;
  assignments_created: number;
  notes_created: number;
  checklist_created: number;
  attachments_created: number;
  artifacts_created: number;
  summaries_created: number;
  warnings: string[];
}

export interface RestoreResult {
  restored: boolean;
  counts: Record<string, number>;
  safety_backup: string | null;
  message: string;
}

export interface AuditRun {
  id: string;
  agent_type: string;
  status: string;
  input_ref_type: string | null;
  input_ref_id: string | null;
  input_title: string | null;
  provider: string | null;
  model: string | null;
  input_tokens: number;
  output_tokens: number;
  duration_ms: number;
  error_code: string | null;
  started_at: string;
  finished_at: string | null;
}

export interface AuditArtifact {
  id: string;
  title: string;
  format: string;
  status: string;
  size_bytes: number;
  created_at: string;
}

export interface AuditResponse {
  runs: AuditRun[];
  artifacts: AuditArtifact[];
}

export class ApiError extends Error {
  status: number;
  code?: string;
  detail?: unknown;

  constructor(message: string, status: number, detail?: unknown) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
    if (detail && typeof detail === "object" && "code" in detail) {
      this.code = String((detail as { code: unknown }).code);
    }
  }
}

function queryString(
  params: Record<string, string | number | undefined | null>,
): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      search.set(key, String(value));
    }
  }
  const query = search.toString();
  return query ? `?${query}` : "";
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers ?? {}),
    },
  });

  if (!response.ok) {
    let body: unknown;
    try {
      body = await response.json();
    } catch {
      body = null;
    }
    const detail = (body as { detail?: unknown } | null)?.detail;
    const message =
      typeof detail === "string"
        ? detail
        : typeof detail === "object" && detail !== null && "message" in detail
          ? String((detail as { message: unknown }).message)
          : `Request failed (${response.status})`;
    throw new ApiError(message, response.status, detail);
  }

  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const api = {
  health: () => request<HealthResponse>("/api/health"),
  config: () => request<ConfigResponse>("/api/config"),
  updateConfig: (payload: ConfigUpdate) =>
    request<ConfigResponse>("/api/config", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  setupInstall: (payload: SetupInstallPayload) =>
    request<SetupInstallResponse>("/api/setup/install", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  pickFolder: (initialDir?: string) =>
    request<FolderPickResponse>("/api/setup/pick-folder", {
      method: "POST",
      body: JSON.stringify({ initial_dir: initialDir ?? null }),
    }),
  startSignIn: () =>
    request<SignInStart>("/api/setup/sign-in", { method: "POST" }),
  checkForUpdates: () =>
    request<UpdateCheckResponse>("/api/updates/check", {
      method: "POST",
    }),
  installUpdate: () =>
    request<UpdateInstallResponse>("/api/updates/install", {
      method: "POST",
    }),
  saveApiKey: (apiKey: string) =>
    request<ConfigResponse>("/api/config/ai-key", {
      method: "PUT",
      body: JSON.stringify({ api_key: apiKey }),
    }),
  deleteApiKey: () =>
    request<ConfigResponse>("/api/config/ai-key", { method: "DELETE" }),
  activateStarterTrial: (payload: StarterTrialActivatePayload) =>
    request<ConfigResponse>("/api/config/starter-trial", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  revokeStarterTrial: () =>
    request<ConfigResponse>("/api/config/starter-trial", { method: "DELETE" }),
  providers: () => request<AIProvider[]>("/api/ai/providers"),
  listAiModels: (payload: {
    provider?: string;
    base_url?: string;
    api_key?: string;
  }) =>
    request<AIModelsResponse>("/api/ai/models", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  testAi: (payload?: AITestPayload) =>
    request<AITestResponse>("/api/ai/test", {
      method: "POST",
      body: JSON.stringify(payload ?? {}),
    }),
  probeModel: (modelId: string) =>
    request<{
      model_id: string;
      supports_tools: boolean;
      message: string;
    }>(`/api/ai/models/${encodeURIComponent(modelId)}/probe`, {
      method: "POST",
    }),
  courses: () => request<Course[]>("/api/courses"),
  course: (id: string) => request<Course>(`/api/courses/${id}`),
  createCourse: (payload: CoursePayload) =>
    request<Course>("/api/courses", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateCourse: (id: string, payload: Partial<CoursePayload>) =>
    request<Course>(`/api/courses/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteCourse: (id: string) =>
    request<void>(`/api/courses/${id}`, { method: "DELETE" }),
  assignments: (params?: {
    course_id?: string;
    status?: AssignmentStatus;
    from_date?: string;
    to_date?: string;
  }) => request<AssignmentSummary[]>(`/api/assignments${queryString(params ?? {})}`),
  assignment: (id: string) =>
    request<Assignment>(`/api/assignments/${id}`),
  createAssignment: (payload: AssignmentPayload) =>
    request<Assignment>("/api/assignments", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateAssignment: (id: string, payload: AssignmentUpdatePayload) =>
    request<Assignment>(`/api/assignments/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteAssignment: (id: string) =>
    request<void>(`/api/assignments/${id}`, { method: "DELETE" }),
  setAssignmentStatus: (id: string, status: AssignmentStatus) =>
    request<Assignment>(`/api/assignments/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),
  addChecklistItem: (assignmentId: string, text: string) =>
    request<ChecklistItem>(`/api/assignments/${assignmentId}/checklist`, {
      method: "POST",
      body: JSON.stringify({ text }),
    }),
  updateChecklistItem: (
    assignmentId: string,
    itemId: string,
    payload: { text?: string; done?: boolean; position?: number },
  ) =>
    request<ChecklistItem>(
      `/api/assignments/${assignmentId}/checklist/${itemId}`,
      { method: "PATCH", body: JSON.stringify(payload) },
    ),
  deleteChecklistItem: (assignmentId: string, itemId: string) =>
    request<void>(
      `/api/assignments/${assignmentId}/checklist/${itemId}`,
      { method: "DELETE" },
    ),
  dashboard: () => request<Dashboard>("/api/dashboard"),
  upcoming: (days = 7) =>
    request<Upcoming>(`/api/upcoming${queryString({ days })}`),
  calendar: (month: string) =>
    request<CalendarResponse>(`/api/calendar${queryString({ month })}`),
  calendarRange: (start: string, days = 7) =>
    request<CalendarRangeResponse>(
      `/api/calendar/range${queryString({ start, days })}`,
    ),
  notes: (params?: {
    course_id?: string;
    assignment_id?: string;
    limit?: number;
  }) => request<NoteSummary[]>(`/api/notes${queryString(params ?? {})}`),
  note: (id: string) => request<Note>(`/api/notes/${id}`),
  noteSummaries: (id: string, limit = 20) =>
    request<NoteSummaryRecord[]>(
      `/api/notes/${id}/summaries${queryString({ limit })}`,
    ),
  createNote: (payload: NotePayload) =>
    request<Note>("/api/notes", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  updateNote: (id: string, payload: NoteUpdatePayload) =>
    request<Note>(`/api/notes/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteNote: (id: string) =>
    request<void>(`/api/notes/${id}`, { method: "DELETE" }),
  getAttachment: (noteId: string) =>
    request<Attachment>(`/api/notes/${noteId}/attachment`),
  attachments: (noteId: string) =>
    request<Attachment[]>(`/api/notes/${noteId}/attachments`),
  targetAttachments: (targetType: "course" | "assignment" | "conversation" | "note", targetId: string) =>
    request<Attachment[]>(`/api/attachments${queryString({ target_type: targetType, target_id: targetId })}`),
  deleteAttachment: (attachmentId: string) =>
    request<void>(`/api/attachments/${attachmentId}`, { method: "DELETE" }),
  reorderAssignments: (courseId: string, assignmentIds: string[]) =>
    request<void>("/api/assignments/order", {
      method: "PUT",
      body: JSON.stringify({
        course_id: courseId,
        assignment_ids: assignmentIds,
      }),
    }),
  search: (query: string, types?: string[], limit = 50, offset = 0) => {
    const params = new URLSearchParams({
      q: query,
      limit: String(limit),
      offset: String(offset),
    });
    for (const type of types ?? []) {
      params.append("type", type);
    }
    return request<SearchResponse>(`/api/search?${params.toString()}`);
  },
  formats: () => request<Format[]>("/api/artifacts/formats"),
  artifacts: (limit = 200) =>
    request<Artifact[]>(`/api/artifacts${queryString({ limit })}`),
  createArtifact: (payload: CreateArtifactPayload) =>
    request<Artifact>("/api/artifacts", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  summarizeNote: (noteId: string, signal?: AbortSignal) =>
    request<SummarizeResponse>("/api/agents/summarize", {
      method: "POST",
      body: JSON.stringify({ note_id: noteId }),
      signal,
    }),
  breakdownAssignment: (assignmentId: string, signal?: AbortSignal) =>
    request<BreakdownResponse>("/api/agents/breakdown", {
      method: "POST",
      body: JSON.stringify({ assignment_id: assignmentId }),
      signal,
    }),
  agentCreate: (payload: AgentCreatePayload, signal?: AbortSignal) =>
    request<AgentCreateResponse>("/api/agents/create", {
      method: "POST",
      body: JSON.stringify(payload),
      signal,
    }),
  startAgentTask: (payload: AgentTaskPayload) =>
    request<AgentTaskStarted>("/api/agents/tasks", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  cancelAgentTask: (taskId: string) =>
    request<{ task_id: string; cancelled: boolean; status: string }>(
      `/api/agents/tasks/${taskId}/cancel`,
      { method: "POST" },
    ),
  agentConversations: (params?: {
    q?: string;
    archived?: boolean;
    limit?: number;
    offset?: number;
  }) =>
    request<ChatConversationList>(
      `/api/agent/conversations${queryString({
        q: params?.q,
        archived: String(params?.archived ?? false),
        limit: params?.limit ?? 50,
        offset: params?.offset ?? 0,
      })}`,
    ),
  createAgentConversation: (title?: string) =>
    request<ChatConversationSummary>("/api/agent/conversations", {
      method: "POST",
      body: JSON.stringify({ title: title ?? null }),
    }),
  agentConversation: (id: string) =>
    request<ChatConversation>(`/api/agent/conversations/${id}`),
  updateAgentConversation: (
    id: string,
    payload: { title?: string; archived?: boolean },
  ) =>
    request<ChatConversationSummary>(`/api/agent/conversations/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  deleteAgentConversation: (id: string) =>
    request<void>(`/api/agent/conversations/${id}`, { method: "DELETE" }),
  sendAgentMessage: (
    conversationId: string,
    payload: {
      content: string;
      mode: ChatMode;
      model_id?: string;
      context_type?: ChatContextType;
      context_id?: string;
      attachment_ids?: string[];
      plan_step_id?: string;
      /** Idempotency key: re-sending it never starts a second run. */
      client_request_id?: string;
    },
  ) =>
    request<ChatMessageStarted>(
      `/api/agent/conversations/${conversationId}/messages`,
      {
        method: "POST",
        body: JSON.stringify(payload),
      },
    ),
  retryAgentMessage: (conversationId: string, messageId: string) =>
    request<ChatMessageStarted>(
      `/api/agent/conversations/${conversationId}/messages/${messageId}/retry`,
      { method: "POST" },
    ),
  agentRun: (runId: string) =>
    request<{ run: ChatRun }>(`/api/agent/runs/${runId}`),
  agentRunReceipts: (runId: string) =>
    request<{ run_id: string; receipts: ToolReceipt[] }>(
      `/api/agent/runs/${runId}/receipts`,
    ),
  cancelAgentRun: (runId: string) =>
    request<{ run_id: string; status: string }>(
      `/api/agent/runs/${runId}/cancel`,
      { method: "POST" },
    ),
  approveAgentRun: (runId: string, decisions: ChatApprovalDecision[]) =>
    request<{ run_id: string; status: string }>(
      `/api/agent/runs/${runId}/approve`,
      {
        method: "POST",
        body: JSON.stringify({ decisions }),
      },
    ),
  agentCapabilities: () => request<ChatCapabilities>("/api/agent/capabilities"),
  extractPlan: (assignmentId: string) =>
    request<PlanExtractResponse>("/api/agents/plan/extract", {
      method: "POST",
      body: JSON.stringify({ assignment_id: assignmentId }),
    }),
  recordExecution: (payload: {
    plan_id?: string;
    step_id?: string;
    assignment_id?: string;
    source_artifact_id?: string;
    title?: string;
    notebook: string;
    duration_ms?: number;
    runner?: string;
  }) =>
    request<ExecutionOut>("/api/executions", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  plans: (assignmentId?: string) =>
    request<PlanListOut>(
      `/api/plans${queryString({ assignment_id: assignmentId })}`,
    ),
  plan: (planId: string) => request<WorkPlan>(`/api/plans/${planId}`),
  createPlan: (payload: PlanCreate) =>
    request<WorkPlan>("/api/plans", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  patchPlan: (planId: string, payload: PlanPatch) =>
    request<WorkPlan>(`/api/plans/${planId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  replacePlanSteps: (planId: string, steps: PlanStepIn[]) =>
    request<WorkPlan>(`/api/plans/${planId}/steps`, {
      method: "PUT",
      body: JSON.stringify(steps),
    }),
  patchPlanStep: (planId: string, stepId: string, payload: PlanStepPatch) =>
    request<WorkPlan>(`/api/plans/${planId}/steps/${stepId}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  transitionPlan: (planId: string, status: PlanStatus) =>
    request<WorkPlan>(`/api/plans/${planId}/transition`, {
      method: "POST",
      body: JSON.stringify({ status }),
    }),
  planStepRuns: (planId: string, stepId: string) =>
    request<{
      runs: Array<{ id: string; status: string; conversation_id: string }>;
    }>(`/api/plans/${planId}/steps/${stepId}/runs`),
  packagePlan: (planId: string) =>
    request<PackageOut>(`/api/plans/${planId}/package`, { method: "POST" }),
  updatePlanStepStatus: (
    planId: string,
    stepId: string,
    payload: {
      status: PlanStepStatus;
      output?: string;
      verification?: Record<string, unknown>;
    },
  ) =>
    request<WorkPlan>(`/api/plans/${planId}/steps/${stepId}/status`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deletePlan: (planId: string) =>
    request<void>(`/api/plans/${planId}`, { method: "DELETE" }),
  audit: (
    limit = 100,
    filters?: { agent_type?: string; status?: string; days?: number },
  ) =>
    request<AuditResponse>(
      `/api/audit${queryString({ limit, ...(filters ?? {}) })}`,
    ),
  dataSummary: () => request<DataSummary>("/api/data/summary"),
  createBackup: () =>
    request<Backup>("/api/data/backup", { method: "POST" }),
  deleteBackup: (name: string) =>
    request<void>(`/api/data/backups/${encodeURIComponent(name)}`, {
      method: "DELETE",
    }),
  resetData: (confirmation: string) =>
    request<DataSummary>("/api/data/reset", {
      method: "POST",
      body: JSON.stringify({ confirmation }),
    }),
  deleteArtifact: (id: string) =>
    request<void>(`/api/artifacts/${id}`, { method: "DELETE" }),
  diagnostics: () => request<Diagnostics>("/api/diagnostics"),
  openDataDir: () =>
    request<{ ok: boolean }>("/api/diagnostics/open-data-dir", {
      method: "POST",
    }),
};

export async function uploadAttachment(
  noteId: string,
  file: File,
): Promise<Attachment> {
  const form = new FormData();
  form.append("file", file);
  const response = await fetch(`/api/notes/${noteId}/attachment`, {
    method: "POST",
    body: form,
  });
  if (!response.ok) {
    let detail: unknown;
    try {
      detail = (await response.json())?.detail;
    } catch {
      detail = null;
    }
    const message =
      typeof detail === "string"
        ? detail
        : typeof detail === "object" && detail !== null && "message" in detail
          ? String((detail as { message: unknown }).message)
          : `Upload failed (${response.status})`;
    throw new ApiError(message, response.status, detail);
  }
  return (await response.json()) as Attachment;
}

export async function uploadTargetAttachment(
  targetType: "course" | "assignment" | "conversation" | "note",
  targetId: string,
  file: File,
  purpose: AttachmentPurpose = "reference",
): Promise<Attachment> {
  const form = new FormData();
  form.append("file", file);
  form.append("target_type", targetType);
  form.append("target_id", targetId);
  form.append("purpose", purpose);
  const response = await fetch("/api/attachments", { method: "POST", body: form });
  if (!response.ok) {
    let detail: unknown;
    try { detail = (await response.json())?.detail; } catch { detail = null; }
    const message = typeof detail === "object" && detail !== null && "message" in detail
      ? String((detail as { message: unknown }).message)
      : `Upload failed (${response.status})`;
    throw new ApiError(message, response.status, detail);
  }
  return (await response.json()) as Attachment;
}

export async function streamAgentTask(
  taskId: string,
  onEvent: (event: AgentTaskEvent) => void,
  signal?: AbortSignal,
): Promise<AgentTaskEvent> {
  const response = await fetch(`/api/agents/tasks/${taskId}/events`, {
    signal,
    headers: { Accept: "text/event-stream" },
  });
  if (!response.ok) {
    let detail: unknown;
    try {
      detail = (await response.json())?.detail;
    } catch {
      detail = null;
    }
    const message =
      typeof detail === "object" && detail !== null && "message" in detail
        ? String((detail as { message: unknown }).message)
        : `Could not open the task stream (${response.status})`;
    throw new ApiError(message, response.status, detail);
  }
  if (!response.body) throw new Error("The task stream was empty");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finalEvent: AgentTaskEvent | null = null;

  function dispatch(chunk: string) {
    let event = "message";
    const data: string[] = [];
    for (const rawLine of chunk.split("\n")) {
      const line = rawLine.replace(/\r$/, "");
      if (line.startsWith("event:")) event = line.slice(6).trim();
      if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
    }
    if (!data.length) return;
    let parsed: unknown;
    try {
      parsed = JSON.parse(data.join("\n"));
    } catch {
      return;
    }
    const result: AgentTaskEvent = {
      event: event as AgentTaskEvent["event"],
      data:
        typeof parsed === "object" && parsed !== null
          ? (parsed as Record<string, unknown>)
          : { value: parsed },
    };
    onEvent(result);
    if (["completed", "failed", "cancelled"].includes(result.event)) {
      finalEvent = result;
    }
  }

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let boundary = buffer.indexOf("\n\n");
    while (boundary >= 0) {
      dispatch(buffer.slice(0, boundary));
      buffer = buffer.slice(boundary + 2);
      boundary = buffer.indexOf("\n\n");
    }
  }
  if (buffer.trim()) dispatch(buffer);
  if (!finalEvent) throw new Error("The task stream ended before a result");
  return finalEvent;
}

export async function streamChatRun(
  runId: string,
  onEvent: (event: ChatRunEvent) => void,
  signal?: AbortSignal,
  after = 0,
): Promise<ChatRunEvent> {
  const response = await fetch(
    `/api/agent/runs/${runId}/events?after=${after}`,
    {
      signal,
      headers: { Accept: "text/event-stream" },
    },
  );
  if (!response.ok) {
    let detail: unknown;
    try {
      detail = (await response.json())?.detail;
    } catch {
      detail = null;
    }
    const message =
      typeof detail === "object" && detail !== null && "message" in detail
        ? String((detail as { message: unknown }).message)
        : `Could not open the Agent stream (${response.status})`;
    throw new ApiError(message, response.status, detail);
  }
  if (!response.body) throw new Error("The Agent stream was empty");
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let finalEvent: ChatRunEvent | null = null;
  const terminal = new Set([
    "message_completed",
    "message_failed",
    "generation_cancelled",
    "approval_required",
  ]);

  function dispatch(chunk: string) {
    let event = "message";
    const data: string[] = [];
    for (const rawLine of chunk.split("\n")) {
      const line = rawLine.replace(/\r$/, "");
      if (line.startsWith("event:")) event = line.slice(6).trim();
      if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
    }
    if (!data.length) return;
    let parsed: unknown;
    try {
      parsed = JSON.parse(data.join("\n"));
    } catch {
      return;
    }
    const result: ChatRunEvent = {
      event,
      data:
        typeof parsed === "object" && parsed !== null
          ? (parsed as Record<string, unknown>)
          : { value: parsed },
    };
    onEvent(result);
    if (terminal.has(result.event)) finalEvent = result;
  }

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let boundary = buffer.indexOf("\n\n");
    while (boundary >= 0) {
      dispatch(buffer.slice(0, boundary));
      buffer = buffer.slice(boundary + 2);
      boundary = buffer.indexOf("\n\n");
    }
  }
  if (buffer.trim()) dispatch(buffer);
  if (!finalEvent) throw new Error("The Agent stream ended before a result");
  return finalEvent;
}

const STREAM_RETRY_DELAYS_MS = [400, 1000, 2000, 4000, 8000];

function sleep(ms: number, signal?: AbortSignal): Promise<void> {
  return new Promise((resolve, reject) => {
    const timer = setTimeout(resolve, ms);
    signal?.addEventListener(
      "abort",
      () => {
        clearTimeout(timer);
        reject(new DOMException("Aborted", "AbortError"));
      },
      { once: true },
    );
  });
}

/**
 * Stream a run and transparently resume after a dropped connection.
 *
 * Reconnects send the last seen event id (`after`), the server replays only
 * newer events, and already-seen ids are dropped, so a refresh, sleep or
 * network blip never duplicates or loses visible progress. HTTP errors
 * (404 etc.) are not retried; only transport failures and early stream ends.
 * `onReconnecting(attempt)` lets the UI show honest connection state.
 */
export async function streamChatRunResumable(
  runId: string,
  onEvent: (event: ChatRunEvent) => void,
  signal: AbortSignal | undefined,
  options: { after?: number; onReconnecting?: (attempt: number) => void } = {},
): Promise<ChatRunEvent> {
  let lastSeq = options.after ?? 0;
  let attempt = 0;
  for (;;) {
    try {
      const final = await streamChatRun(
        runId,
        (event) => {
          const seq = Number(event.data.seq ?? 0);
          if (seq && seq <= lastSeq) return;
          if (seq) lastSeq = seq;
          attempt = 0; // progress resets the retry budget
          onEvent(event);
        },
        signal,
        lastSeq,
      );
      return final;
    } catch (error) {
      if (signal?.aborted) throw error;
      if (error instanceof DOMException && error.name === "AbortError") throw error;
      if (error instanceof ApiError) throw error;
      if (attempt >= STREAM_RETRY_DELAYS_MS.length) throw error;
      options.onReconnecting?.(attempt + 1);
      await sleep(STREAM_RETRY_DELAYS_MS[attempt], signal);
      attempt += 1;
    }
  }
}

async function uploadFile<T>(path: string, file: File): Promise<T> {
  const form = new FormData();
  form.append("file", file);
  const response = await fetch(path, { method: "POST", body: form });
  if (!response.ok) {
    let detail: unknown;
    try {
      detail = (await response.json())?.detail;
    } catch {
      detail = null;
    }
    const message =
      typeof detail === "string"
        ? detail
        : typeof detail === "object" && detail !== null && "message" in detail
          ? String((detail as { message: unknown }).message)
          : `Request failed (${response.status})`;
    throw new ApiError(message, response.status, detail);
  }
  return (await response.json()) as T;
}

export function importData(file: File, dryRun = false): Promise<ImportResult> {
  return uploadFile<ImportResult>(
    `/api/data/import?dry_run=${dryRun ? "true" : "false"}`,
    file,
  );
}

export function restoreBackup(file: File): Promise<RestoreResult> {
  return uploadFile<RestoreResult>("/api/data/restore", file);
}

export function inlineDownloadUrl(artifact: Artifact): string {
  return `${artifact.download_url}?inline=1`;
}

export function inlineAttachmentUrl(attachment: Attachment): string {
  return `${attachment.download_url}?inline=1`;
}
