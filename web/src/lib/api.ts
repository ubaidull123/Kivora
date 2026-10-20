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
