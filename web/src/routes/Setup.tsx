import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  FolderOpen,
  Loader2,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { toast } from "sonner";
import { StarterTrialCard } from "../components/StarterTrialCard";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Field, Input, Select } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";
import { api, FREE_STARTER_MODELS, type ConfigResponse } from "../lib/api";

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

const AUTH_POLL_MS = 2000;

function detectKeyProvider(key: string): string | null {
  const trimmed = key.trim();
  if (!trimmed) return null;
  if (trimmed.startsWith("sk-or-v1-")) return "openrouter";
  if (trimmed.startsWith("gsk_")) return "groq";
  if (trimmed.startsWith("sk-")) return "openai";
  return null;
}

/** True when this page is the system-browser side of a desktop sign-in. */
function isDesktopCallback(): boolean {
  return new URLSearchParams(window.location.search).get("desktop") === "1";
}

interface ClerkHandoff {
  clerk_user_id: string;
  clerk_user_email: string;
  clerk_session_token: string;
}

/** Read the sign-in handoff from the URL and strip it from history. */
function takeClerkHandoff(): ClerkHandoff | null {
  const params = new URLSearchParams(window.location.search);
  const uid = params.get("clerk_uid")?.trim();
  const email = params.get("clerk_email")?.trim();
  const token = params.get("clerk_token")?.trim();
  if (!uid || !email || !uid.startsWith("user_") || !email.includes("@")) {
    return null;
  }
  params.delete("clerk_uid");
  params.delete("clerk_email");
  params.delete("clerk_token");
  const cleanSearch = params.toString();
  window.history.replaceState(
    {},
    "",
    window.location.pathname + (cleanSearch ? `?${cleanSearch}` : ""),
  );
  return {
    clerk_user_id: uid,
    clerk_user_email: email,
    clerk_session_token: token ?? "",
  };
}

