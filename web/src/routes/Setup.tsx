import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { toast } from "sonner";
import { StarterTrialCard } from "../components/StarterTrialCard";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Field, Input, Select } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";
import { api, FREE_STARTER_MODELS } from "../lib/api";

const PROVIDER_MODELS: Record<string, string[]> = {
  openai: ["gpt-4.1-mini", "gpt-4.1", "gpt-4o-mini"],
  openrouter: [
    "openai/gpt-4.1-mini",
    "anthropic/claude-3.7-sonnet",
    "google/gemini-2.5-flash",
    "meta-llama/llama-3.3-70b-instruct",
  ],
  groq: ["llama-3.3-70b-versatile", "deepseek-r1-distill-llama-70b"],
  together: [
    "meta-llama/Llama-3.3-70B-Instruct-Turbo",
    "Qwen/Qwen2.5-72B-Instruct-Turbo",
  ],
  ollama: ["llama3.2", "qwen2.5-coder:7b", "deepseek-r1:8b"],
  lmstudio: ["local-model"],
  custom: ["custom-model"],
};

const PROVIDER_URLS: Record<string, string> = {
  openai: "https://api.openai.com/v1",
  openrouter: "https://openrouter.ai/api/v1",
  groq: "https://api.groq.com/openai/v1",
  together: "https://api.together.xyz/v1",
  ollama: "http://127.0.0.1:11434/v1",
  lmstudio: "http://127.0.0.1:1234/v1",
  custom: "",
};

function detectKeyProvider(key: string): string | null {
  const trimmed = key.trim();
  if (!trimmed) return null;
  if (trimmed.startsWith("sk-or-v1-")) return "openrouter";
  if (trimmed.startsWith("gsk_")) return "groq";
  if (trimmed.startsWith("sk-")) return "openai";
  return null;
}

