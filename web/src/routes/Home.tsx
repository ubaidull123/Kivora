import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDownToLine,
  BookOpen,
  CalendarClock,
  CheckCircle2,
  FilePlus2,
  ListChecks,
  Sparkles,
  Wand2,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { AssignmentList } from "../components/AssignmentRow";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "../components/ui/Card";
import { Field, Input, Select, Textarea } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";
import {
  ApiError,
  api,
  inlineDownloadUrl,
  type Artifact,
} from "../lib/api";
import { renderMermaid } from "../lib/mermaid";
import { dayLabel, formatNoteDate } from "../lib/time";
import { cn, formatBytes, formatRelative } from "../lib/utils";

const DEFAULT_REQUEST =
  "Make a short report outline for my course. Three sections, clear next steps.";

function StatCard({
  label,
  value,
  hint,
  icon,
}: {
  label: string;
  value: string;
  hint: string;
  icon: ReactNode;
}) {
  return (
    <Card>
      <CardContent className="flex items-start justify-between gap-4 pt-5">
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-ink-3">
            {label}
          </p>
          <p className="mt-1 text-2xl font-semibold tracking-tight text-ink-1">
            {value}
          </p>
          <p className="mt-1 text-xs text-ink-3">{hint}</p>
        </div>
        <div className="rounded-lg bg-surface-2 p-2 text-ink-2">{icon}</div>
      </CardContent>
    </Card>
  );
}

function ResultCard({ artifact }: { artifact: Artifact }) {
  const previewable = [
    "pdf",
    "html",
    "md",
    "json",
    "csv",
    "svg",
    "mermaid",
    "ipynb",
    "py",
    "js",
    "ts",
    "sql",
  ].includes(artifact.format);

  return (
    <div className="rounded-xl border border-success/30 bg-success-soft/60 p-4">
      <div className="flex items-start gap-3">
        <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-success" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <p className="truncate text-sm font-semibold text-ink-1">
              {artifact.title}
            </p>
            <Badge variant="success">{artifact.format.toUpperCase()}</Badge>
          </div>
          <p className="mt-1 text-xs text-ink-3">
            {formatBytes(artifact.size_bytes)} · validation{" "}
            {artifact.validation.ok ? "passed" : "has warnings"} ·{" "}
            {formatRelative(artifact.created_at)}
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            <a
              href={artifact.download_url}
              className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-accent px-3 text-xs font-medium text-paper hover:opacity-90"
            >
              <ArrowDownToLine className="h-3.5 w-3.5" />
              Download
            </a>
            {previewable ? (
              <a
                href={inlineDownloadUrl(artifact)}
                target="_blank"
                rel="noreferrer"
                className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border bg-surface-1 px-3 text-xs font-medium text-ink-2 hover:bg-surface-2"
              >
                Preview
              </a>
            ) : null}
          </div>
        </div>
      </div>
    </div>
  );
}