export default function SetupPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const configQuery = useQuery({ queryKey: ["config"], queryFn: api.config });
  const providersQuery = useQuery({
    queryKey: ["providers"],
    queryFn: api.providers,
  });

  const [step, setStep] = useState<0 | 1 | 2>(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("step") === "2") return 2;
    if (params.get("step") === "1" || params.has("clerk_uid")) return 1;
    return 0;
  });

  const [workspaceMode, setWorkspaceMode] = useState<"auto" | "custom">("auto");
  const [customWorkspaceDir, setCustomWorkspaceDir] = useState("");
  const [pickingFolder, setPickingFolder] = useState(false);
  const [profileNameDraft, setProfileNameDraft] = useState<string | null>(null);
  const [providerDraft, setProviderDraft] = useState<string | null>(null);
  const [customUrlDraft, setCustomUrlDraft] = useState<string | null>(null);
  const [modelDraft, setModelDraft] = useState<string | null>(null);
  const [apiKey, setApiKey] = useState("");
  const [signInError, setSignInError] = useState<string | null>(null);
  // Desktop sign-in happens in the system browser; this window waits.
  const [waitingForBrowser, setWaitingForBrowser] = useState(false);
  const [manualAuthUrl, setManualAuthUrl] = useState<string | null>(null);
  const [signedInInBrowser, setSignedInInBrowser] = useState(false);
  const handoffHandled = useRef(false);

  const cfg = configQuery.data;
  const defaultWorkspaceDir = cfg?.data_dir || "";
  const workspaceDir =
    workspaceMode === "custom" ? customWorkspaceDir : defaultWorkspaceDir;

  const profileName = profileNameDraft ?? cfg?.profile_name ?? "";
  const provider = providerDraft ?? cfg?.ai.provider ?? "openai";
  const customUrl =
    customUrlDraft ?? (cfg?.ai.provider === "custom" ? cfg.ai.base_url : "");
  const isStarterMode = Boolean(cfg?.ai.trial_active && !apiKey.trim());

  const savedModel = cfg?.ai.model ?? "";
  const baseModels = isStarterMode
    ? (cfg?.ai.free_models?.length ? cfg.ai.free_models : FREE_STARTER_MODELS)
    : (PROVIDER_MODELS[provider] ?? ["gpt-4.1-mini"]);
  const modelChoices =
    savedModel && !baseModels.includes(savedModel)
      ? [savedModel, ...baseModels]
      : baseModels;
  const model = modelDraft ?? savedModel ?? (modelChoices[0] ?? "gpt-4.1-mini");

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

  const activateMutation = useMutation({
    mutationFn: (payload: ClerkHandoff) =>
      api.activateStarterTrial({
        clerk_user_id: payload.clerk_user_id,
        clerk_user_email: payload.clerk_user_email,
        clerk_session_token: payload.clerk_session_token,
      }),
    onSuccess: (res) => {
      setSignInError(null);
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
      // The system-browser tab has nothing left to do: the Kivora window
      // polls and moves on by itself, so show a close-the-tab message.
      if (isDesktopCallback()) {
        setSignedInInBrowser(true);
        return;
      }
      toast.success("Signed in — 7-day free AI unlocked!");
      void continueAfterSignIn(res);
    },
    onError: (error: Error) => {
      setSignInError(error.message);
      toast.error("Sign in failed", { description: error.message });
    },
  });

  /**
   * Signing in is not the same as setting up. A first install continues to the
   * Profile step; a returning user already has a workspace and belongs on the
   * dashboard, not back at the start of the wizard.
   */
  async function continueAfterSignIn(res: ConfigResponse) {
    const named = Boolean(res.profile_name?.trim());
    if (res.onboarding_completed && named) {
      await queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      navigate("/", { replace: true });
      return;
    }
    setStep(1);
  }

  const signInMutation = useMutation({
    mutationFn: () => api.startSignIn(),
    onSuccess: (res) => {
      setSignInError(null);
      if (res.mode === "in_app") {
        // Browser mode: this tab can navigate; there is no embedded webview.
        window.location.href = res.url;
        return;
      }
      setWaitingForBrowser(true);
      setManualAuthUrl(res.browser_opened ? null : res.url);
    },
    onError: (error: Error) => {
      toast.error("Could not start sign-in", { description: error.message });
    },
  });

  // The system browser completes sign-in against this same server; notice the
  // activated trial and continue without reloading the window.
  useEffect(() => {
    if (!waitingForBrowser) return;
    let cancelled = false;
    const check = async () => {
      try {
        const latest = await queryClient.fetchQuery({
          queryKey: ["config"],
          queryFn: api.config,
          staleTime: 0,
        });
        if (cancelled || !latest.ai.trial_active) return;
        setWaitingForBrowser(false);
        setProviderDraft(latest.ai.provider);
        setModelDraft(latest.ai.model || "openrouter/free");
        if (!profileNameDraft && latest.ai.clerk_user_email) {
          const localPart = latest.ai.clerk_user_email.split("@")[0] || "";
          const formatted =
            localPart.charAt(0).toUpperCase() +
            localPart.slice(1).replace(/[._-]+/g, " ");
          if (formatted) setProfileNameDraft(formatted);
        }
        toast.success("Signed in — 7-day free AI unlocked!");
        void continueAfterSignIn(latest);
      } catch {
        // Keep waiting; the browser may still be open.
      }
    };
    void check();
    const timer = window.setInterval(() => void check(), AUTH_POLL_MS);
    return () => {
      cancelled = true;
      window.clearInterval(timer);
    };
    // continueAfterSignIn only reads refs and setters; it is stable enough
    // that re-subscribing on every render would restart the poll needlessly.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [waitingForBrowser, queryClient, profileNameDraft]);

  // On the browser side of a desktop sign-in there is nothing left to do; try
  // to close the tab (browsers may refuse) and show the message either way.
  useEffect(() => {
    if (!signedInInBrowser) return;
    const timer = window.setTimeout(() => window.close(), 800);
    return () => window.clearTimeout(timer);
  }, [signedInInBrowser]);

  async function copyAuthLink() {
    if (!manualAuthUrl) return;
    try {
      await navigator.clipboard.writeText(manualAuthUrl);
      toast.success("Sign-in link copied");
    } catch {
      toast.error("Could not copy the link — select it and copy manually");
    }
  }

  // Handle the redirect back from the hosted sign-in page.
  useEffect(() => {
    if (handoffHandled.current) return;
    handoffHandled.current = true;
    const handoff = takeClerkHandoff();
    if (!handoff) return;
    // A missing token is reported by the API with a readable message, which
    // the mutation's onError surfaces below.
    activateMutation.mutate(handoff);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const profileMutation = useMutation({
    mutationFn: async () => {
      const detectedTz =
        Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
      return api.updateConfig({
        profile_name: profileName.trim() || "Student",
        timezone: detectedTz,
      });
    },
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: ["config"] });
      setStep(2);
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

      await api.updateConfig({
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

      // The workspace move runs last so the finished config is carried with
      // it; Kivora switches the running session to the new folder.
      return api.setupInstall({
        install_mode: "auto",
        workspace_mode: workspaceMode,
        workspace_dir:
          workspaceMode === "custom" ? customWorkspaceDir.trim() : undefined,
      });
    },
    onSuccess: async (install) => {
      await queryClient.invalidateQueries({ queryKey: ["config"] });
      await queryClient.invalidateQueries({ queryKey: ["dashboard"] });
      if (install?.data_migrated) {
        toast.success("Workspace moved", {
          description: `Your notes and files now live in ${install.workspace_dir}`,
        });
      }
      navigate("/", { replace: true });
    },
    onError: (error: Error) => {
      toast.error("Could not complete setup", { description: error.message });
    },
  });

  async function browseForFolder() {
    setPickingFolder(true);
    try {
      const result = await api.pickFolder(
        customWorkspaceDir || defaultWorkspaceDir,
      );
      if (result.path) {
        setWorkspaceMode("custom");
        setCustomWorkspaceDir(result.path);
        return;
      }
      if (!result.supported) {
        toast.info("Pick a folder manually", {
          description:
            result.message ??
            "This environment has no folder picker. Type the full path instead.",
        });
      }
    } catch (error) {
      toast.error("Could not open the folder picker", {
        description: (error as Error).message,
      });
    } finally {
      setPickingFolder(false);
    }
  }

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

  const customDirMissing =
    workspaceMode === "custom" && !customWorkspaceDir.trim();

  if (signedInInBrowser) {
    return (
      <div className="flex min-h-[calc(100dvh-5rem)] items-center justify-center py-6">
        <div className="w-full max-w-md rounded-2xl border border-border bg-surface-1 p-6 text-center shadow-[var(--k-shadow)]">
          <div className="mx-auto mb-4 flex h-14 w-14 items-center justify-center rounded-full bg-emerald-500/15 text-emerald-500">
            <CheckCircle2 className="h-7 w-7" />
          </div>
          <h1 className="text-lg font-semibold text-ink-1">
            Signed in — return to Kivora
          </h1>
          <p className="mt-2 text-xs leading-relaxed text-ink-3">
            Your free starter AI is active. You can close this browser tab; the
            Kivora window continues automatically.
          </p>
        </div>
      </div>
    );
  }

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
            className="flex items-center gap-1.5 text-xs"
            aria-label="Setup progress"
          >
            <span
              className={
                step === 0
                  ? "rounded-md bg-[#5547f5] px-2.5 py-1 font-semibold text-white"
                  : "px-2 py-1 font-medium text-ink-3"
              }
            >
              1. Sign In
            </span>
            <span className="text-ink-3" aria-hidden="true">
              →
            </span>
            <span
              className={
                step === 1
                  ? "rounded-md bg-[#5547f5] px-2.5 py-1 font-semibold text-white"
                  : "px-2 py-1 font-medium text-ink-3"
              }
            >
              2. Profile
            </span>
            <span className="text-ink-3" aria-hidden="true">
              →
            </span>
            <span
              className={
                step === 2
                  ? "rounded-md bg-[#5547f5] px-2.5 py-1 font-semibold text-white"
                  : "px-2 py-1 font-medium text-ink-3"
              }
            >
              3. AI Setup
            </span>
          </div>
        </div>

        {step === 0 ? (
          <div className="space-y-6 p-6">
            <div className="flex items-start justify-between gap-3">
              <div>
                <h1 className="text-xl font-bold tracking-tight text-ink-1">
                  Sign in to Kivora
                </h1>
                <p className="mt-1 text-xs text-ink-3">
                  Verify your email to unlock 7 days of free starter AI models.
                </p>
              </div>
              <Badge variant="accent">7-Day Free AI</Badge>
            </div>

            {/* Trial Offer Card */}
            <div className="rounded-xl border border-border bg-surface-2/60 p-5 space-y-4">
              <div className="flex items-start gap-3">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#5547f5]/15 border border-[#5547f5]/30 text-[#5547f5]">
                  <Sparkles className="h-5 w-5" />
                </div>
                <div className="space-y-1">
                  <h2 className="text-sm font-semibold text-ink-1">
                    Free AI Study Assistant Included
                  </h2>
                  <p className="text-xs text-ink-3 leading-relaxed">
                    Kivora includes 7 days of free AI (Meta Llama 3.3 70B & Google
                    Gemini Flash) for lecture note breakdowns, assignment
                    planning, and study assistance.
                  </p>
                </div>
              </div>

              <div className="rounded-lg border border-border/60 bg-surface-1 p-3.5 space-y-2 text-xs">
                <div className="flex items-center gap-2 text-ink-2 font-medium">
                  <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
                  <span>7 days of free AI models via our secure proxy</span>
                </div>
                <div className="flex items-center gap-2 text-ink-2 font-medium">
                  <ShieldCheck className="h-4 w-4 text-emerald-500 shrink-0" />
                  <span>Real email verification via 6-digit code (no spam)</span>
                </div>
                <div className="flex items-center gap-2 text-ink-2 font-medium">
                  <CheckCircle2 className="h-4 w-4 text-emerald-500 shrink-0" />
                  <span>100% private: your documents stay on your machine</span>
                </div>
              </div>

              {signInError ? (
                <div className="flex items-start gap-2 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-600 dark:text-rose-300">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                  <div className="space-y-1">
                    <p className="font-medium">Sign in did not finish</p>
                    <p className="leading-relaxed">{signInError}</p>
                  </div>
                </div>
              ) : null}

              <div className="pt-1">
                {waitingForBrowser ? (
                  <div className="space-y-3 rounded-lg border border-[#5547f5]/30 bg-[#5547f5]/5 p-4 text-center">
                    <div className="flex items-center justify-center gap-2 text-xs font-medium text-ink-1">
                      <Loader2 className="h-4 w-4 animate-spin text-[#5547f5]" />
                      Waiting for your browser…
                    </div>
                    <p className="text-[11px] leading-relaxed text-ink-3">
                      Finish signing in with Google or your email in the browser
                      window that just opened. Kivora continues automatically.
                    </p>
                    {manualAuthUrl ? (
                      <div className="space-y-1.5 text-left">
                        <p className="text-[11px] font-medium text-ink-2">
                          No browser opened. Copy this link into one:
                        </p>
                        <code className="block break-all rounded-md bg-surface-1 px-2 py-1.5 text-[10px] text-ink-2">
                          {manualAuthUrl}
                        </code>
                        <Button
                          type="button"
                          variant="secondary"
                          size="sm"
                          onClick={() => void copyAuthLink()}
                        >
                          Copy link
                        </Button>
                      </div>
                    ) : null}
                    <div className="flex items-center justify-center gap-2">
                      <Button
                        type="button"
                        variant="secondary"
                        size="sm"
                        onClick={() => signInMutation.mutate()}
                        disabled={signInMutation.isPending}
                      >
                        Open sign-in again
                      </Button>
                      <Button
                        type="button"
                        variant="ghost"
                        size="sm"
                        onClick={() => setWaitingForBrowser(false)}
                      >
                        Cancel
                      </Button>
                    </div>
                  </div>
                ) : (
                  <Button
                    type="button"
                    className="w-full justify-center gap-2 py-3 text-sm font-semibold shadow-md shadow-[#5547f5]/25"
                    onClick={() => signInMutation.mutate()}
                    disabled={
                      signInMutation.isPending || activateMutation.isPending
                    }
                  >
                    {signInMutation.isPending || activateMutation.isPending ? (
                      <>
                        <Spinner />
                        Opening sign-in…
                      </>
                    ) : (
                      <>
                        Verify Email &amp; Sign In
                        <ArrowRight className="h-4 w-4" />
                      </>
                    )}
                  </Button>
                )}
              </div>
            </div>

            <div className="flex items-center justify-between border-t border-border pt-4 text-xs">
              <span className="text-ink-3">
                Want to use Kivora without AI, or bring your own API key later?
              </span>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => setStep(1)}
              >
                Continue without sign-in →
              </Button>
            </div>
          </div>
        ) : null}

        {step === 1 ? (
          <div className="space-y-5 p-6">
            <div>
              <h1 className="text-lg font-semibold text-ink-1">
                What should we call you?
              </h1>
              <p className="mt-1 text-xs text-ink-3">
                Personalize your workspace and choose where Kivora keeps your
                local data.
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
                    onClick={() => setWorkspaceMode("auto")}
                    className={
                      workspaceMode === "auto"
                        ? "rounded-md bg-[#5547f5] px-2.5 py-0.5 font-medium text-white"
                        : "rounded-md px-2.5 py-0.5 font-medium text-ink-2"
                    }
                  >
                    Default
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setWorkspaceMode("custom");
                      if (!customWorkspaceDir) {
                        setCustomWorkspaceDir(defaultWorkspaceDir);
                      }
                    }}
                    className={
                      workspaceMode === "custom"
                        ? "rounded-md bg-[#5547f5] px-2.5 py-0.5 font-medium text-white"
                        : "rounded-md px-2.5 py-0.5 font-medium text-ink-2"
                    }
                  >
                    Custom folder
                  </button>
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Input
                  id="setup-workspace-dir"
                  value={workspaceDir}
                  readOnly={workspaceMode === "auto"}
                  onChange={(event) => setCustomWorkspaceDir(event.target.value)}
                  placeholder="Choose a folder"
                  className="font-mono text-xs"
                  aria-describedby="setup-workspace-hint"
                />
                {workspaceMode === "custom" ? (
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    onClick={() => void browseForFolder()}
                    disabled={pickingFolder}
                    className="shrink-0 gap-1.5"
                  >
                    {pickingFolder ? (
                      <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    ) : (
                      <FolderOpen className="h-3.5 w-3.5" />
                    )}
                    Browse…
                  </Button>
                ) : null}
              </div>
              <p id="setup-workspace-hint" className="text-[11px] leading-4 text-ink-3">
                Kivora stores its database, notes, attachments and generated
                files in this folder. Changing it moves your existing data
                there.
              </p>
              {customDirMissing ? (
                <p className="text-[11px] font-medium text-rose-500">
                  Choose a folder before continuing.
                </p>
              ) : null}
            </div>

            <div className="flex justify-end border-t border-border pt-4">
              <Button
                onClick={() => profileMutation.mutate()}
                disabled={
                  profileMutation.isPending ||
                  !profileName.trim() ||
                  customDirMissing
                }
              >
                {profileMutation.isPending ? <Spinner /> : null}
                Next
              </Button>
            </div>
          </div>
        ) : null}

        {step === 2 ? (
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

            <div className="space-y-3 pt-2">
              <Field label="AI Provider" htmlFor="setup-provider">
                <Select
                  id="setup-provider"
                  value={provider}
                  disabled={isStarterMode}
                  onChange={(event) => selectProvider(event.target.value)}
                >
                  {availableProviders.map((item) => (
                    <option key={item.id} value={item.id}>
                      {item.label}
                    </option>
                  ))}
                </Select>
              </Field>

              {provider === "custom" ? (
                <Field
                  label="Custom Base URL"
                  htmlFor="setup-custom-url"
                  hint="OpenAI-compatible /v1 endpoint"
                >
                  <Input
                    id="setup-custom-url"
                    value={customUrl}
                    onChange={(event) => setCustomUrlDraft(event.target.value)}
                    placeholder="http://127.0.0.1:11434/v1"
                  />
                </Field>
              ) : null}

              <Field
                label={isStarterMode ? "Free Starter Model" : "Model"}
                htmlFor="setup-model"
                hint={
                  isStarterMode
                    ? "Choose from curated free models for your 7-day starter period."
                    : undefined
                }
              >
                <Select
                  id="setup-model"
                  value={model}
                  onChange={(event) => setModelDraft(event.target.value)}
                >
                  {modelChoices.map((item) => (
                    <option key={item} value={item}>
                      {item}
                    </option>
                  ))}
                </Select>
              </Field>

              <Field
                label="Personal API Key"
                htmlFor="setup-api-key"
                hint={
                  isStarterMode
                    ? "Optional. Adding a key unlocks paid models and bypasses rate limits."
                    : provider === "ollama"
                      ? "Ollama runs locally and does not require an API key."
                      : "Paste an OpenAI, OpenRouter, Groq, or Together key to unlock unlimited AI features."
                }
              >
                <Input
                  id="setup-api-key"
                  type="password"
                  value={apiKey}
                  onChange={(event) => handleKeyChange(event.target.value)}
                  placeholder={
                    isStarterMode
                      ? "Optional personal API key (sk-...)"
                      : provider === "ollama"
                        ? "Not required for Ollama"
                        : "sk-..."
                  }
                  autoComplete="off"
                  disabled={provider === "ollama"}
                />
              </Field>
            </div>

            <div className="flex items-center justify-between border-t border-border pt-4">
              <Button
                variant="ghost"
                onClick={() => finishMutation.mutate(true)}
                disabled={finishMutation.isPending}
              >
                Skip AI Setup
              </Button>
              <Button
                onClick={() => finishMutation.mutate(false)}
                disabled={finishMutation.isPending}
              >
                {finishMutation.isPending ? <Spinner /> : null}
                Launch Kivora
              </Button>
            </div>
          </div>
        ) : null}
      </div>
    </div>
  );
}
