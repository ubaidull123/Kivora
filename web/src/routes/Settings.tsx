import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  FolderOpen,
  KeyRound,
  Monitor,
  Moon,
  Plus,
  Save,
  ShieldCheck,
  Sun,
  Trash2,
  Wrench,
  XCircle,
} from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { DataSettings } from "../components/DataSettings";
import { PageHeader } from "../components/PageHeader";
import { StarterTrialCard } from "../components/StarterTrialCard";
import { SectionHeader } from "../components/ui/Card";
import { useTheme, type Theme } from "../lib/theme";
import { probeSandbox } from "../lib/sandbox/runner";
import { Badge } from "../components/ui/Badge";
import { AiUsageNotice } from "../components/AiUsageNotice";
import { Button } from "../components/ui/Button";
import { Field, Input, Select } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";
import {
  api,
  FREE_STARTER_MODELS,
  type AIProvider,
  type AITestResponse,
  type ChatModel,
  type ConfigResponse,
  type Diagnostics,
} from "../lib/api";
import { formatBytes } from "../lib/utils";

function LoadingCard({ message }: { message: string }) {
  return (
    <section className="space-y-4">
      <div className="flex items-center gap-2 pt-6 text-sm text-ink-3">
        <Spinner /> {message}
      </div>
    </section>
  );
}

function ErrorCard({ message }: { message: string }) {
  return (
    <section className="space-y-4">
      <div className="pt-6">
        <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
          {message}
        </p>
      </div>
    </section>
  );
}

const PROVIDER_LABELS: Record<string, string> = {
  openai: "OpenAI",
  openrouter: "OpenRouter",
  groq: "Groq",
  together: "Together",
  ollama: "Ollama",
  lmstudio: "LM Studio",
  custom: "Custom",
};

function clampNumber(value: number, min: number, max: number, fallback: number) {
  if (!Number.isFinite(value)) return fallback;
  return Math.min(max, Math.max(min, value));
}

function detectKeyProvider(key: string): string | null {
  if (!key) return null;
  if (key.startsWith("sk-or-v1-")) return "openrouter";
  if (key.startsWith("gsk_")) return "groq";
  if (key.startsWith("sk-ant-")) return "anthropic";
  if (key.startsWith("sk-")) return "openai";
  return null;
}

