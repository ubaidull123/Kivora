import { useEffect, useRef, useState, type FormEvent } from "react";
import { ExternalLink } from "lucide-react";
import {
  githubIssueDraftUrl,
  submitSupportReport,
  type SupportReportKind,
  type SupportReportResult,
} from "../lib/supportReport";
import { Button } from "./ui/Button";

interface TurnstileApi {
  render: (
    element: HTMLElement,
    options: {
      sitekey: string;
      action: string;
      callback: (token: string) => void;
      "expired-callback": () => void;
      "error-callback": () => void;
    },
  ) => string;
  remove: (widgetId: string) => void;
}

declare global {
  interface Window {
    turnstile?: TurnstileApi;
  }
}

export function SupportReportDialog({
  page,
  errorType,
  initialKind,
  onClose,
}: {
  page: string;
  errorType: string;
  initialKind?: SupportReportKind;
  onClose: () => void;
}) {
  const challengeRef = useRef<HTMLDivElement>(null);
  const defaultKind: SupportReportKind =
    initialKind ??
    (errorType === "Suggestion"
      ? "suggestion"
      : errorType === "UserReport"
        ? "issue"
        : "crash");

  const [kind, setKind] = useState<SupportReportKind>(defaultKind);
  const [captchaToken, setCaptchaToken] = useState("");
  const [title, setTitle] = useState(
    defaultKind === "crash" ? "Kivora stopped working" : "",
  );
  const [description, setDescription] = useState("");
  const [error, setError] = useState("");
  const [result, setResult] = useState<SupportReportResult | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const apiUrl = import.meta.env.VITE_SUPPORT_API_URL?.trim();
  const siteKey = import.meta.env.VITE_TURNSTILE_SITE_KEY?.trim();
  const remoteConfigured = Boolean(apiUrl && siteKey);

  useEffect(() => {
    if (!remoteConfigured || !challengeRef.current || !siteKey) return;
    let widgetId: string | undefined;
    const render = () => {
      if (!window.turnstile || !challengeRef.current || widgetId) return;
      widgetId = window.turnstile.render(challengeRef.current, {
        sitekey: siteKey,
        action: "report_issue",
        callback: setCaptchaToken,
        "expired-callback": () => setCaptchaToken(""),
        "error-callback": () => {
          setCaptchaToken("");
          setError("The security check could not load. Please try again.");
        },
      });
    };

    let script = document.querySelector<HTMLScriptElement>("#kivora-turnstile");
    if (!script) {
      script = document.createElement("script");
      script.id = "kivora-turnstile";
      script.src =
        "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
      script.async = true;
      script.defer = true;
      document.head.append(script);
    }
    script.addEventListener("load", render);
    render();
    return () => {
      script?.removeEventListener("load", render);
      if (widgetId) window.turnstile?.remove(widgetId);
    };
  }, [remoteConfigured, siteKey]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const res = await submitSupportReport({
        kind,
        title: title.trim(),
        description: description.trim(),
        page,
        errorType:
          kind === "suggestion"
            ? "Suggestion"
            : kind === "issue"
              ? "UserReport"
              : errorType,
        captchaToken,
      });
      setResult(res);
    } catch (cause) {
      setError(
        cause instanceof Error
          ? cause.message
          : "The report could not be submitted.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-ink-1/45 p-4 backdrop-blur-sm">
      <section
        role="dialog"
        aria-modal="true"
        aria-labelledby="support-report-title"
        className="w-full max-w-lg rounded-3xl border border-border bg-surface-1 p-6 text-ink-1 shadow-[var(--k-shadow)]"
      >
        {result ? (
          <>
            <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-2xl bg-success-soft text-success">
              ✓
            </div>
            <h2
              id="support-report-title"
              className="font-display text-xl font-semibold"
            >
              {kind === "suggestion" ? "Suggestion recorded" : "Report saved"}
            </h2>
            <p className="mt-2 text-sm leading-6 text-ink-2">
              {result.mode === "remote"
                ? `Thanks for helping improve Kivora. Issue #${result.issueNumber} was created on the project support board.`
                : `Saved on this device (#${result.issueNumber}). Remote reporting is not configured in this build, so nothing was sent yet — open a GitHub issue below to reach the project.`}
            </p>
            {result.mode === "local" ? (
              <a
                href={githubIssueDraftUrl({
                  kind,
                  title: title.trim(),
                  description: description.trim(),
                  page,
                  errorType:
                    kind === "suggestion"
                      ? "Suggestion"
                      : kind === "issue"
                        ? "UserReport"
                        : errorType,
                })}
                target="_blank"
                rel="noreferrer"
                className="mt-4 inline-flex items-center gap-1.5 rounded-lg bg-accent px-3 py-2 text-xs font-semibold text-white hover:bg-accent-hover"
              >
                Open a GitHub issue
                <ExternalLink className="h-3.5 w-3.5" />
              </a>
            ) : null}
            <div className="mt-6 flex justify-end">
              <Button onClick={onClose}>Done</Button>
            </div>
          </>
        ) : (
          <>
            <div className="flex items-start justify-between gap-3">
              <div>
                <h2
                  id="support-report-title"
                  className="font-display text-xl font-semibold"
                >
                  {kind === "suggestion"
                    ? "Send a suggestion"
                    : kind === "crash"
                      ? "Report this app problem"
                      : "Report an issue"}
                </h2>
                <p className="mt-1 text-sm leading-6 text-ink-2">
                  {kind === "suggestion"
                    ? "Share a feature idea or workflow improvement for Kivora."
                    : "Tell us what went wrong so we can fix it."}
                </p>
              </div>
              {defaultKind !== "crash" ? (
                <div
                  role="group"
                  aria-label="Report type"
                  className="inline-flex shrink-0 rounded-xl border border-border bg-surface-2 p-0.5 text-xs"
                >
                  <button
                    type="button"
                    onClick={() => setKind("issue")}
                    className={
                      kind === "issue"
                        ? "rounded-lg bg-[#5547f5] px-2.5 py-1 font-semibold text-white"
                        : "rounded-lg px-2.5 py-1 font-medium text-ink-2"
                    }
                  >
                    Issue
                  </button>
                  <button
                    type="button"
                    onClick={() => setKind("suggestion")}
                    className={
                      kind === "suggestion"
                        ? "rounded-lg bg-[#5547f5] px-2.5 py-1 font-semibold text-white"
                        : "rounded-lg px-2.5 py-1 font-medium text-ink-2"
                    }
                  >
                    Suggestion
                  </button>
                </div>
              ) : null}
            </div>

            <form className="mt-5 space-y-4" onSubmit={submit}>
              <label className="block space-y-1.5 text-xs font-medium text-ink-2">
                Short summary
                <input
                  required
                  minLength={4}
                  maxLength={120}
                  value={title}
                  onChange={(event) => setTitle(event.target.value)}
                  placeholder={
                    kind === "suggestion"
                      ? "e.g. Add keyboard shortcut for flashcards"
                      : "e.g. Quiz button did not open"
                  }
                  className="h-10 w-full rounded-xl border border-border bg-paper px-3 text-sm text-ink-1 outline-none focus:border-accent focus:ring-2 focus:ring-accent/20"
                />
              </label>
              <label className="block space-y-1.5 text-xs font-medium text-ink-2">
                {kind === "suggestion"
                  ? "How should it work?"
                  : "What were you doing when it happened?"}
                <textarea
                  required
                  minLength={8}
                  maxLength={3000}
                  value={description}
                  onChange={(event) => setDescription(event.target.value)}
                  placeholder={
                    kind === "suggestion"
                      ? "Describe the improvement or feature you'd like to see…"
                      : "Describe what happened and how to reproduce it…"
                  }
                  rows={4}
                  className="w-full resize-y rounded-xl border border-border bg-paper px-3 py-2 text-sm leading-5 text-ink-1 outline-none focus:border-accent focus:ring-2 focus:ring-accent/20"
                />
              </label>
              {remoteConfigured ? (
                <div ref={challengeRef} aria-label="Security check" />
              ) : null}
              {error ? (
                <p
                  role="alert"
                  className="rounded-xl bg-danger-soft px-3 py-2 text-xs leading-5 text-danger"
                >
                  {error}
                </p>
              ) : null}
              <p className="text-[11px] leading-5 text-ink-3">
                Only your summary, description, page, and time are included.
                Course files, chat content, and API keys are never attached.
              </p>
              <div className="flex justify-end gap-2 pt-1">
                <Button variant="secondary" onClick={onClose}>
                  Cancel
                </Button>
                <Button
                  type="submit"
                  disabled={
                    submitting ||
                    (remoteConfigured && !captchaToken) ||
                    title.trim().length < 4 ||
                    description.trim().length < 8
                  }
                >
                  {submitting
                    ? "Sending…"
                    : kind === "suggestion"
                      ? "Send suggestion"
                      : "Submit report"}
                </Button>
              </div>
            </form>
          </>
        )}
      </section>
    </div>
  );
}
