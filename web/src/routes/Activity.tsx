import { useQuery } from "@tanstack/react-query";
import { Activity, ArrowDownToLine, FileText } from "lucide-react";
import { useState } from "react";
import { PageHeader } from "../components/PageHeader";
import { Pagination } from "../components/Pagination";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardContent } from "../components/ui/Card";
import { Select } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";
import { api } from "../lib/api";
import { cn, formatBytes, formatRelative } from "../lib/utils";

const STATUS_VARIANT: Record<
  string,
  "success" | "warn" | "danger" | "neutral" | "accent"
> = {
  ok: "success",
  fallback: "warn",
  error: "danger",
  rate_limited: "warn",
  running: "accent",
};

type Tab = "runs" | "files";

export default function ActivityPage() {
  const [tab, setTab] = useState<Tab>("runs");
  const [runsPage, setRunsPage] = useState(1);
  const [filesPage, setFilesPage] = useState(1);
  const [agentFilter, setAgentFilter] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [rangeDays, setRangeDays] = useState("");
  const audit = useQuery({
    queryKey: [
      "audit",
      {
        agent_type: agentFilter,
        status: statusFilter,
        days: rangeDays,
      },
    ],
    queryFn: () =>
      api.audit(500, {
        agent_type: agentFilter || undefined,
        status: statusFilter || undefined,
        days: rangeDays ? Number(rangeDays) : undefined,
      }),
  });
  const runs = audit.data?.runs ?? [];
  const files = audit.data?.artifacts ?? [];
  const visibleRuns = runs.slice((runsPage - 1) * 20, runsPage * 20);
  const visibleFiles = files.slice((filesPage - 1) * 10, filesPage * 10);
  const hasFilters = Boolean(agentFilter || statusFilter || rangeDays);

  function resetPages() {
    setRunsPage(1);
    setFilesPage(1);
  }

  function clearFilters() {
    setAgentFilter("");
    setStatusFilter("");
    setRangeDays("");
    resetPages();
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Activity"
        title="A local audit trail"
        description="Agent runs store a hash of the redacted prompt, never the prompt body. Files are listed here too."
      />

      <div className="flex flex-wrap items-center gap-2">
        <Select
          aria-label="Filter by agent"
          value={agentFilter}
          onChange={(event) => {
            setAgentFilter(event.target.value);
            resetPages();
          }}
          disabled={tab === "files"}
          className="w-auto min-w-36"
        >
          <option value="">All agents</option>
          <option value="summarize">Summarize</option>
          <option value="breakdown">Break down</option>
          <option value="create">Create file</option>
        </Select>
        <Select
          aria-label="Filter by run status"
          value={statusFilter}
          onChange={(event) => {
            setStatusFilter(event.target.value);
            resetPages();
          }}
          disabled={tab === "files"}
          className="w-auto min-w-36"
        >
          <option value="">All statuses</option>
          <option value="ok">OK</option>
          <option value="fallback">Fallback</option>
          <option value="error">Error</option>
          <option value="rate_limited">Rate limited</option>
          <option value="running">Running</option>
        </Select>
        <Select
          aria-label="Filter by date range"
          value={rangeDays}
          onChange={(event) => {
            setRangeDays(event.target.value);
            resetPages();
          }}
          className="w-auto min-w-36"
        >
          <option value="">Any time</option>
          <option value="7">Last 7 days</option>
          <option value="30">Last 30 days</option>
          <option value="90">Last 90 days</option>
        </Select>
        {hasFilters ? (
          <Button variant="ghost" size="sm" onClick={clearFilters}>
            Clear filters
          </Button>
        ) : null}
      </div>

      <div className="flex gap-1 border-b border-border">
        {(
          [
            { id: "runs" as const, label: "Agent runs", icon: Activity },
            { id: "files" as const, label: "Files", icon: FileText },
          ] as const
        ).map((item) => {
          const Icon = item.icon;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => setTab(item.id)}
              aria-pressed={tab === item.id}
              className={cn(
                "-mb-px inline-flex items-center gap-1.5 border-b-2 px-3 py-2 text-[13px] font-medium transition-colors",
                tab === item.id
                  ? "border-accent text-accent"
                  : "border-transparent text-ink-3 hover:text-ink-1",
              )}
            >
              <Icon className="h-3.5 w-3.5" />
              {item.label}
            </button>
          );
        })}
      </div>

      {audit.isError ? (
        <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
          {audit.error.message}
        </p>
      ) : null}

      <Card>
        <CardContent className="space-y-3 pt-4">
          {audit.isPending ? (
            <div className="flex items-center gap-2 py-6 text-sm text-ink-3">
              <Spinner /> Loading activity…
            </div>
          ) : tab === "runs" ? (
            runs.length ? (
              <>
                <ul className="divide-y divide-border">
                  {visibleRuns.map((run) => (
                    <li key={run.id} className="py-3">
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-[13px] font-medium capitalize text-ink-1">
                          {run.agent_type}
                        </p>
                        <Badge variant={STATUS_VARIANT[run.status] ?? "neutral"}>
                          {run.status.replace("_", " ")}
                        </Badge>
                        {run.input_title ? (
                          <span className="truncate text-xs text-ink-3">
                            {run.input_title}
                          </span>
                        ) : null}
                      </div>
                      <p className="mt-1 text-xs text-ink-3">
                        {formatRelative(run.started_at)} ·{" "}
                        {run.provider ?? "local"} / {run.model ?? "no model"} ·{" "}
                        {run.input_tokens + run.output_tokens} tokens
                      </p>
                      <details className="mt-1.5 text-xs text-ink-3">
                        <summary className="cursor-pointer select-none hover:text-ink-2">
                          Details
                        </summary>
                        <dl className="mt-1.5 grid gap-1 rounded-md bg-surface-2/60 px-2.5 py-2 sm:grid-cols-2">
                          <div>
                            <dt className="inline text-ink-3">Run ID: </dt>
                            <dd className="inline font-mono text-[11px] text-ink-2">
                              {run.id}
                            </dd>
                          </div>
                          <div>
                            <dt className="inline text-ink-3">Duration: </dt>
                            <dd className="inline text-ink-2">
                              {run.duration_ms} ms
                            </dd>
                          </div>
                          <div>
                            <dt className="inline text-ink-3">Input: </dt>
                            <dd className="inline text-ink-2">
                              {run.input_ref_type ?? "none"} /{" "}
                              {run.input_ref_id ?? "none"}
                            </dd>
                          </div>
                          <div>
                            <dt className="inline text-ink-3">Outcome: </dt>
                            <dd className="inline text-ink-2">
                              {run.error_code ?? "completed"}
                            </dd>
                          </div>
                        </dl>
                      </details>
                    </li>
                  ))}
                </ul>
                <Pagination
                  page={runsPage}
                  pageSize={20}
                  total={runs.length}
                  onPageChange={setRunsPage}
                  label="runs"
                />
              </>
            ) : hasFilters ? (
              <div className="py-6">
                <p className="text-sm text-ink-3">
                  No agent runs match these filters.
                </p>
                <Button
                  variant="secondary"
                  size="sm"
                  className="mt-2"
                  onClick={clearFilters}
                >
                  Clear filters
                </Button>
              </div>
            ) : (
              <p className="py-6 text-sm text-ink-3">
                No agent activity yet. Enable AI and try a summary or breakdown.
              </p>
            )
          ) : files.length ? (
            <>
              <ul className="divide-y divide-border">
                {visibleFiles.map((artifact) => (
                  <li
                    key={artifact.id}
                    className="flex items-center justify-between gap-3 py-2.5"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-[13px] text-ink-1">
                        {artifact.title}
                      </p>
                      <p className="text-xs text-ink-3">
                        {artifact.format.toUpperCase()} ·{" "}
                        {formatBytes(artifact.size_bytes)} ·{" "}
                        {formatRelative(artifact.created_at)}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Badge
                        variant={
                          artifact.status === "ready" ? "success" : "neutral"
                        }
                      >
                        {artifact.status}
                      </Badge>
                      <a
                        href={`/api/artifacts/${artifact.id}/download`}
                        aria-label={`Download ${artifact.title}`}
                        className="rounded-md p-1.5 text-ink-3 hover:bg-surface-2 hover:text-ink-1"
                      >
                        <ArrowDownToLine className="h-3.5 w-3.5" />
                      </a>
                    </div>
                  </li>
                ))}
              </ul>
              <Pagination
                page={filesPage}
                pageSize={10}
                total={files.length}
                onPageChange={setFilesPage}
                label="files"
              />
            </>
          ) : (
            <p className="py-6 text-sm text-ink-3">
              {rangeDays ? "No files in this date range." : "No files yet."}
            </p>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
