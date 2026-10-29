import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, Download, Sparkles, X } from "lucide-react";
import { useState } from "react";
import { api } from "../lib/api";

const DISMISSED_KEY = "kivora:update-dismissed";

function readDismissed(): string {
  try {
    return localStorage.getItem(DISMISSED_KEY) ?? "";
  } catch {
    return "";
  }
}

/**
 * A quiet notice on Home when a newer release exists.
 *
 * Dismissal is remembered per version, so ignoring one release does not hide
 * the next one. The check is deliberately last in line: it waits for the
 * dashboard to settle and fails silently, because an offline machine must
 * never see an error about a feature it did not ask for.
 */
export function UpdateNotice() {
  // Dismissal is read once; a later release has a different version string, so
  // it shows again without needing to re-read storage.
  const [dismissed, setDismissed] = useState(readDismissed);

  const { data } = useQuery({
    queryKey: ["update-check"],
    queryFn: api.checkForUpdates,
    staleTime: 60 * 60 * 1000,
    refetchOnWindowFocus: false,
    retry: 0,
  });

  if (!data?.update_available) return null;
  if (dismissed === data.latest_version) return null;

  function dismiss() {
    const version = data?.latest_version ?? "";
    setDismissed(version);
    try {
      localStorage.setItem(DISMISSED_KEY, version);
    } catch {
      // Without storage the notice simply returns next launch.
    }
  }

  const selfUpdate = Boolean(data.self_update_supported);
  const href = selfUpdate ? "/help" : (data.release_url ?? "/help");

  return (
    <section
      aria-label="Update available"
      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-[#5547f5]/25 bg-[#5547f5]/8 px-4 py-3"
    >
      <div className="flex min-w-0 items-center gap-2.5">
        <Sparkles className="h-4 w-4 shrink-0 text-[#5547f5]" />
        <p className="text-[12.5px] leading-5 text-ink-2">
          <span className="font-semibold text-ink-1">
            Kivora v{data.latest_version} is available
          </span>{" "}
          — you have v{data.current_version}.{" "}
          {selfUpdate
            ? "Update from Help & support."
            : "Download it from the releases page."}
        </p>
      </div>

      <div className="flex items-center gap-1.5">
        <a
          href={href}
          className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-[#5547f5] px-3 text-[11.5px] font-semibold text-white transition-opacity hover:opacity-90"
        >
          {selfUpdate ? (
            <ArrowUpRight className="h-3.5 w-3.5" />
          ) : (
            <Download className="h-3.5 w-3.5" />
          )}
          {selfUpdate ? "Update Kivora" : "Download"}
        </a>
        <button
          type="button"
          onClick={dismiss}
          aria-label="Dismiss update notice"
          className="inline-flex h-8 w-8 items-center justify-center rounded-lg text-ink-3 transition-colors hover:bg-surface-2 hover:text-ink-1"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>
    </section>
  );
}
