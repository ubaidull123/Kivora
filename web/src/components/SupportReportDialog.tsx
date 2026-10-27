import { useEffect, useRef, useState, type FormEvent } from "react";
import { submitSupportReport } from "../lib/supportReport";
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
  onClose,
}: {
  page: string;
  errorType: string;
  onClose: () => void;
}) {
  const challengeRef = useRef<HTMLDivElement>(null);
  const [captchaToken, setCaptchaToken] = useState("");
  const [title, setTitle] = useState("Kivora stopped working");
  const [description, setDescription] = useState("");
  const [error, setError] = useState("");
  const [issueNumber, setIssueNumber] = useState<number | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const apiUrl = import.meta.env.VITE_SUPPORT_API_URL?.trim();
  const siteKey = import.meta.env.VITE_TURNSTILE_SITE_KEY?.trim();

  useEffect(() => {
    if (!siteKey || !apiUrl || !challengeRef.current) return;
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
      script.src = "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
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
  }, [apiUrl, siteKey]);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const result = await submitSupportReport({
        title: title.trim(),
        description: description.trim(),
        page,
        errorType,
        captchaToken,
      });
      setIssueNumber(result.issueNumber);
    } catch (cause) {
      setError(cause instanceof Error ? cause.message : "The issue could not be created.");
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
        {issueNumber ? (
          <>
            <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-2xl bg-success-soft text-success">✓</div>
            <h2 id="support-report-title" className="font-display text-xl font-semibold">Report sent</h2>
            <p className="mt-2 text-sm leading-6 text-ink-2">Thanks for helping improve Kivora. Issue #{issueNumber} was created on the project support board.</p>
            <div className="mt-6 flex justify-end"><Button onClick={onClose}>Done</Button></div>
          </>
        ) : (
          <>
            <h2 id="support-report-title" className="font-display text-xl font-semibold">Report this app problem</h2>
            <p className="mt-1 text-sm leading-6 text-ink-2">This sends a functional app failure to Kivora support. API/provider errors and invalid user input are not reported here.</p>
            <form className="mt-5 space-y-4" onSubmit={submit}>
              <label className="block space-y-1.5 text-xs font-medium text-ink-2">
                Short summary
                <input
                  required
                  minLength={4}
                  maxLength={120}
                  value={title}
                  onChange={(event) => setTitle(event.target.value)}
                  className="h-10 w-full rounded-xl border border-border bg-paper px-3 text-sm text-ink-1 outline-none focus:border-accent focus:ring-2 focus:ring-accent/20"
                />
              </label>
              <label className="block space-y-1.5 text-xs font-medium text-ink-2">
                What were you doing when it happened?
                <textarea
                  required
                  minLength={8}
                  maxLength={3000}
                  value={description}
                  onChange={(event) => setDescription(event.target.value)}
                  rows={4}
                  className="w-full resize-y rounded-xl border border-border bg-paper px-3 py-2 text-sm leading-5 text-ink-1 outline-none focus:border-accent focus:ring-2 focus:ring-accent/20"
                />
              </label>
              <div ref={challengeRef} aria-label="Security check" />
              {!apiUrl || !siteKey ? (
                <p className="rounded-xl bg-warn-soft px-3 py-2 text-xs leading-5 text-warn">
                  Remote reporting is not configured for this build yet.
                </p>
              ) : null}
              {error ? <p role="alert" className="rounded-xl bg-danger-soft px-3 py-2 text-xs leading-5 text-danger">{error}</p> : null}
              <p className="text-[11px] leading-5 text-ink-3">Only your summary, description, page, app error type, and time are sent. Course files, chat content, API keys, and personal account details are not attached.</p>
              <div className="flex justify-end gap-2 pt-1">
                <Button variant="secondary" onClick={onClose}>Cancel</Button>
                <Button type="submit" disabled={
                  submitting || !apiUrl || !siteKey || !captchaToken ||
                  title.trim().length < 4 || description.trim().length < 8
                }>
                  {submitting ? "Sending…" : "Submit report"}
                </Button>
              </div>
            </form>
          </>
        )}
      </section>
    </div>
  );
}
