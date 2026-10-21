import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDownToLine,
  ArrowRight,
  BookOpen,
  CalendarClock,
  CheckCircle2,
  FilePlus2,
  ListChecks,
  Sparkles,
} from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { AssignmentList } from "../components/AssignmentRow";
import { PageHeader } from "../components/PageHeader";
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
import { formatBytes, formatRelative } from "../lib/utils";

const DEFAULT_REQUEST =
  "Make a short report outline for my course. Three sections, clear next steps.";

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
    <div className="rounded-lg border border-success/30 bg-success-soft/60 px-3 py-2.5">
      <div className="flex items-start gap-2.5">
        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-success" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <p className="truncate text-[13px] font-medium text-ink-1">
              {artifact.title}
            </p>
            <Badge variant="success">{artifact.format.toUpperCase()}</Badge>
          </div>
          <p className="mt-0.5 text-xs text-ink-3">
            {formatBytes(artifact.size_bytes)} · validation passed ·{" "}
            {formatRelative(artifact.created_at)}
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            <a
              href={artifact.download_url}
              className="inline-flex h-7 items-center gap-1.5 rounded-md bg-accent px-2.5 text-xs font-medium text-paper hover:opacity-90"
            >
              <ArrowDownToLine className="h-3.5 w-3.5" />
              Download
            </a>
            {previewable ? (
              <a
                href={inlineDownloadUrl(artifact)}
                target="_blank"
                rel="noreferrer"
                className="inline-flex h-7 items-center gap-1.5 rounded-md border border-border bg-surface-1 px-2.5 text-xs font-medium text-ink-2 hover:bg-surface-2"
              >
                Preview
              </a>
            ) : null}
            <Link
              to="/artifacts"
              className="inline-flex h-7 items-center gap-1 text-xs font-medium text-ink-3 hover:text-ink-1"
            >
              All files
              <ArrowRight className="h-3 w-3" />
            </Link>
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
      if (notice) toast.info(notice);
    },
    onError: (error: Error) => {
      toast.error("Could not create the file", { description: error.message });
    },
  });

  const firstName =
    config.data?.profile_name?.trim().split(/\s+/)[0] || "there";
  const timezone = dashboard.data?.timezone ?? config.data?.timezone ?? "UTC";
  const today = dashboard.data?.today ?? [];
  const nextDays = dashboard.data?.next_days ?? [];
  const recentNotes = dashboard.data?.recent_notes ?? [];
  const counts = dashboard.data?.counts;
  const weekCount = nextDays.reduce((sum, day) => sum + day.items.length, 0) + today.length;

  return (
    <div className="space-y-7">
      <PageHeader
        eyebrow="Overview"
        title={`Good to see you, ${firstName}.`}
        description="A quiet place for the work ahead. Your courses, notes, and files stay on this device."
        actions={
          <>
            <Link to="/notes">
              <Button variant="secondary">
                <BookOpen className="h-3.5 w-3.5" />
                Open notes
              </Button>
            </Link>
            <Link to="/assistant">
              <Button>
                <Sparkles className="h-3.5 w-3.5" />
                Ask the assistant
              </Button>
            </Link>
          </>
        }
      />

      <section className="grid grid-cols-3 divide-x divide-border rounded-xl border border-border bg-surface-1">
        {[
          {
            label: "Due this week",
            value: counts?.due_this_week ?? weekCount,
            icon: CalendarClock,
            to: "/upcoming",
          },
          {
            label: "Courses",
            value: counts?.courses ?? 0,
            icon: BookOpen,
            to: "/courses",
          },
          {
            label: "Assignments",
            value: counts?.assignments ?? 0,
            icon: ListChecks,
            to: "/assignments",
          },
        ].map((item) => {
          const Icon = item.icon;
          return (
            <Link
              key={item.label}
              to={item.to}
              className="flex min-w-0 items-center gap-3 px-4 py-3 transition-colors first:rounded-l-xl last:rounded-r-xl hover:bg-surface-2"
            >
              <Icon className="hidden h-4 w-4 shrink-0 text-ink-3 sm:block" />
              <div className="min-w-0">
                <p className="text-[11px] font-medium uppercase tracking-[0.08em] text-ink-3">
                  {item.label}
                </p>
                <p className="mt-0.5 text-xl font-semibold tracking-tight text-ink-1">
                  {item.value}
                </p>
              </div>
            </Link>
          );
        })}
      </section>

      {dashboard.isError ? (
        <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
          {dashboard.error.message}
        </p>
      ) : null}

      <section className="grid items-start gap-5 lg:grid-cols-[1.55fr_1fr]">
        <Card>
          <CardHeader>
            <div className="flex items-start justify-between gap-3">
              <div>
                <CardTitle>Coming up</CardTitle>
                <CardDescription>
                  {today.length || weekCount
                    ? "Deadlines from today through the next seven days."
                    : "Nothing due in the next week."}
                </CardDescription>
              </div>
              <Link
                to="/upcoming"
                className="text-xs font-medium text-accent hover:underline"
              >
                Week view
              </Link>
            </div>
          </CardHeader>
          <CardContent className="space-y-4">
            {dashboard.isPending ? (
              <div className="flex items-center gap-2 py-4 text-sm text-ink-3">
                <Spinner /> Loading your week…
              </div>
            ) : today.length || weekCount ? (
              <>
                {today.length ? (
                  <div>
                    <p className="mb-1 text-[11px] font-semibold uppercase tracking-[0.1em] text-ink-3">
                      Today
                    </p>
                    <AssignmentList assignments={today} timezone={timezone} />
                  </div>
                ) : null}
                {nextDays.map((day) =>
                  day.items.length ? (
                    <div key={day.date}>
                      <div className="flex items-center justify-between gap-3 border-b border-border pb-1">
                        <p className="text-xs font-medium text-ink-2">
                          {dayLabel(day.date, timezone)}
                        </p>
                        <span className="text-[11px] text-ink-3">{day.date}</span>
                      </div>
                      <AssignmentList
                        assignments={day.items}
                        timezone={timezone}
                        className="pt-1"
                      />
                    </div>
                  ) : null,
                )}
              </>
            ) : (
              <p className="py-5 text-sm text-ink-3">
                The week is clear. Add a deadline when you are ready.
              </p>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <div className="flex items-start justify-between gap-3">
              <div>
                <CardTitle>Recent notes</CardTitle>
                <CardDescription>Pick up where you left off.</CardDescription>
              </div>
              <Link
                to="/notes"
                className="text-xs font-medium text-accent hover:underline"
              >
                All notes
              </Link>
            </div>
          </CardHeader>
          <CardContent>
            {recentNotes.length ? (
              <ul className="divide-y divide-border">
                {recentNotes.slice(0, 5).map((note) => (
                  <li key={note.id}>
                    <Link
                      to={`/notes/${note.id}`}
                      className="block rounded-lg px-2 py-2.5 hover:bg-surface-2"
                    >
                      <p className="truncate text-[13px] font-medium text-ink-1">
                        {note.title}
                      </p>
                      <p className="mt-0.5 text-xs text-ink-3">
                        {[note.course_name, formatNoteDate(note.updated_at, timezone)]
                          .filter(Boolean)
                          .join(" · ")}
                      </p>
                    </Link>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="py-4 text-sm text-ink-3">
                No notes yet. Create your first note to see it here.
              </p>
            )}
          </CardContent>
        </Card>
      </section>

      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <div className="flex items-center gap-2">
                <FilePlus2 className="h-4 w-4 text-accent" />
                <CardTitle>Create a real file</CardTitle>
              </div>
              <CardDescription>
                Describe the deliverable. Kivora builds and validates a real file
                on this device.
              </CardDescription>
            </div>
            <Link
              to="/artifacts"
              className="text-xs font-medium text-accent hover:underline"
            >
              Browse files
            </Link>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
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
              hint="Read only when you create the file."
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
          </div>

          {activeFormat === "mermaid" ? (
            <Field
              label="Mermaid source"
              htmlFor="artifact-mermaid"
              hint="Rendered locally in your browser before the SVG is saved."
            >
              <Textarea
                id="artifact-mermaid"
                value={mermaidSource}
                onChange={(event) => setMermaidSource(event.target.value)}
                rows={7}
                spellCheck={false}
                className="font-mono text-xs"
              />
            </Field>
          ) : (
            <Field
              label="What should it contain?"
              htmlFor="artifact-prompt"
              hint="With AI enabled, the provider plans the contents. Nothing is sent until you create."
            >
              <Textarea
                id="artifact-prompt"
                value={prompt}
                onChange={(event) => setPrompt(event.target.value)}
                rows={3}
                maxLength={20_000}
              />
            </Field>
          )}

          <Field
            label="File type"
            htmlFor="artifact-format"
            hint="Choose the format Kivora should build."
          >
            <Select
              id="artifact-format"
              value={activeFormat}
              onChange={(event) => setFormat(event.target.value)}
            >
              {formats.data?.map((item) => (
                <option key={item.format} value={item.format}>
                  {item.label} ({item.extension})
                </option>
              ))}
            </Select>
          </Field>

          {activeFormat !== "mermaid" ? (
            aiEnabled ? (
              <label className="flex cursor-pointer items-start gap-2.5 rounded-lg border border-border bg-surface-2/60 px-3 py-2.5 text-xs text-ink-2">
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
                    Sent to {config.data?.ai.model || "your provider"} only when
                    you create. If it fails, the local planner is used.
                  </span>
                </span>
              </label>
            ) : (
              <p className="text-xs text-ink-3">
                AI is off. The local planner will build the file. Enable AI in
                Settings for a tailored plan.
              </p>
            )
          ) : null}

          <div className="flex flex-wrap items-center gap-3">
            <Button onClick={() => create.mutate()} disabled={create.isPending || !activeFormat}>
              {create.isPending ? (
                <Spinner />
              ) : (
                <FilePlus2 className="h-4 w-4" />
              )}
              {create.isPending ? "Creating…" : "Create file"}
            </Button>
            <p className="text-xs text-ink-3">Nothing leaves this device.</p>
          </div>

          {create.isError ? (
            <p className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
              {create.error.message}
            </p>
          ) : null}

          {lastArtifact ? <ResultCard artifact={lastArtifact} /> : null}
        </CardContent>
      </Card>
    </div>
  );
}
