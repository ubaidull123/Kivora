import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CheckCircle2,
  FolderOpen,
  KeyRound,
  Save,
  ShieldCheck,
  XCircle,
} from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "../components/ui/Card";
import { Field, Input, Select } from "../components/ui/Input";
import { Spinner, Switch } from "../components/ui/Spinner";
import {
  api,
  type AIProvider,
  type AITestResponse,
  type ConfigResponse,
  type Diagnostics,
} from "../lib/api";
import { formatBytes } from "../lib/utils";

function LoadingCard({ message }: { message: string }) {
  return (
    <Card>
      <CardContent className="flex items-center gap-2 pt-6 text-sm text-ink-3">
        <Spinner /> {message}
      </CardContent>
    </Card>
  );
}

function ErrorCard({ message }: { message: string }) {
  return (
    <Card>
      <CardContent className="pt-6">
        <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
          {message}
        </p>
      </CardContent>
    </Card>
  );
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

  const [profileName, setProfileName] = useState(config.profile_name);
  const [timezone, setTimezone] = useState(config.timezone);
  const [aiEnabled, setAiEnabled] = useState(config.ai.enabled);
  const [provider, setProvider] = useState(config.ai.provider);
  const [baseUrl, setBaseUrl] = useState(config.ai.base_url);
  const [model, setModel] = useState(config.ai.model);
  const [temperature, setTemperature] = useState(config.ai.temperature);
  const [maxTokens, setMaxTokens] = useState(config.ai.max_tokens);
  const [apiKey, setApiKey] = useState("");
  const [testResult, setTestResult] = useState<AITestResponse | null>(null);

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
          enabled: aiEnabled,
          provider,
          base_url: baseUrl.trim(),
          model: model.trim(),
          temperature,
          max_tokens: maxTokens,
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
    mutationFn: api.testAi,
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

  function handleProviderChange(value: string) {
    setProvider(value);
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
      <section>
        <p className="text-sm font-medium text-accent">Settings</p>
        <h1 className="mt-1 text-3xl font-semibold tracking-tight text-ink-1">
          Everything stays on this device.
        </h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-ink-2">
          Your profile, database, artifacts, and keys live in one local folder.
          AI is optional and off by default.
        </p>
      </section>

      <div className="grid gap-6 lg:grid-cols-[1.4fr_1fr]">
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Profile</CardTitle>
              <CardDescription>
                Used for greetings and deadlines. No account or email required.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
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
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <div className="flex items-start justify-between gap-4">
                <div>
                  <CardTitle>AI provider</CardTitle>
                  <CardDescription>
                    Use any OpenAI-compatible endpoint. The key is stored in the
                    OS credential manager, never in the database.
                  </CardDescription>
                </div>
                <Switch
                  checked={aiEnabled}
                  onChange={setAiEnabled}
                  label="Enable AI"
                />
              </div>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={aiEnabled ? "success" : "neutral"}>
                  {aiEnabled ? "AI enabled" : "AI off"}
                </Badge>
                <Badge variant={hasKey ? "accent" : "neutral"}>
                  {hasKey ? "Key stored" : "No key"}
                </Badge>
                {!keyringAvailable ? (
                  <Badge variant="warn">Credential store unavailable</Badge>
                ) : null}
              </div>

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
                <Field label="Model" htmlFor="ai-model">
                  <Input
                    id="ai-model"
                    value={model}
                    onChange={(event) => setModel(event.target.value)}
                    placeholder="gpt-4.1-mini"
                    maxLength={120}
                  />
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
                  />
                  <Button
                    variant="secondary"
                    onClick={() => saveKey.mutate()}
                    disabled={!apiKey.trim() || saveKey.isPending}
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
                  disabled={testAi.isPending || !aiEnabled}
                >
                  {testAi.isPending ? <Spinner /> : null}
                  Test connection
                </Button>
                <p className="text-xs text-ink-3">
                  Save settings before testing.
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
                </div>
              ) : null}
            </CardContent>
          </Card>
        </div>

        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>Local data</CardTitle>
              <CardDescription>
                One folder holds the database, artifacts, backups, and logs.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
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
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Privacy</CardTitle>
              <CardDescription>What this app does and does not do.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-sm text-ink-2">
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
                Kivora v{diagnostics?.version ?? "0.1.0"} · Phase 0
              </p>
            </CardContent>
          </Card>
        </div>
      </div>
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