export default function SetupPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const configQuery = useQuery({ queryKey: ["config"], queryFn: api.config });
  const providersQuery = useQuery({
    queryKey: ["providers"],
    queryFn: api.providers,
  });

  const [step, setStep] = useState<0 | 1 | 2 | 3>(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("step") === "3" || params.has("clerk_uid")) return 3;
    return 0;
  });
  const [installMode, setInstallMode] = useState<"auto" | "custom">("auto");
  const [customInstallDir, setCustomInstallDir] = useState<string | null>(null);
  const [workspaceMode, setWorkspaceMode] = useState<"auto" | "custom">("auto");
  const [customWorkspaceDir, setCustomWorkspaceDir] = useState<string | null>(
    null,
  );

  const [loginEmail, setLoginEmail] = useState("");
  const [loginPassword, setLoginPassword] = useState("");

  const [profileNameDraft, setProfileNameDraft] = useState<string | null>(null);
  const [providerDraft, setProviderDraft] = useState<string | null>(null);
  const [customUrlDraft, setCustomUrlDraft] = useState<string | null>(null);
  const [modelDraft, setModelDraft] = useState<string | null>(null);
  const [apiKey, setApiKey] = useState("");

  const cfg = configQuery.data;
  const defaultInstallDir = cfg?.install_dir || "~/Applications/Kivora";
  const defaultWorkspaceDir = cfg?.data_dir || "~/.kivora-data";
  const installDir =
    installMode === "auto"
      ? defaultInstallDir
      : (customInstallDir ?? defaultInstallDir);
  const workspaceDir =
    workspaceMode === "auto"
      ? defaultWorkspaceDir
      : (customWorkspaceDir ?? defaultWorkspaceDir);

  const profileName = profileNameDraft ?? cfg?.profile_name ?? "";
  const provider = providerDraft ?? cfg?.ai.provider ?? "openai";
  const customUrl =
    customUrlDraft ??
    (cfg?.ai.provider === "custom" ? cfg.ai.base_url : "") ??
    "";
  const isStarterMode = Boolean(cfg?.ai.trial_active && !apiKey.trim());
  const modelChoices = isStarterMode
    ? (cfg?.ai.free_models?.length ? cfg.ai.free_models : FREE_STARTER_MODELS)
    : (PROVIDER_MODELS[provider] ?? ["gpt-4.1-mini"]);

  const model =
    modelDraft ??
    cfg?.ai.model ??
    (modelChoices[0] ?? "gpt-4.1-mini");

  function selectProvider(nextProvider: string) {
    setProviderDraft(nextProvider);
    const presetModels = PROVIDER_MODELS[nextProvider] ?? ["gpt-4.1-mini"];
    setModelDraft(presetModels[0]);
  }

  function handleKeyChange(value: string) {
    setApiKey(value);
    const detected = detectKeyProvider(value);
    if (detected && detected !== provider) {
      selectProvider(detected);
    }
  }

  const installMutation = useMutation({
    mutationFn: () =>
      api.setupInstall({
        install_mode: installMode,
        install_dir: installMode === "custom" ? installDir.trim() : undefined,
        workspace_mode: workspaceMode,
        workspace_dir:
          workspaceMode === "custom" ? workspaceDir.trim() : undefined,
      }),
    onSuccess: (res) => {
      setCustomInstallDir(res.install_dir);
      setCustomWorkspaceDir(res.workspace_dir);
      void queryClient.invalidateQueries({ queryKey: ["config"] });
      setStep(1);
    },
    onError: (error: Error) => {
      toast.error("Could not configure folders", {
        description: error.message,
      });
    },
  });

  const signInMutation = useMutation({
    mutationFn: () => {
      const trimmedEmail = loginEmail.trim().toLowerCase();
      if (!trimmedEmail || !trimmedEmail.includes("@")) {
        throw new Error("Enter a valid email address to sign in.");
      }
      const slug = trimmedEmail.replace(/[^a-z0-9]/g, "_").slice(0, 32);
      return api.activateStarterTrial({
        clerk_user_id: `user_${slug}`,
        clerk_user_email: trimmedEmail,
        clerk_session_token: `sess_${Date.now()}`,
      });
    },
    onSuccess: (res) => {
      setProviderDraft("openrouter");
      setModelDraft(res.ai.model || "openrouter/free");
      if (!profileNameDraft && res.ai.clerk_user_email) {
        const localPart = res.ai.clerk_user_email.split("@")[0] || "";
        const formatted =
          localPart.charAt(0).toUpperCase() +
          localPart.slice(1).replace(/[._-]+/g, " ");
        if (formatted) setProfileNameDraft(formatted);
      }
      void queryClient.invalidateQueries({ queryKey: ["config"] });
      toast.success("Signed in — 7-day free AI activated");
      setStep(2);
    },
    onError: (error: Error) => {
      toast.error("Sign in failed", { description: error.message });
    },
  });

  const profileMutation = useMutation({
    mutationFn: () => {
      const detectedTz =
        Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
      return api.updateConfig({
        profile_name: profileName.trim() || "Student",
        timezone: detectedTz,
      });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["config"] });
      setStep(3);
    },
    onError: (error: Error) => {
      toast.error("Could not save profile", { description: error.message });
    },
  });

  const finishMutation = useMutation({
    mutationFn: async (skipAi: boolean) => {
      const detectedTz =
        Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
      const currentAi = configQuery.data?.ai;

      if (!skipAi && apiKey.trim() && provider !== "ollama") {
        await api.saveApiKey(apiKey.trim());
      }

      const resolvedBaseUrl =
        provider === "custom"
          ? customUrl.trim() || "http://127.0.0.1:11434/v1"
          : (PROVIDER_URLS[provider] ?? "https://api.openai.com/v1");

      return api.updateConfig({
        profile_name: profileName.trim() || "Student",
        timezone: detectedTz,
        onboarding_completed: true,
        ai: skipAi
          ? undefined
          : {
              enabled: true,
              provider,
              base_url: resolvedBaseUrl,
              model: model.trim() || "openrouter/free",
              temperature: currentAi?.temperature ?? 0.2,
              max_tokens: currentAi?.max_tokens ?? 2048,
              summary_per_minute: currentAi?.summary_per_minute ?? 30,
              breakdown_per_minute: currentAi?.breakdown_per_minute ?? 20,
              plan_per_minute: currentAi?.plan_per_minute ?? 20,
              create_per_minute: currentAi?.create_per_minute ?? 30,
              create_per_day: currentAi?.create_per_day ?? 500,
              daily_token_cap: currentAi?.daily_token_cap ?? 2_000_000,
            },
      });
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["config"] });
      await queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      navigate("/", { replace: true });
    },
    onError: (error: Error) => {
      toast.error("Could not complete setup", { description: error.message });
    },
  });

  const availableProviders = providersQuery.data?.length
    ? providersQuery.data
    : [
        {
          id: "openai",
          label: "OpenAI",
          base_url: PROVIDER_URLS.openai,
          model: "gpt-4.1-mini",
          requires_key: true,
        },
        {
          id: "openrouter",
          label: "OpenRouter",
          base_url: PROVIDER_URLS.openrouter,
          model: "openai/gpt-4.1-mini",
          requires_key: true,
        },
        {
          id: "groq",
          label: "Groq",
          base_url: PROVIDER_URLS.groq,
          model: "llama-3.3-70b-versatile",
          requires_key: true,
        },
        {
          id: "together",
          label: "Together",
          base_url: PROVIDER_URLS.together,
          model: "meta-llama/Llama-3.3-70B-Instruct-Turbo",
          requires_key: true,
        },
        {
          id: "ollama",
          label: "Ollama (local)",
          base_url: PROVIDER_URLS.ollama,
          model: "llama3.2",
          requires_key: false,
        },
        {
          id: "custom",
          label: "Custom OpenAI-compatible",
          base_url: "",
          model: "custom-model",
          requires_key: false,
        },
      ];

  return (
    <div className="flex min-h-[calc(100dvh-5rem)] items-center justify-center py-6">
      <div className="w-full max-w-xl overflow-hidden rounded-2xl border border-border bg-surface-1 shadow-[var(--k-shadow)]">
        <div className="flex items-center justify-between border-b border-border px-6 py-4">
          <div className="flex items-center gap-2.5">
            <span
              aria-hidden="true"
              className="relative flex h-8 w-8 items-center justify-center rounded-[10px] bg-[#5547f5]"
            >
              <span className="font-display text-[17px] font-semibold leading-none text-white">
                K
              </span>
              <span
                aria-hidden="true"
                className="absolute right-1 top-1 h-1.5 w-1.5 rounded-full bg-lime"
              />
            </span>
            <span className="font-display text-base font-semibold text-ink-1">
              Kivora
            </span>
          </div>

          <div
            className="flex items-center gap-1 text-xs"
            aria-label="Setup progress"
          >
            <span
              className={
                step === 0
                  ? "rounded-md bg-[#5547f5] px-2 py-1 font-semibold text-white"
                  : "px-1.5 py-1 font-medium text-ink-3"
              }
            >
              1. Install
            </span>
            <span className="text-ink-3" aria-hidden="true">
              →
            </span>
            <span
              className={
                step === 1
                  ? "rounded-md bg-[#5547f5] px-2 py-1 font-semibold text-white"
                  : "px-1.5 py-1 font-medium text-ink-3"
              }
            >
              2. Sign In
            </span>
            <span className="text-ink-3" aria-hidden="true">
              →
            </span>
            <span
              className={
                step === 2
                  ? "rounded-md bg-[#5547f5] px-2 py-1 font-semibold text-white"
                  : "px-1.5 py-1 font-medium text-ink-3"
              }
            >
              3. Profile
            </span>
            <span className="text-ink-3" aria-hidden="true">
              →
            </span>
            <span
              className={
                step === 3
                  ? "rounded-md bg-[#5547f5] px-2 py-1 font-semibold text-white"
                  : "px-1.5 py-1 font-medium text-ink-3"
              }
            >
              4. API Setup
            </span>
          </div>
        </div>

        {step === 0 ? (
          <div className="space-y-5 p-6">
            <div>
              <h1 className="text-lg font-semibold text-ink-1">
                Install Kivora
              </h1>
              <p className="mt-1 text-xs text-ink-3">
                Select installation and workspace folders. The{" "}
                <code className="font-mono">kivora</code> command is added to{" "}
                <code className="font-mono">PATH</code> automatically.
              </p>
            </div>

            <div
              aria-label="Installer packages"
              className="grid grid-cols-3 gap-2 text-xs"
            >
              <div className="rounded-xl border border-[#5547f5] bg-accent-soft/40 p-2.5">
                <div className="font-semibold text-ink-1">Windows Setup</div>
                <div className="mt-0.5 text-ink-2">Kivora-Setup.exe</div>
              </div>
              <div className="rounded-xl border border-[#5547f5] bg-accent-soft/40 p-2.5">
                <div className="font-semibold text-ink-1">CLI Package</div>
                <div className="mt-0.5 text-ink-2">Win · macOS · Linux</div>
              </div>
              <div className="rounded-xl border border-border bg-surface-2/60 p-2.5">
                <div className="flex items-center justify-between gap-1">
                  <span className="font-semibold text-ink-2">macOS App</span>
                  <span className="rounded bg-warn-soft px-1.5 py-0.5 text-[10px] font-semibold text-warn">
                    Coming soon
                  </span>
                </div>
                <div className="mt-0.5 text-ink-3">Native .dmg installer</div>
              </div>
            </div>

            <div className="space-y-4">
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <label
                    htmlFor="setup-install-dir"
                    className="text-xs font-medium text-ink-1"
                  >
                    Installation Folder
                  </label>
                  <div
                    role="group"
                    aria-label="Installation folder mode"
                    className="inline-flex rounded-lg border border-border bg-surface-2 p-0.5 text-xs"
                  >
                    <button
                      type="button"
                      onClick={() => {
                        setInstallMode("auto");
                        setCustomInstallDir(null);
                      }}
                      className={
                        installMode === "auto"
                          ? "rounded-md bg-[#5547f5] px-2.5 py-0.5 font-medium text-white"
                          : "rounded-md px-2.5 py-0.5 font-medium text-ink-2"
                      }
                    >
                      Auto
                    </button>
                    <button
                      type="button"
                      onClick={() => setInstallMode("custom")}
                      className={
                        installMode === "custom"
                          ? "rounded-md bg-[#5547f5] px-2.5 py-0.5 font-medium text-white"
                          : "rounded-md px-2.5 py-0.5 font-medium text-ink-2"
                      }
                    >
                      Select folder
                    </button>
                  </div>
                </div>
                <Input
                  id="setup-install-dir"
                  value={installDir}
                  readOnly={installMode === "auto"}
                  onChange={(event) => setCustomInstallDir(event.target.value)}
                  placeholder="~/Applications/Kivora"
                  className="font-mono text-xs"
                />
              </div>

              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <label
                    htmlFor="setup-workspace-dir"
                    className="text-xs font-medium text-ink-1"
                  >
                    Workspace Folder
                  </label>
                  <div
                    role="group"
                    aria-label="Workspace folder mode"
                    className="inline-flex rounded-lg border border-border bg-surface-2 p-0.5 text-xs"
                  >
                    <button
                      type="button"
                      onClick={() => {
                        setWorkspaceMode("auto");
                        setCustomWorkspaceDir(null);
                      }}
                      className={
                        workspaceMode === "auto"
                          ? "rounded-md bg-[#5547f5] px-2.5 py-0.5 font-medium text-white"
                          : "rounded-md px-2.5 py-0.5 font-medium text-ink-2"
                      }
                    >
                      Auto
                    </button>
                    <button
                      type="button"
                      onClick={() => setWorkspaceMode("custom")}
                      className={
                        workspaceMode === "custom"
                          ? "rounded-md bg-[#5547f5] px-2.5 py-0.5 font-medium text-white"
                          : "rounded-md px-2.5 py-0.5 font-medium text-ink-2"
                      }
                    >
                      Select folder
                    </button>
                  </div>
                </div>
                <Input
                  id="setup-workspace-dir"
                  value={workspaceDir}
                  readOnly={workspaceMode === "auto"}
                  onChange={(event) =>
                    setCustomWorkspaceDir(event.target.value)
                  }
                  placeholder="~/.kivora-data"
                  className="font-mono text-xs"
                />
              </div>
            </div>

            <div className="flex justify-end border-t border-border pt-4">
              <Button
                onClick={() => installMutation.mutate()}
                disabled={installMutation.isPending}
              >
                {installMutation.isPending ? <Spinner /> : null}
                Install
              </Button>
            </div>
          </div>
        ) : null}

        {step === 1 ? (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              signInMutation.mutate();
            }}
            className="space-y-5 p-6"
          >
            <div className="flex items-start justify-between gap-3">
              <div>
                <h1 className="text-lg font-semibold text-ink-1">
                  Sign in to Kivora
                </h1>
                <p className="mt-1 text-xs text-ink-3">
                  Sign in to unlock 7 days of free starter AI access with preset
                  free models.
                </p>
              </div>
              <Badge variant="accent">7-Day Free AI</Badge>
            </div>

            <div className="space-y-3.5">
              <Field label="Email" htmlFor="setup-login-email">
                <Input
                  id="setup-login-email"
                  type="email"
                  value={loginEmail}
                  onChange={(event) => setLoginEmail(event.target.value)}
                  placeholder="you@university.edu"
                  autoFocus
                  required
                />
              </Field>
              <Field label="Password" htmlFor="setup-login-password">
                <Input
                  id="setup-login-password"
                  type="password"
                  value={loginPassword}
                  onChange={(event) => setLoginPassword(event.target.value)}
                  placeholder="Enter your password"
                  required
                />
              </Field>
            </div>

            <div className="flex items-center justify-between border-t border-border pt-4">
              <Button
                type="button"
                variant="ghost"
                onClick={() => setStep(2)}
                disabled={signInMutation.isPending}
              >
                Skip for now
              </Button>
              <Button
                type="submit"
                disabled={signInMutation.isPending || !loginEmail.trim()}
              >
                {signInMutation.isPending ? <Spinner /> : null}
                Sign in
              </Button>
            </div>
          </form>
        ) : null}

        {step === 2 ? (
          <div className="space-y-5 p-6">
            <div>
              <h1 className="text-lg font-semibold text-ink-1">
                What should we call you?
              </h1>
              <p className="mt-1 text-xs text-ink-3">
                Enter your name to personalize your workspace.
              </p>
            </div>

            <Field label="Your Name" htmlFor="setup-profile-name">
              <Input
                id="setup-profile-name"
                value={profileName}
                onChange={(event) => setProfileNameDraft(event.target.value)}
                placeholder="Enter your name"
                maxLength={80}
                autoFocus
              />
            </Field>

            <div className="flex justify-end border-t border-border pt-4">
              <Button
                onClick={() => profileMutation.mutate()}
                disabled={profileMutation.isPending || !profileName.trim()}
              >
                {profileMutation.isPending ? <Spinner /> : null}
                Next
              </Button>
            </div>
          </div>
        ) : null}

        {step === 3 ? (
          <div className="space-y-4 p-6">
            <div>
              <h1 className="text-lg font-semibold text-ink-1">
                Setup AI Model
              </h1>
              <p className="mt-1 text-xs text-ink-3">
                Use your 7-day free starter models, or paste your personal API
                key to unlock paid models.
              </p>
            </div>

            <StarterTrialCard
              ai={cfg?.ai}
              onActivated={(res) => {
                setProviderDraft("openrouter");
                setModelDraft(res.ai.model || "openrouter/free");
              }}
            />

            <div className="space-y-3.5">
              <Field label="Provider" htmlFor="setup-ai-provider">
                <Select
                  id="setup-ai-provider"
                  value={provider}
                  onChange={(event) => selectProvider(event.target.value)}
                >
                  {availableProviders.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.label}
                    </option>
                  ))}
                </Select>
              </Field>

              {provider !== "ollama" ? (
                <Field label="API Key" htmlFor="setup-api-key">
                  <Input
                    id="setup-api-key"
                    type="password"
                    value={apiKey}
                    onChange={(event) => handleKeyChange(event.target.value)}
                    placeholder={
                      isStarterMode
                        ? "Using 7-day free starter key (paste your own key to upgrade)"
                        : "Paste your API key"
                    }
                    autoComplete="off"
                    maxLength={500}
                    className="font-mono text-xs"
                  />
                </Field>
              ) : null}

              {provider === "custom" ? (
                <Field label="API URL" htmlFor="setup-custom-url">
                  <Input
                    id="setup-custom-url"
                    value={customUrl}
                    onChange={(event) => setCustomUrlDraft(event.target.value)}
                    placeholder="https://your-server.example.com/v1"
                    maxLength={500}
                    className="font-mono text-xs"
                  />
                </Field>
              ) : null}

              <Field label="Model" htmlFor="setup-ai-model">
                <Select
                  id="setup-ai-model"
                  value={model}
                  onChange={(event) => setModelDraft(event.target.value)}
                >
                  {modelChoices.map((choice) => (
                    <option key={choice} value={choice}>
                      {choice}
                    </option>
                  ))}
                </Select>
              </Field>
            </div>

            <div className="flex items-center justify-end gap-2 border-t border-border pt-4">
              <Button
                variant="secondary"
                onClick={() => finishMutation.mutate(true)}
                disabled={finishMutation.isPending}
              >
                Set up later
              </Button>
              <Button
                onClick={() => finishMutation.mutate(false)}
                disabled={finishMutation.isPending}
              >
                {finishMutation.isPending ? <Spinner /> : null}
                Finish
              </Button>
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
}
