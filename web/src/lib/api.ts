export interface HealthResponse {
  status: "ok" | "degraded";
  version: string;
  checks: Record<string, string>;
}

export interface AIConfig {
  enabled: boolean;
  provider: string;
  base_url: string;
  model: string;
  temperature: number;
  max_tokens: number;
  has_api_key: boolean;
  key_hint: string | null;
}

export interface ConfigResponse {
  profile_name: string;
  timezone: string;
  theme: string;
  locale: string;
  ai: AIConfig;
  keyring_available: boolean;
  data_dir: string;
}

export interface AIConfigUpdate {
  enabled: boolean;
  provider: string;
  base_url: string;
  model: string;
  temperature: number;
  max_tokens: number;
}

export interface ConfigUpdate {
  profile_name?: string;
  timezone?: string;
  theme?: string;
  locale?: string;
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
}

export interface CreateArtifactPayload {
  title: string;
  format: string;
  prompt?: string;
  blocks?: unknown[];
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
    throw new Error(message);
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
  saveApiKey: (apiKey: string) =>
    request<ConfigResponse>("/api/config/ai-key", {
      method: "PUT",
      body: JSON.stringify({ api_key: apiKey }),
    }),
  deleteApiKey: () =>
    request<ConfigResponse>("/api/config/ai-key", { method: "DELETE" }),
  providers: () => request<AIProvider[]>("/api/ai/providers"),
  testAi: (payload?: AITestPayload) =>
    request<AITestResponse>("/api/ai/test", {
      method: "POST",
      body: JSON.stringify(payload ?? {}),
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
  formats: () => request<Format[]>("/api/artifacts/formats"),
  artifacts: () => request<Artifact[]>("/api/artifacts"),
  createArtifact: (payload: CreateArtifactPayload) =>
    request<Artifact>("/api/artifacts", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  diagnostics: () => request<Diagnostics>("/api/diagnostics"),
  openDataDir: () =>
    request<{ ok: boolean }>("/api/diagnostics/open-data-dir", {
      method: "POST",
    }),
};

export function inlineDownloadUrl(artifact: Artifact): string {
  return `${artifact.download_url}?inline=1`;
}