function SettingsForm({
  config,
  providers,
  diagnostics,
}: {
  config: ConfigResponse;
  providers: AIProvider[];
  diagnostics?: Diagnostics;
}) {
  const queryClient = useQueryClient();
  const { theme, setTheme } = useTheme();
  const capabilities = useQuery({
    queryKey: ["agent-capabilities"],
    queryFn: api.agentCapabilities,
  });

  const [profileName, setProfileName] = useState(config.profile_name);
  const [timezone, setTimezone] = useState(config.timezone);
  const [provider, setProvider] = useState(config.ai.provider);
  const [baseUrl, setBaseUrl] = useState(config.ai.base_url);
  const [model, setModel] = useState(config.ai.model);
  const [temperature, setTemperature] = useState(config.ai.temperature);
  const [maxTokens, setMaxTokens] = useState(config.ai.max_tokens);
  const [summaryPerMinute, setSummaryPerMinute] = useState(
    config.ai.summary_per_minute,
  );
  const [breakdownPerMinute, setBreakdownPerMinute] = useState(
    config.ai.breakdown_per_minute,
  );
  const [planPerMinute, setPlanPerMinute] = useState(
    config.ai.plan_per_minute ?? 20,
  );
  const [createPerMinute, setCreatePerMinute] = useState(
    config.ai.create_per_minute,
  );
  const [createPerDay, setCreatePerDay] = useState(config.ai.create_per_day);
  const [dailyTokenCap, setDailyTokenCap] = useState(
    config.ai.daily_token_cap,
  );
  const [modelOptions, setModelOptions] = useState<
    Array<{ id: string; name: string }>
  >([]);
  const [modelMessage, setModelMessage] = useState("");
  const [loadingModels, setLoadingModels] = useState(false);
  const [apiKey, setApiKey] = useState("");
  const [testResult, setTestResult] = useState<AITestResponse | null>(null);
  const [chatModels, setChatModels] = useState<ChatModel[]>(
    config.ai.chat_models ?? [],
  );
  const [defaultChatModel, setDefaultChatModel] = useState<string | null>(
    config.ai.default_chat_model,
  );

  const safeTemperature = clampNumber(temperature, 0, 2, 0.2);
  const safeMaxTokens = Math.round(clampNumber(maxTokens, 1, 128_000, 2048));
  const typedKeyHint = detectKeyProvider(apiKey);
  const savedKeyHint = config.ai.key_hint;
  const savedHintMismatch =
    savedKeyHint !== null &&
    ["openai", "openrouter", "groq"].includes(savedKeyHint) &&
    savedKeyHint !== provider;
  const typedHintMismatch =
    typedKeyHint !== null &&
    ["openai", "openrouter", "groq"].includes(typedKeyHint) &&
    typedKeyHint !== provider;
  const savedHintLabel = savedKeyHint
    ? (PROVIDER_LABELS[savedKeyHint] ?? savedKeyHint)
    : "";
  const typedHintLabel = typedKeyHint
    ? (PROVIDER_LABELS[typedKeyHint] ?? typedKeyHint)
    : "";

  const saveTheme = useMutation({
    mutationFn: (next: Theme) => api.updateConfig({ theme: next }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["config"] });
    },
    onError: (error: Error) =>
      toast.error("Theme saved on this device only", {
        description: error.message,
      }),
  });

  function chooseTheme(next: Theme) {
    setTheme(next);
    saveTheme.mutate(next);
  }

  function addChatModel() {
    if (chatModels.length >= 5) return;
    const id = `chat-${Date.now().toString(36)}-${Math.random()
      .toString(36)
      .slice(2, 7)}`;
    const next = [
      ...chatModels,
      { id, label: `Model ${chatModels.length + 1}`, model: "" },
    ];
    setChatModels(next);
    if (!defaultChatModel) setDefaultChatModel(id);
  }

  function updateChatModel(id: string, patch: Partial<ChatModel>) {
    setChatModels((current) =>
      current.map((model) =>
        model.id === id ? { ...model, ...patch } : model,
      ),
    );
  }

  function removeChatModel(id: string) {
    const next = chatModels.filter((model) => model.id !== id);
    setChatModels(next);
    if (defaultChatModel === id) {
      setDefaultChatModel(next[0]?.id ?? null);
    }
  }

  const saveProfile = useMutation({
    mutationFn: () =>
      api.updateConfig({
        profile_name: profileName.trim(),
        timezone: timezone.trim() || "UTC",
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["config"] });
      toast.success("Profile saved");
    },
    onError: (error: Error) =>
      toast.error("Could not save profile", { description: error.message }),
  });

  const saveAi = useMutation({
    mutationFn: () =>
      api.updateConfig({
        ai: {
          enabled: true,
          provider,
          base_url: baseUrl.trim(),
          model: model.trim(),
          temperature: safeTemperature,
          max_tokens: safeMaxTokens,
          summary_per_minute: Math.round(
            clampNumber(summaryPerMinute, 1, 300, 30),
          ),
          breakdown_per_minute: Math.round(
            clampNumber(breakdownPerMinute, 1, 300, 20),
          ),
          plan_per_minute: Math.round(clampNumber(planPerMinute, 1, 300, 20)),
          create_per_minute: Math.round(
            clampNumber(createPerMinute, 1, 300, 30),
          ),
          create_per_day: Math.round(
            clampNumber(createPerDay, 1, 5000, 500),
          ),
          daily_token_cap: Math.round(
            clampNumber(dailyTokenCap, 1000, 50_000_000, 2_000_000),
          ),
          chat_models: chatModels
            .map((model) => ({
              ...model,
              label: model.label.trim(),
              model: model.model.trim(),
            }))
            .filter((model) => model.label && model.model),
          default_chat_model:
            defaultChatModel &&
            chatModels.some(
              (model) =>
                model.id === defaultChatModel &&
                model.label.trim() &&
                model.model.trim(),
            )
              ? defaultChatModel
              : null,
        },
      }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["config"] });
      toast.success("AI settings saved");
    },
    onError: (error: Error) =>
      toast.error("Could not save AI settings", {
        description: error.message,
      }),
  });

  const saveKey = useMutation({
    mutationFn: () => api.saveApiKey(apiKey.trim()),
    onSuccess: () => {
      setApiKey("");
      setTestResult(null);
      void queryClient.invalidateQueries({ queryKey: ["config"] });
      toast.success("API key stored in the OS credential manager");
    },
    onError: (error: Error) =>
      toast.error("Could not store the API key", {
        description: error.message,
      }),
  });

  const removeKey = useMutation({
    mutationFn: api.deleteApiKey,
    onSuccess: () => {
      setApiKey("");
      setTestResult(null);
      void queryClient.invalidateQueries({ queryKey: ["config"] });
      toast.success("API key removed");
    },
    onError: (error: Error) =>
      toast.error("Could not remove the API key", {
        description: error.message,
      }),
  });

  const testAi = useMutation({
    mutationFn: () =>
      api.testAi({
        provider,
        base_url: baseUrl,
        model,
        temperature: safeTemperature,
        max_tokens: safeMaxTokens,
        api_key: apiKey.trim() || undefined,
      }),
    onSuccess: (result) => {
      setTestResult(result);
      if (result.ok) {
        toast.success("AI connection works", {
          description: `${result.latency_ms} ms · ${result.model}`,
        });
      } else {
        toast.error("AI connection failed", { description: result.message });
      }
    },
    onError: (error: Error) =>
      toast.error("Could not test the connection", {
        description: error.message,
      }),
  });

  const openFolder = useMutation({
    mutationFn: api.openDataDir,
    onError: (error: Error) =>
      toast.error("Could not open the data folder", {
        description: error.message,
      }),
  });

  async function loadModels() {
    setLoadingModels(true);
    setModelMessage("");
    try {
      const result = await api.listAiModels({
        provider,
        base_url: baseUrl.trim(),
        api_key: apiKey.trim() || undefined,
      });
      setModelOptions(result.models);
      setModelMessage(
        result.models.length
          ? "Pick a model from the list, or keep typing an id."
          : result.message || "No models were returned.",
      );
    } catch (error) {
      setModelOptions([]);
      setModelMessage(
        error instanceof Error ? error.message : "Could not load models.",
      );
    } finally {
      setLoadingModels(false);
    }
  }

  function handleProviderChange(value: string) {
    setProvider(value);
    setTestResult(null);
    const preset = providers.find((item) => item.id === value);
    if (preset && value !== "custom") {
      setBaseUrl(preset.base_url);
      setModel(preset.model);
    }
  }

  const hasKey = config.ai.has_api_key;
  const keyringAvailable = config.keyring_available;

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Settings"
        title="Settings"
        description="Your data stays on this device. Manage your profile and AI connection here."
      />

      <div className="grid gap-x-12 gap-y-12 lg:grid-cols-[1.35fr_1fr]">
        <div className="space-y-10">
          <section className="space-y-4">
                          <h2 className="text-[15px] font-semibold tracking-[-0.01em] text-ink-1">Profile</h2>
              <p className="mt-1 max-w-[72ch] text-[12.5px] leading-5 text-ink-3">
                Used for greetings and deadlines. No account or email required.
              </p>
                        <div className="space-y-4">
              <Field label="Name" htmlFor="profile-name">
                <Input
                  id="profile-name"
                  value={profileName}
                  onChange={(event) => setProfileName(event.target.value)}
                  placeholder="Maya"
                  maxLength={80}
                />
              </Field>
              <Field
                label="Timezone"
                htmlFor="profile-timezone"
                hint="IANA timezone, for example America/Toronto or Europe/London."
              >
                <Input
                  id="profile-timezone"
                  value={timezone}
                  onChange={(event) => setTimezone(event.target.value)}
                  placeholder="America/Toronto"
                  maxLength={64}
                />
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  onClick={() =>
                    setTimezone(
                      Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
                    )
                  }
                >
                  Use this device&apos;s timezone
                </Button>
              </Field>
              <Button
                onClick={() => saveProfile.mutate()}
                disabled={saveProfile.isPending}
              >
                {saveProfile.isPending ? (
                  <Spinner />
                ) : (
                  <Save className="h-4 w-4" />
                )}
                Save profile
              </Button>
            </div>
          </section>

          <section className="space-y-4">
                          <SectionHeader
                title="AI provider"
                description="Use any OpenAI-compatible endpoint. The key is stored in the OS credential manager, never in the database."
              />
                        <div className="space-y-4">
              <AiUsageNotice ai={config.ai} />
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="success" dot>
                  Always on
                </Badge>
                <Badge variant={hasKey ? "accent" : "neutral"}>
                  {hasKey ? "Key stored" : "No key"}
                </Badge>
                {!keyringAvailable ? (
                  <Badge variant="warn">Credential store unavailable</Badge>
                ) : null}
              </div>
              <p className="text-xs text-ink-3">
                The Agent is available whenever a provider is configured; add
                a key to use a hosted provider.
              </p>

              <StarterTrialCard
                ai={config.ai}
                onActivated={(res) => {
                  setProvider(res.ai.provider);
                  setBaseUrl(res.ai.base_url);
                  setModel(res.ai.model);
                  setChatModels(res.ai.chat_models ?? []);
                  setDefaultChatModel(res.ai.default_chat_model);
                }}
              />

              {savedHintMismatch ? (
                <div className="rounded-lg bg-warn-soft px-3 py-2.5 text-sm text-warn">
                  <p>
                    Your saved key looks like it belongs to {savedHintLabel},
                    but the selected provider is{" "}
                    {PROVIDER_LABELS[provider] ?? provider}.
                  </p>
                  <Button
                    variant="secondary"
                    size="sm"
                    className="mt-2"
                    onClick={() =>
                      handleProviderChange(savedKeyHint ?? provider)
                    }
                  >
                    Use {savedHintLabel}
                  </Button>
                </div>
              ) : null}

              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Provider" htmlFor="ai-provider">
                  <Select
                    id="ai-provider"
                    value={provider}
                    onChange={(event) =>
                      handleProviderChange(event.target.value)
                    }
                  >
                    {providers.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.label}
                      </option>
                    ))}
                  </Select>
                </Field>
                <Field
                  label="Model"
                  htmlFor="ai-model"
                  hint="Load the provider's live list so a retired preset id cannot break the Agent."
                >
                  <div className="space-y-2">
                    <Input
                      id="ai-model"
                      list="ai-model-options"
                      value={model}
                      onChange={(event) => setModel(event.target.value)}
                      placeholder="gpt-4.1-mini"
                      maxLength={120}
                    />
                    <div className="flex flex-wrap items-center gap-2">
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => void loadModels()}
                        disabled={loadingModels}
                      >
                        {loadingModels ? <Spinner /> : null}
                        Load models
                      </Button>
                      {modelOptions.length ? (
                        <span className="text-xs text-ink-3">
                          {modelOptions.length} available
                        </span>
                      ) : null}
                    </div>
                    <datalist id="ai-model-options">
                      {(modelOptions.length
                        ? modelOptions
                        : config.ai.trial_active
                          ? (config.ai.free_models?.length
                              ? config.ai.free_models
                              : FREE_STARTER_MODELS
                            ).map((id) => ({ id, name: `${id} (Free Starter)` }))
                          : []
                      ).map((option) => (
                        <option key={option.id} value={option.id}>
                          {option.name}
                        </option>
                      ))}
                    </datalist>
                    {modelMessage ? (
                      <p className="text-xs text-ink-3">{modelMessage}</p>
                    ) : null}
                  </div>
                </Field>
              </div>

              <Field
                label="Base URL"
                htmlFor="ai-base-url"
                hint="OpenAI, OpenRouter, Groq, Together, Ollama, LM Studio, or your own endpoint."
              >
                <Input
                  id="ai-base-url"
                  value={baseUrl}
                  onChange={(event) => setBaseUrl(event.target.value)}
                  placeholder="https://api.openai.com/v1"
                  maxLength={500}
                />
              </Field>

              <div className="border-t border-border pt-4">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <p className="text-sm font-medium text-ink-1">Chat models</p>
                    <p className="mt-1 text-xs text-ink-3">
                      Pin 1–5 models for the Agent model picker. They share this
                      provider connection and key.
                    </p>
                  </div>
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={addChatModel}
                    disabled={chatModels.length >= 5}
                  >
                    <Plus className="h-3.5 w-3.5" />
                    Add model
                  </Button>
                </div>
                {chatModels.length ? (
                  <div className="mt-3 space-y-2">
                    {chatModels.map((chatModel, index) => (
                      <div
                        key={chatModel.id}
                        className="grid gap-2 rounded-lg bg-surface-2/50 p-2 sm:grid-cols-[minmax(0,1fr)_minmax(0,1fr)_auto_auto]"
                      >
                        <Input
                          aria-label={`Model display name ${index + 1}`}
                          value={chatModel.label}
                          onChange={(event) =>
                            updateChatModel(chatModel.id, {
                              label: event.target.value,
                            })
                          }
                          placeholder="Display name"
                          maxLength={80}
                        />
                        <Input
                          aria-label={`Model ID ${index + 1}`}
                          value={chatModel.model}
                          onChange={(event) =>
                            updateChatModel(chatModel.id, {
                              model: event.target.value,
                            })
                          }
                          placeholder="provider-model-id"
                          maxLength={120}
                        />
                        <label className="flex cursor-pointer items-center gap-1.5 px-1 text-xs text-ink-2">
                          <input
                            type="radio"
                            name="default-chat-model"
                            checked={defaultChatModel === chatModel.id}
                            onChange={() => setDefaultChatModel(chatModel.id)}
                            className="h-3.5 w-3.5 accent-accent"
                          />
                          Default
                        </label>
                        <Button
                          variant="ghost"
                          size="sm"
                          aria-label={`Remove model ${index + 1}`}
                          onClick={() => removeChatModel(chatModel.id)}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="mt-3 text-xs text-ink-3">
                    No pinned models yet. The provider model above is used as
                    the fallback.
                  </p>
                )}
                {chatModels.length >= 5 ? (
                  <p className="mt-2 text-xs text-ink-3">
                    Five is the maximum number of chat models.
                  </p>
                ) : null}
              </div>

              <details className="rounded-xl bg-surface-2/50 p-3.5">
                <summary className="cursor-pointer select-none text-xs font-medium text-ink-2">
                  Advanced model limits
                </summary>
                <div className="mt-3 space-y-4">
                  <div className="grid gap-4 sm:grid-cols-2">
                    <Field label="Temperature" htmlFor="ai-temperature">
                      <Input
                        id="ai-temperature"
                        type="number"
                        min={0}
                        max={2}
                        step={0.1}
                        value={temperature}
                        onChange={(event) =>
                          setTemperature(Number(event.target.value) || 0)
                        }
                      />
                    </Field>
                    <Field label="Max tokens" htmlFor="ai-max-tokens">
                      <Input
                        id="ai-max-tokens"
                        type="number"
                        min={1}
                        max={128000}
                        step={1}
                        value={maxTokens}
                        onChange={(event) =>
                          setMaxTokens(Number(event.target.value) || 1)
                        }
                      />
                    </Field>
                  </div>

                  <div>
                    <p className="text-xs font-medium text-ink-2">Agent limits</p>
                    <p className="mt-1 text-xs text-ink-3">
                      Local rate limits. The token cap is shared across all
                      agents.
                    </p>
                    <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                      <Field
                        label="Summaries / minute"
                        htmlFor="ai-summary-limit"
                      >
                        <Input
                          id="ai-summary-limit"
                          type="number"
                          min={1}
                          max={300}
                          value={summaryPerMinute}
                          onChange={(event) =>
                            setSummaryPerMinute(Number(event.target.value) || 1)
                          }
                        />
                      </Field>
                      <Field
                        label="Breakdowns / minute"
                        htmlFor="ai-breakdown-limit"
                      >
                        <Input
                          id="ai-breakdown-limit"
                          type="number"
                          min={1}
                          max={300}
                          value={breakdownPerMinute}
                          onChange={(event) =>
                            setBreakdownPerMinute(
                              Number(event.target.value) || 1,
                            )
                          }
                        />
                      </Field>
                      <Field label="Plans / minute" htmlFor="ai-plan-limit">
                        <Input
                          id="ai-plan-limit"
                          type="number"
                          min={1}
                          max={300}
                          value={planPerMinute}
                          onChange={(event) =>
                            setPlanPerMinute(Number(event.target.value) || 1)
                          }
                        />
                      </Field>
                      <Field label="Creates / minute" htmlFor="ai-create-limit">
                        <Input
                          id="ai-create-limit"
                          type="number"
                          min={1}
                          max={300}
                          value={createPerMinute}
                          onChange={(event) =>
                            setCreatePerMinute(Number(event.target.value) || 1)
                          }
                        />
                      </Field>
                      <Field label="Creates / day" htmlFor="ai-create-day-limit">
                        <Input
                          id="ai-create-day-limit"
                          type="number"
                          min={1}
                          max={5000}
                          value={createPerDay}
                          onChange={(event) =>
                            setCreatePerDay(Number(event.target.value) || 1)
                          }
                        />
                      </Field>
                      <Field
                        label="Daily token cap"
                        htmlFor="ai-token-limit"
                        hint="1,000 to 10,000,000"
                      >
                        <Input
                          id="ai-token-limit"
                          type="number"
                          min={1000}
                          max={50_000_000}
                          step={1000}
                          value={dailyTokenCap}
                          onChange={(event) =>
                            setDailyTokenCap(Number(event.target.value) || 1000)
                          }
                        />
                      </Field>
                    </div>
                  </div>
                </div>
              </details>

              <Field
                label="API key"
                htmlFor="ai-api-key"
                hint="Stored with the operating system's credential manager. Leave blank to keep the current key."
              >
                <div className="flex flex-col gap-2 sm:flex-row">
                  <Input
                    id="ai-api-key"
                    type="password"
                    value={apiKey}
                    onChange={(event) => setApiKey(event.target.value)}
                    placeholder={hasKey ? "A key is already stored" : "sk-…"}
                    autoComplete="off"
                    maxLength={500}
                    className="min-w-0 flex-1"
                  />
                  <Button
                    variant="secondary"
                    onClick={() => saveKey.mutate()}
                    disabled={!apiKey.trim() || saveKey.isPending}
                    className="shrink-0 whitespace-nowrap"
                  >
                    {saveKey.isPending ? (
                      <Spinner />
                    ) : (
                      <KeyRound className="h-4 w-4" />
                    )}
                    Save key
                  </Button>
                  {hasKey ? (
                    <Button
                      variant="ghost"
                      onClick={() => removeKey.mutate()}
                      disabled={removeKey.isPending}
                    >
                      Remove
                    </Button>
                  ) : null}
                </div>
                {typedHintMismatch ? (
                  <p className="text-xs text-warn">
                    This key looks like it belongs to {typedHintLabel}. Select{" "}
                    {typedHintLabel} above.
                  </p>
                ) : null}
              </Field>

              <div className="flex flex-wrap items-center gap-2">
                <Button
                  onClick={() => saveAi.mutate()}
                  disabled={saveAi.isPending}
                >
                  {saveAi.isPending ? (
                    <Spinner />
                  ) : (
                    <Save className="h-4 w-4" />
                  )}
                  Save AI settings
                </Button>
                <Button
                  variant="secondary"
                  onClick={() => testAi.mutate()}
                  disabled={testAi.isPending}
                >
                  {testAi.isPending ? <Spinner /> : null}
                  Test connection
                </Button>
                <p className="text-xs text-ink-3">
                  Tests the values above before saving. The Agent is always
                  available once a provider is configured.
                </p>
              </div>

              {testResult ? (
                <div
                  className={
                    testResult.ok
                      ? "rounded-lg bg-success-soft px-3 py-2.5"
                      : "rounded-lg bg-danger-soft px-3 py-2.5"
                  }
                >
                  <div className="flex items-center gap-2">
                    {testResult.ok ? (
                      <CheckCircle2 className="h-4 w-4 text-success" />
                    ) : (
                      <XCircle className="h-4 w-4 text-danger" />
                    )}
                    <p
                      className={
                        testResult.ok
                          ? "text-sm font-medium text-success"
                          : "text-sm font-medium text-danger"
                      }
                    >
                      {testResult.ok ? "Connection works" : "Connection failed"}
                    </p>
                  </div>
                  <p className="mt-1 break-words text-xs text-ink-2">
                    {testResult.message}
                    {testResult.ok
                      ? ` · ${testResult.latency_ms} ms · ${testResult.model}`
                      : ""}
                  </p>
                  {testResult.ok ? (
                    <p className="mt-1 text-xs text-ink-2">
                      Save the AI settings to use this connection.
                    </p>
                  ) : null}
                  {!testResult.ok && testResult.suggested_provider ? (
                    <Button
                      variant="secondary"
                      size="sm"
                      className="mt-2"
                      onClick={() =>
                        handleProviderChange(testResult.suggested_provider ?? "")
                      }
                    >
                      Use{" "}
                      {PROVIDER_LABELS[testResult.suggested_provider] ??
                        testResult.suggested_provider}
                    </Button>
                  ) : null}
                </div>
              ) : null}
            </div>
          </section>
        </div>

        <div className="space-y-10">
          <section className="space-y-4">
                          <h2 className="text-[15px] font-semibold tracking-[-0.01em] text-ink-1">Appearance</h2>
              <p className="mt-1 max-w-[72ch] text-[12.5px] leading-5 text-ink-3">
                Choose a theme. System follows this device.
              </p>
                        <div>
              <div className="grid grid-cols-3 gap-1 rounded-lg bg-surface-2 p-1">
                {[
                  { value: "system" as Theme, label: "System", icon: Monitor },
                  { value: "light" as Theme, label: "Light", icon: Sun },
                  { value: "dark" as Theme, label: "Dark", icon: Moon },
                ].map((option) => {
                  const Icon = option.icon;
                  const selected = theme === option.value;
                  return (
                    <button
                      key={option.value}
                      type="button"
                      aria-pressed={selected}
                      onClick={() => chooseTheme(option.value)}
                      className={
                        selected
                          ? "flex h-8 items-center justify-center gap-1.5 rounded-md bg-surface-1 text-xs font-medium text-ink-1 shadow-sm"
                          : "flex h-8 items-center justify-center gap-1.5 rounded-md text-xs font-medium text-ink-3 hover:text-ink-1"
                      }
                    >
                      <Icon className="h-3.5 w-3.5" />
                      {option.label}
                    </button>
                  );
                })}
              </div>
            </div>
          </section>

          <section className="space-y-4">
                          <h2 className="text-[15px] font-semibold tracking-[-0.01em] text-ink-1">Local data</h2>
              <p className="mt-1 max-w-[72ch] text-[12.5px] leading-5 text-ink-3">
                One folder holds the database, artifacts, backups, and logs.
              </p>
                        <div className="space-y-4">
              <code className="block break-all rounded-lg bg-surface-2 px-3 py-2 text-xs text-ink-2">
                {config.data_dir}
              </code>
              <Button
                variant="secondary"
                onClick={() => openFolder.mutate()}
                disabled={openFolder.isPending}
              >
                {openFolder.isPending ? (
                  <Spinner />
                ) : (
                  <FolderOpen className="h-4 w-4" />
                )}
                Open data folder
              </Button>
              <div className="space-y-2 border-t border-border pt-3 text-sm">
                <div className="flex items-center justify-between gap-3">
                  <span className="text-ink-3">Database</span>
                  <span className="font-medium text-ink-1">
                    {formatBytes(diagnostics?.database_bytes ?? 0)}
                  </span>
                </div>
                <div className="flex items-center justify-between gap-3">
                  <span className="text-ink-3">Artifacts</span>
                  <span className="font-medium text-ink-1">
                    {formatBytes(diagnostics?.artifacts_bytes ?? 0)}
                  </span>
                </div>
                <div className="flex items-center justify-between gap-3">
                  <span className="text-ink-3">Free disk</span>
                  <span className="font-medium text-ink-1">
                    {formatBytes(diagnostics?.disk_free_bytes ?? 0)}
                  </span>
                </div>
              </div>
            </div>
          </section>

          <section className="space-y-4">
                          <div className="flex items-center gap-2">
                <Wrench className="h-4 w-4 text-accent" />
                <h2 className="text-[15px] font-semibold tracking-[-0.01em] text-ink-1">Agent capabilities</h2>
              </div>
              <p className="mt-1 max-w-[72ch] text-[12.5px] leading-5 text-ink-3">
                Built-in local tools available to Work mode.
              </p>
                        <div className="space-y-2">
              {capabilities.data?.tools.map((tool) => (
                <div
                  key={tool.id}
                  className="flex items-start justify-between gap-3 border-b border-border py-2.5 last:border-0"
                >
                  <div className="min-w-0">
                    <p className="text-xs font-medium text-ink-1">{tool.label}</p>
                    <p className="mt-0.5 text-[11px] leading-5 text-ink-3">
                      {tool.description}
                    </p>
                  </div>
                  <Badge variant={tool.permission === "write" ? "accent" : "neutral"}>
                    {tool.permission}
                  </Badge>
                </div>
              ))}
              <p className="border-t border-border pt-2 text-[11px] leading-5 text-ink-3">
                External MCP servers and third-party plugins are not available
                in this local-only release.
              </p>
              <SandboxProbeRow />
            </div>
          </section>

          <section className="space-y-4">
                          <h2 className="text-[15px] font-semibold tracking-[-0.01em] text-ink-1">Privacy</h2>
              <p className="mt-1 max-w-[72ch] text-[12.5px] leading-5 text-ink-3">What this app does and does not do.</p>
                        <div className="space-y-3 text-sm leading-6 text-ink-2">
              <div className="flex items-start gap-2">
                <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-success" />
                <span>No cloud account and no telemetry.</span>
              </div>
              <div className="flex items-start gap-2">
                <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-success" />
                <span>Nothing is uploaded unless you enable AI and send a request.</span>
              </div>
              <div className="flex items-start gap-2">
                <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-success" />
                <span>API keys never appear in the database or logs.</span>
              </div>
              <p className="pt-2 text-xs text-ink-3">
                Kivora v{diagnostics?.version ?? "0.1.0"} · local release candidate
              </p>
            </div>
          </section>
        </div>
      </div>

      <DataSettings />
    </div>
  );
}

export default function Settings() {
  const config = useQuery({ queryKey: ["config"], queryFn: api.config });
  const providers = useQuery({
    queryKey: ["ai-providers"],
    queryFn: api.providers,
  });
  const diagnostics = useQuery({
    queryKey: ["diagnostics"],
    queryFn: api.diagnostics,
  });

  if (config.isPending) {
    return <LoadingCard message="Loading settings…" />;
  }

  if (config.isError) {
    return <ErrorCard message={config.error.message} />;
  }

  return (
    <SettingsForm
      config={config.data}
      providers={providers.data ?? []}
      diagnostics={diagnostics.data}
    />
  );
}

function SandboxProbeRow() {
  const probe = useQuery({
    queryKey: ["sandbox-probe"],
    queryFn: probeSandbox,
    staleTime: Infinity,
  });
  const available = probe.data?.available === true;
  return (
    <div className="flex items-start justify-between gap-3 border-b border-border py-2.5 last:border-0">
      <div className="min-w-0">
        <p className="text-xs font-medium text-ink-1">Code sandbox</p>
        <p className="mt-0.5 text-[11px] leading-5 text-ink-3">
          {probe.isPending
            ? "Checking this machine…"
            : available
              ? "Generated code runs in an isolated WASM Python sandbox on this machine."
              : (probe.data?.reason ?? "Code execution is unavailable.")}
        </p>
      </div>
      <Badge variant={available ? "success" : "warn"}>
        {probe.isPending ? "checking" : available ? "available" : "unavailable"}
      </Badge>
    </div>
  );
}
