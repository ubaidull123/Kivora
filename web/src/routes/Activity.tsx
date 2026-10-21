import { useQuery } from "@tanstack/react-query";
import { Activity, FileText } from "lucide-react";
import { Badge } from "../components/ui/Badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "../components/ui/Card";
import { Spinner } from "../components/ui/Spinner";
import { api } from "../lib/api";
import { formatBytes, formatRelative } from "../lib/utils";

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

export default function ActivityPage() {
  const audit = useQuery({ queryKey: ["audit"], queryFn: () => api.audit(100) });

  return (
    <div className="space-y-6">
      <section>
        <p className="text-sm font-medium text-accent">Activity</p>
        <h1 className="mt-1 text-3xl font-semibold tracking-tight text-ink-1">
          A local audit trail.
        </h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-ink-2">
          Agent runs store a hash of the redacted prompt, never the prompt body.
          Artifacts are listed here too. Nothing on this page leaves the device.
        </p>
      </section>

      {audit.isError ? (
        <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
          {audit.error.message}
        </p>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-[1.2fr_1fr]">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <Activity className="h-4 w-4 text-accent" />
              <CardTitle>Agent runs</CardTitle>
            </div>
            <CardDescription>
              Summaries, breakdowns, and Creator planning calls.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {audit.isPending ? (
              <div className="flex items-center gap-2 py-4 text-sm text-ink-3">
                <Spinner /> Loading activity…
              </div>
            ) : audit.data?.runs.length ? (
              <ul className="divide-y divide-border">
                {audit.data.runs.map((run) => (
                  <li key={run.id} className="py-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-sm font-medium capitalize text-ink-1">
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
                      {run.model ?? "no model"} ·{" "}
                      {run.input_tokens + run.output_tokens} tokens ·{" "}
                      {run.duration_ms} ms
                      {run.error_code ? ` · ${run.error_code}` : ""}
                    </p>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="py-4 text-sm text-ink-3">
                No agent activity yet. Enable AI and try a summary or breakdown.
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <FileText className="h-4 w-4 text-accent" />
              <CardTitle>Recent artifacts</CardTitle>
            </div>
            <CardDescription>Files generated on this device.</CardDescription>
          </CardHeader>
          <CardContent>
            {audit.data?.artifacts.length ? (
              <ul className="divide-y divide-border">
                {audit.data.artifacts.map((artifact) => (
                  <li
                    key={artifact.id}
                    className="flex items-center justify-between gap-3 py-2.5"
                  >
                    <div className="min-w-0">
                      <p className="truncate text-sm text-ink-1">
                        {artifact.title}
                      </p>
                      <p className="text-xs text-ink-3">
                        {artifact.format.toUpperCase()} ·{" "}
                        {formatBytes(artifact.size_bytes)} ·{" "}
                        {formatRelative(artifact.created_at)}
                      </p>
                    </div>
                    <Badge variant={artifact.status === "ready" ? "success" : "neutral"}>
                      {artifact.status}
                    </Badge>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="py-4 text-sm text-ink-3">No artifacts yet.</p>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