export default function Home() {
  const queryClient = useQueryClient();
  const [title, setTitle] = useState("Kivora sample");
  const [prompt, setPrompt] = useState(DEFAULT_REQUEST);
  const [format, setFormat] = useState("docx");
  const [mermaidSource, setMermaidSource] = useState(
    "graph TD\n  A[Assignment] --> B[Break it down]\n  B --> C[Create the file]\n  C --> D[Submit]",
  );
  const [lastArtifact, setLastArtifact] = useState<Artifact | null>(null);
  const [useAi, setUseAi] = useState(true);
  const [sourceNoteId, setSourceNoteId] = useState("");

  const config = useQuery({ queryKey: ["config"], queryFn: api.config });
  const formats = useQuery({ queryKey: ["formats"], queryFn: api.formats });
  const artifacts = useQuery({ queryKey: ["artifacts"], queryFn: api.artifacts });
  const dashboard = useQuery({ queryKey: ["dashboard"], queryFn: api.dashboard });
  const notes = useQuery({
    queryKey: ["notes", { limit: 100 }],
    queryFn: () => api.notes({ limit: 100 }),
  });

  const activeFormat =
    formats.data?.some((item) => item.format === format)
      ? format
      : (formats.data?.[0]?.format ?? format);
  const aiEnabled = Boolean(config.data?.ai.enabled);

  const create = useMutation({
    mutationFn: async (): Promise<{
      artifact: Artifact;
      notice: string | null;
    }> => {
      let options: Record<string, unknown> | undefined;
      if (activeFormat === "mermaid") {
        if (!mermaidSource.trim()) {
          throw new Error("Add Mermaid source before creating the diagram.");
        }
        try {
          const svg = await renderMermaid(mermaidSource);
          options = { svg, source: mermaidSource };
        } catch {
          throw new Error(
            "The Mermaid diagram could not be rendered. Check the syntax and try again.",
          );
        }
      }

      const payload = {
        title: title.trim() || "Kivora sample",
        format: activeFormat,
        prompt: prompt.trim(),
        options,
        source_note_id: sourceNoteId || null,
      };

      if (activeFormat !== "mermaid" && aiEnabled && useAi) {
        if (!prompt.trim()) {
          throw new Error("Describe what the file should contain.");
        }
        try {
          const result = await api.agentCreate({
            request: prompt.trim(),
            format: activeFormat,
            title: title.trim() || undefined,
            note_id: sourceNoteId || undefined,
          });
          return { artifact: result.artifact, notice: result.notice };
        } catch (error) {
          if (error instanceof ApiError && error.status === 429) {
            throw error;
          }
        }
        return {
          artifact: await api.createArtifact(payload),
          notice: "AI was unavailable — used the simple local planner.",
        };
      }

      return {
        artifact: await api.createArtifact(payload),
        notice: null,
      };
    },
    onSuccess: ({ artifact, notice }) => {
      setLastArtifact(artifact);
      void queryClient.invalidateQueries({ queryKey: ["artifacts"] });
      toast.success("File created", {
        description: `${artifact.title} · ${formatBytes(artifact.size_bytes)}`,
      });
      if (notice) {
        toast.info(notice);
      }
    },
    onError: (error: Error) => {
      toast.error("Could not create the file", { description: error.message });
    },
  });

  const firstName =
    config.data?.profile_name?.trim().split(/\s+/)[0] || "there";
  const artifactCount = artifacts.data?.length ?? 0;
  const timezone = dashboard.data?.timezone ?? config.data?.timezone ?? "UTC";
  const today = dashboard.data?.today ?? [];
  const nextDays = dashboard.data?.next_days ?? [];
  const recentNotes = dashboard.data?.recent_notes ?? [];
  const counts = dashboard.data?.counts;

  return (
    <div className="space-y-8">
      <section>
        <p className="text-sm font-medium text-accent">Local workspace</p>
        <h1 className="mt-1 text-3xl font-semibold tracking-tight text-ink-1">
          Good to see you, {firstName}.
        </h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-ink-2">
          Kivora keeps your courses, assignments, and notes on this device. It
          can also turn a plain-language request into a real file you can hand
          in.
        </p>
      </section>

      <section className="grid gap-4 sm:grid-cols-3">
        <StatCard
          label="Due this week"
          value={String(counts?.due_this_week ?? 0)}
          hint="Today and the next 7 days"
          icon={<CalendarClock className="h-5 w-5" />}
        />
        <StatCard
          label="Courses"
          value={String(counts?.courses ?? 0)}
          hint="Active courses"
          icon={<BookOpen className="h-5 w-5" />}
        />
        <StatCard
          label="Assignments"
          value={String(counts?.assignments ?? 0)}
          hint="Everything still on the list"
          icon={<ListChecks className="h-5 w-5" />}
        />
      </section>

      {dashboard.isError ? (
        <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
          {dashboard.error.message}
        </p>
      ) : null}

      <section className="grid gap-6 lg:grid-cols-[1.5fr_1fr]">
        <Card>
          <CardHeader>
            <div className="flex items-start justify-between gap-3">
              <div>
                <CardTitle>Today</CardTitle>
                <CardDescription>
                  {today.length
                    ? `${today.length} deadline${today.length === 1 ? "" : "s"} today.`
                    : "Nothing due today."}
                </CardDescription>
              </div>
              <Link
                to="/upcoming"
                className="text-sm font-medium text-accent hover:underline"
              >
                View week
              </Link>
            </div>
          </CardHeader>
          <CardContent>
            {dashboard.isPending ? (
              <div className="flex items-center gap-2 py-4 text-sm text-ink-3">
                <Spinner /> Loading your week…
              </div>
            ) : today.length ? (
              <AssignmentList assignments={today} timezone={timezone} />
            ) : (
              <p className="py-4 text-sm text-ink-3">
                Nothing due today. You can plan ahead or take a break.
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Recent notes</CardTitle>
            <CardDescription>
              {recentNotes.length
                ? "Your most recently edited notes."
                : "The note editor arrives in Phase 2."}
            </CardDescription>
          </CardHeader>
          <CardContent>
            {recentNotes.length ? (
              <ul className="divide-y divide-border">
                {recentNotes.map((note) => (
                  <li key={note.id}>
                    <Link
                      to={`/notes/${note.id}`}
                      className="block rounded-lg py-2.5 hover:bg-surface-2"
                    >
                      <p className="truncate text-sm font-medium text-ink-1">
                        {note.title}
                      </p>
                      <p className="mt-0.5 text-xs text-ink-3">
                        {note.course_name ? `${note.course_name} · ` : ""}
                        {formatNoteDate(note.updated_at, timezone)}
                      </p>
                    </Link>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="py-4 text-sm text-ink-3">
                No notes yet. Create a course and add notes next.
              </p>
            )}
          </CardContent>
        </Card>
      </section>

      <Card>
        <CardHeader>
          <CardTitle>Next 7 days</CardTitle>
          <CardDescription>
            A calm look at what is coming, grouped by day.
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {nextDays.map((day) => (
            <div key={day.date}>
              <div className="flex items-center justify-between gap-3 border-b border-border pb-1">
                <p className="text-sm font-semibold text-ink-1">
                  {dayLabel(day.date, timezone)}
                </p>
                <span className="text-xs text-ink-3">{day.date}</span>
              </div>
              {day.items.length ? (
                <AssignmentList
                  assignments={day.items}
                  timezone={timezone}
                  className="pt-1"
                />
              ) : (
                <p className="py-2 text-sm text-ink-3">Nothing due.</p>
              )}
            </div>
          ))}
        </CardContent>
      </Card>

      <section className="grid gap-6 lg:grid-cols-[1.5fr_1fr]">
        <Card>
          <CardHeader>
            <div className="flex items-center gap-2">
              <Wand2 className="h-4 w-4 text-accent" />
              <CardTitle>Create a real file</CardTitle>
            </div>
            <CardDescription>
              Describe what you need. With AI enabled, your provider plans it;
              otherwise the local planner builds a starter. Every file is
              validated before saving.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            <Field label="Title" htmlFor="artifact-title">
              <Input
                id="artifact-title"
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                maxLength={200}
                placeholder="Kivora sample"
              />
            </Field>

            <Field
              label="Source note (optional)"
              htmlFor="artifact-source-note"
              hint="Use a saved note as context. It is read only when you create the file."
            >
              <Select
                id="artifact-source-note"
                value={sourceNoteId}
                onChange={(event) => setSourceNoteId(event.target.value)}
              >
                <option value="">No source note</option>
                {notes.data?.map((note) => (
                  <option key={note.id} value={note.id}>
                    {note.course_name
                      ? `${note.course_name} · ${note.title}`
                      : note.title}
                  </option>
                ))}
              </Select>
            </Field>

            {activeFormat === "mermaid" ? (
              <Field
                label="Mermaid source"
                htmlFor="artifact-mermaid"
                hint="Rendered locally in your browser before the SVG is saved. Nothing leaves this device."
              >
                <Textarea
                  id="artifact-mermaid"
                  value={mermaidSource}
                  onChange={(event) => setMermaidSource(event.target.value)}
                  rows={8}
                  spellCheck={false}
                  className="font-mono text-xs"
                />
              </Field>
            ) : (
              <Field
                label="What should it contain?"
                htmlFor="artifact-prompt"
                hint="The local planner builds a starter. Enable AI in Settings to plan the contents with your provider. Nothing is sent until you create."
              >
                <Textarea
                  id="artifact-prompt"
                  value={prompt}
                  onChange={(event) => setPrompt(event.target.value)}
                  rows={4}
                  maxLength={20_000}
                />
              </Field>
            )}

            <div className="space-y-2">
              <p className="text-sm font-medium text-ink-2">Format</p>
              <div className="flex flex-wrap gap-2">
                {formats.data?.map((item) => (
                  <button
                    key={item.format}
                    type="button"
                    onClick={() => setFormat(item.format)}
                    className={cn(
                      "rounded-lg border px-3 py-2 text-left text-xs transition-colors",
                      activeFormat === item.format
                        ? "border-accent bg-accent-soft text-accent"
                        : "border-border bg-surface-1 text-ink-2 hover:bg-surface-2",
                    )}
                  >
                    <span className="font-semibold">{item.label}</span>
                    <span className="ml-1 text-ink-3">{item.extension}</span>
                  </button>
                ))}
              </div>
            </div>

            {activeFormat !== "mermaid" ? (
              aiEnabled ? (
                <label className="flex cursor-pointer items-start gap-2 rounded-lg border border-border bg-surface-2 px-3 py-2.5 text-xs text-ink-2">
                  <input
                    type="checkbox"
                    checked={useAi}
                    onChange={(event) => setUseAi(event.target.checked)}
                    className="mt-0.5 h-4 w-4 accent-[var(--k-accent)]"
                  />
                  <span>
                    <span className="flex items-center gap-1 font-medium text-ink-1">
                      <Sparkles className="h-3.5 w-3.5 text-accent" />
                      Use AI planning
                    </span>
                    <span className="mt-0.5 block text-ink-3">
                      Sent to {config.data?.ai.model || "your provider"} only
                      when you create. If it fails, Kivora uses the local
                      planner.
                    </span>
                  </span>
                </label>
              ) : (
                <p className="text-xs text-ink-3">
                  AI is off. The local planner builds the file. Enable AI in
                  Settings for a tailored plan.
                </p>
              )
            ) : null}

            <div className="flex flex-wrap items-center gap-3">
              <Button
                onClick={() => create.mutate()}
                disabled={create.isPending || !activeFormat}
              >
                {create.isPending ? (
                  <Spinner />
                ) : (
                  <FilePlus2 className="h-4 w-4" />
                )}
                {create.isPending ? "Creating…" : "Create file"}
              </Button>
              <p className="text-xs text-ink-3">
                Nothing leaves this device.
              </p>
            </div>

            {create.isError ? (
              <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
                {create.error.message}
              </p>
            ) : null}

            {lastArtifact ? <ResultCard artifact={lastArtifact} /> : null}
          </CardContent>
        </Card>

        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle>What works now</CardTitle>
              <CardDescription>The Phase 4 foundation.</CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-sm text-ink-2">
              {[
                "Courses, assignments, notes, checklists, and a weekly view",
                "AI summaries, assignment breakdowns, and artifact planning",
                "Every AI feature falls back to a local deterministic path",
                "Real Office, PDF, notebook, code, ZIP, and SVG files",
                "Mermaid diagrams rendered locally before saving",
                "Quotas and an audit trail for every agent run",
              ].map((item) => (
                <div key={item} className="flex items-start gap-2">
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-success" />
                  <span>{item}</span>
                </div>
              ))}
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Recent artifacts</CardTitle>
              <CardDescription>
                {artifactCount
                  ? `${artifactCount} file${artifactCount === 1 ? "" : "s"} on this device.`
                  : "Nothing generated yet."}
              </CardDescription>
            </CardHeader>
            <CardContent>
              {artifacts.isPending ? (
                <div className="flex items-center gap-2 text-sm text-ink-3">
                  <Spinner /> Loading artifacts…
                </div>
              ) : artifacts.data?.length ? (
                <ul className="divide-y divide-border">
                  {artifacts.data.slice(0, 5).map((artifact) => (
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
                      <a
                        href={artifact.download_url}
                        aria-label={`Download ${artifact.title}`}
                        className="rounded-lg p-2 text-ink-3 hover:bg-surface-2 hover:text-ink-1"
                      >
                        <ArrowDownToLine className="h-4 w-4" />
                      </a>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-ink-3">
                  Create your first file to see it here.
                </p>
              )}
            </CardContent>
          </Card>
        </div>
      </section>
    </div>
  );
}
