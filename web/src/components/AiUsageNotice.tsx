import { useState } from "react";
import { CircleAlert, X } from "lucide-react";
import type { AIConfig } from "../lib/api";

const DISMISSED_KEY = "kivora:usage-notice-dismissed";

function readDismissed(): string {
  try {
    return localStorage.getItem(DISMISSED_KEY) ?? "";
  } catch {
    return "";
  }
}

/**
 * A cost heads-up for a personal API key.
 *
 * Kivora never blocks work on a user's own key — it only says how much has
 * gone to their provider today. The dismissal is remembered per day so it
 * does not nag, and a new day starts fresh.
 */
export function AiUsageNotice({ ai }: { ai?: AIConfig }) {
  // Read once: the stored value is a date, so a new day shows the notice
  // again without listening for anything.
  const [dismissed, setDismissed] = useState(readDismissed);

  const notice = ai?.usage_notice;
  if (!notice) return null;

  const today = new Date().toISOString().slice(0, 10);
  if (dismissed === today) return null;

  function dismiss() {
    setDismissed(today);
    try {
      localStorage.setItem(DISMISSED_KEY, today);
    } catch {
      // Ignored: the notice is informational.
    }
  }

  return (
    <div
      role="status"
      className="flex items-start gap-2.5 rounded-xl border border-warn/30 bg-warn-soft/40 px-3.5 py-2.5 text-xs text-ink-2"
    >
      <CircleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warn" />
      <p className="min-w-0 flex-1 leading-5">
        {notice}{" "}
        <span className="text-ink-3">
          No limit is applied to your own key — this is only a warning.
        </span>
      </p>
      <button
        type="button"
        onClick={dismiss}
        aria-label="Dismiss usage notice"
        className="rounded-md p-1 text-ink-3 transition-colors hover:bg-surface-2 hover:text-ink-1"
      >
        <X className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}
