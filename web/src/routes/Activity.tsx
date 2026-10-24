import { useQuery } from "@tanstack/react-query";
import { Activity, ArrowDownToLine, ChevronDown, FileText } from "lucide-react";
import { useState } from "react";
import { EmptyState } from "../components/EmptyState";
import { PageHeader } from "../components/PageHeader";
import { Pagination } from "../components/Pagination";
import { Badge, StatusDot } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Select } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";
import { api, type AuditRun } from "../lib/api";
import { cn, formatBytes, formatRelative } from "../lib/utils";

const STATUS_TONE: Record<
  string,
  "success" | "warn" | "danger" | "neutral" | "accent"
> = {
  ok: "success",
  fallback: "warn",
  error: "danger",
  rate_limited: "warn",
  running: "accent",
};

const STATUS_LABEL: Record<string, string> = {
  ok: "ok",
  fallback: "fallback",
  error: "error",
  rate_limited: "rate limited",
  running: "running",
};

type Tab = "runs" | "files";

function RunRow({ run }: { run: AuditRun }) {
  const [open, setOpen] = useState(false);
  const tone = STATUS_TONE[run.status] ?? "neutral";
  return (
    <li>
      <div className="flex items-start gap-3 py-3.5">
        <span className="mt-[7px] pl-0.5">
          <StatusDot tone={tone} pulse={run.status === "running"} />
        </span>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-x-2 gap-y-1">
            <p className="text-[13px] font-medium capitalize text-ink-1">
              {run.agent_type}
            </p>
            {run.input_title ? (
              <span className="min-w-0 truncate text-[12.5px] text-ink-3">
                {run.input_title}
              </span>
            ) : null}
            <Badge variant={tone} dot>
              {STATUS_LABEL[run.status] ?? run.status.replace("_", " ")}
            </Badge>
          </div>
          <p className="mt-1 text-[11.5px] leading-5 text-ink-3">
            {formatRelative(run.started_at)}
            <span className="mx-1.5 text-ink-3">·</span>
            {run.provider ?? "local"} / {run.model ?? "no model"}
            <span className="mx-1.5 text-ink-3">·</span>
            {run.input_tokens + run.output_tokens} tokens
            <span className="mx-1.5 text-ink-3">·</span>
            {run.duration_ms} ms
          </p>
          <button
            type="button"
            aria-expanded={open}
            onClick={() => setOpen((value) => !value)}
            className="mt-1.5 inline-flex items-center gap-1 rounded text-[11px] font-medium text-ink-3 transition-colors hover:text-ink-1"
          >
            Details
            <ChevronDown
              className={cn(
                "h-3 w-3 transition-transform duration-150",
                open && "rotate-180",
              )}
            />
          </button>
          {open ? (
            <dl className="mt-2 grid gap-x-6 gap-y-1.5 rounded-lg bg-surface-2/60 px-3 py-2.5 text-[11.5px] sm:grid-cols-2">
              <div className="flex gap-1.5">
                <dt className="text-ink-3">Run ID</dt>
                <dd className="min-w-0 truncate font-mono text-[11px] text-ink-2">
                  {run.id}
                </dd>
              </div>
              <div className="flex gap-1.5">
                <dt className="text-ink-3">Duration</dt>
                <dd className="text-ink-2">{run.duration_ms} ms</dd>
              </div>
              <div className="flex gap-1.5">
                <dt className="text-ink-3">Input</dt>
                <dd className="text-ink-2">
                  {run.input_ref_type ?? "none"} / {run.input_ref_id ?? "none"}
                </dd>
              </div>
              <div className="flex gap-1.5">
                <dt className="text-ink-3">Outcome</dt>
                <dd className="text-ink-2">{run.error_code ?? "completed"}</dd>
              </div>
            </dl>
          ) : null}
        </div>
      </div>
    </li>
  );
}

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
    <div className="space-y-7">
      <PageHeader
        eyebrow="Activity"
        title="A local audit trail"
        description="Agent runs store a hash of the redacted prompt, never the prompt body. Files are listed here too."
        meta={
          <p className="text-[11.5px] text-ink-3">
            <span className="font-medium text-ink-2">{runs.length}</span> runs
            <span className="mx-1.5 text-ink-3">·</span>
            <span className="font-medium text-ink-2">{files.length}</span> files
          </p>
        }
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
          className="h-8 w-auto min-w-36 text-xs"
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
          className="h-8 w-auto min-w-36 text-xs"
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
          className="h-8 w-auto min-w-36 text-xs"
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
                "-mb-px inline-flex items-center gap-1.5 border-b-2 px-3 py-2 text-[12.5px] font-medium transition-colors",
                tab === item.id
                  ? "border-accent text-ink-1"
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

      <div className="min-h-[240px]">
        {audit.isPending ? (
          <div className="flex items-center gap-2 py-8 text-sm text-ink-3">
            <Spinner /> Loading activity…
          </div>
        ) : tab === "runs" ? (
          runs.length ? (
            <>
              <ul className="divide-y divide-border">
                {visibleRuns.map((run) => (
                  <RunRow key={run.id} run={run} />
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
            <EmptyState
              icon={<Activity className="h-5 w-5" />}
              title="No runs match these filters"
              description="Widen the date range or clear the filters to see more activity."
              action={
                <Button variant="secondary" size="sm" onClick={clearFilters}>
                  Clear filters
                </Button>
              }
            />
          ) : (
            <EmptyState
              icon={<Activity className="h-5 w-5" />}
              title="No agent activity yet"
              description="Enable AI, then run a summary or a breakdown. Every run will be recorded here."
            />
          )
        ) : files.length ? (
          <>
            <ul className="divide-y divide-border">
              {visibleFiles.map((artifact) => (
                <li
                  key={artifact.id}
                  className="flex items-center justify-between gap-3 py-3"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <span className="w-11 shrink-0 rounded-md bg-surface-2 py-0.5 text-center font-mono text-[9.5px] font-medium uppercase tracking-wide text-ink-2">
                      {artifact.format}
                    </span>
                    <div className="min-w-0">
                      <p className="truncate text-[13px] text-ink-1">
                        {artifact.title}
                      </p>
                      <p className="mt-0.5 text-[11.5px] text-ink-3">
                        {formatBytes(artifact.size_bytes)}
                        <span className="mx-1.5 text-ink-3">·</span>
                        {formatRelative(artifact.created_at)}
                      </p>
                    </div>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <Badge
                      variant={artifact.status === "ready" ? "success" : "neutral"}
                      dot
                    >
                      {artifact.status}
                    </Badge>
                    <a
                      href={`/api/artifacts/${artifact.id}/download`}
                      aria-label={`Download ${artifact.title}`}
                      className="rounded-lg p-1.5 text-ink-3 transition-colors hover:bg-surface-2 hover:text-ink-1"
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
          <EmptyState
            icon={<FileText className="h-5 w-5" />}
            title="No files yet"
            description={
              rangeDays
                ? "No files were created in this date range."
                : "Files you create from notes, assignments, or the Agent land here."
            }
          />
        )}
      </div>
    </div>
  );
}
