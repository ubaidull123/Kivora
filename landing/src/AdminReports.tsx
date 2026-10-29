import { useCallback, useEffect, useState } from "react";
import { useSession, useUser, SignIn, ClerkLoaded } from "@clerk/clerk-react";
import { CheckCircle2, ExternalLink, Loader2, RefreshCw, XCircle } from "lucide-react";

interface Report {
  number: number;
  title: string;
  body: string;
  created_at: string;
  html_url: string;
  labels: string[];
  comments: number;
}

function reporterOf(body: string): string {
  const match = body.match(/Reported by:\s*(.+)/i);
  return match ? match[1].trim() : "Unknown";
}

/**
 * The review queue for in-app reports.
 *
 * Reports are ordinary GitHub issues carrying the `report` label, so this page
 * is a convenience over the repository rather than a second source of truth.
 * Approving removes the label (it becomes a normal issue); dismissing closes
 * it. Only admins listed in KIVORA_ADMIN_EMAILS can open it.
 */
export function AdminReports() {
  const { isLoaded, isSignedIn } = useUser();
  const { session } = useSession();
  const [reports, setReports] = useState<Report[] | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<number | null>(null);
  const [duplicateOf, setDuplicateOf] = useState<Record<number, string>>({});

  const load = useCallback(async () => {
    const token = await session?.getToken();
    if (!token) return;
    setError("");
    try {
      const response = await fetch("/api/admin/reports", {
        headers: { Authorization: `Bearer ${token}` },
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        setError(data.message ?? "Could not load the report queue.");
        setReports([]);
        return;
      }
      setReports(data.reports ?? []);
    } catch {
      setError("Could not reach the server.");
      setReports([]);
    }
  }, [session]);

  useEffect(() => {
    if (isSignedIn) void load();
  }, [isSignedIn, load]);

  async function act(number: number, action: "approve" | "dismiss" | "duplicate") {
    const token = await session?.getToken();
    if (!token) return;
    setBusy(number);
    setError("");
    try {
      const response = await fetch("/api/admin/reports", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          number,
          action,
          duplicate_of: Number(duplicateOf[number]) || undefined,
        }),
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        setError(data.message ?? "That action did not work.");
        return;
      }
      setReports((current) => (current ?? []).filter((item) => item.number !== number));
    } catch {
      setError("Could not reach the server.");
    } finally {
      setBusy(null);
    }
  }

  if (!isLoaded) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#070512] text-sm text-[#8D87B8]">
        <Loader2 className="mr-2 h-4 w-4 animate-spin" /> Loading…
      </div>
    );
  }

  if (!isSignedIn) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#070512] p-6">
        <div className="w-full max-w-sm">
          <h1 className="mb-4 text-center text-lg font-semibold text-white">
            Admin sign-in
          </h1>
          <ClerkLoaded>
            <SignIn routing="hash" fallbackRedirectUrl="/admin" />
          </ClerkLoaded>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-[#070512] p-6 text-slate-200">
      <div className="mx-auto max-w-3xl">
        <div className="mb-6 flex items-center justify-between">
          <div>
            <h1 className="text-xl font-semibold text-white">Report queue</h1>
            <p className="text-xs text-[#8D87B8]">
              Reports from Kivora's in-app support form. Approve to keep one as
              an issue, dismiss to close it.
            </p>
          </div>
          <button
            type="button"
            onClick={() => void load()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-[#2E275E] px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-[#8B7FF8]"
          >
            <RefreshCw className="h-3.5 w-3.5" /> Refresh
          </button>
        </div>

        {error ? (
          <p className="mb-4 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
            {error}
          </p>
        ) : null}

        {reports === null ? (
          <p className="text-xs text-[#8D87B8]">Loading reports…</p>
        ) : reports.length === 0 ? (
          <p className="rounded-xl border border-[#201D38] bg-[#120F24] p-6 text-center text-xs text-[#8D87B8]">
            Nothing waiting. New reports appear here.
          </p>
        ) : (
          <ul className="space-y-3">
            {reports.map((report) => (
              <li
                key={report.number}
                className="rounded-xl border border-[#201D38] bg-[#120F24] p-4"
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <a
                      href={report.html_url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-sm font-semibold text-white hover:underline"
                    >
                      #{report.number} {report.title.replace(/^\[(App bug|Suggestion)\]\s*/, "")}
                      <ExternalLink className="ml-1 inline h-3 w-3" />
                    </a>
                    <p className="mt-1 text-[11px] text-[#8D87B8]">
                      {reporterOf(report.body)} · {new Date(report.created_at).toLocaleString()}
                      {report.comments > 0 ? ` · ${report.comments} comment(s)` : ""}
                    </p>
                  </div>
                  <div className="flex shrink-0 gap-1.5">
                    {report.labels
                      .filter((label) => label !== "report")
                      .map((label) => (
                        <span
                          key={label}
                          className="rounded bg-[#201D38] px-1.5 py-0.5 text-[10px] text-[#8D87B8]"
                        >
                          {label}
                        </span>
                      ))}
                  </div>
                </div>

                <p className="mt-2 line-clamp-4 whitespace-pre-wrap text-xs leading-5 text-slate-300">
                  {report.body.split("## App context")[0].replace(/^## (What happened|Suggestion)\s*/i, "")}
                </p>

                <div className="mt-3 flex flex-wrap items-center gap-2">
                  <button
                    type="button"
                    disabled={busy === report.number}
                    onClick={() => void act(report.number, "approve")}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500/15 px-3 py-1.5 text-[11px] font-semibold text-emerald-400 hover:bg-emerald-500/25 disabled:opacity-50"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" /> Keep as issue
                  </button>
                  <button
                    type="button"
                    disabled={busy === report.number}
                    onClick={() => void act(report.number, "dismiss")}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-[#201D38] px-3 py-1.5 text-[11px] font-semibold text-slate-300 hover:bg-[#2A2547] disabled:opacity-50"
                  >
                    <XCircle className="h-3.5 w-3.5" /> Dismiss
                  </button>
                  <span className="inline-flex items-center gap-1">
                    <input
                      value={duplicateOf[report.number] ?? ""}
                      onChange={(event) =>
                        setDuplicateOf((current) => ({
                          ...current,
                          [report.number]: event.target.value,
                        }))
                      }
                      inputMode="numeric"
                      placeholder="#"
                      aria-label={`Issue number that ${report.number} duplicates`}
                      className="h-8 w-16 rounded-lg border border-[#201D38] bg-[#0A0817] px-2 text-[11px] text-white outline-none focus:border-[#5547F5]"
                    />
                    <button
                      type="button"
                      disabled={busy === report.number || !duplicateOf[report.number]}
                      onClick={() => void act(report.number, "duplicate")}
                      className="rounded-lg bg-[#201D38] px-2.5 py-1.5 text-[11px] font-semibold text-slate-300 hover:bg-[#2A2547] disabled:opacity-50"
                    >
                      Duplicate
                    </button>
                  </span>
                  {busy === report.number ? (
                    <Loader2 className="h-3.5 w-3.5 animate-spin text-[#8B7FF8]" />
                  ) : null}
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  );
}
