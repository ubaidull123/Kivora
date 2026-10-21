import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowDownToLine,
  CheckCircle2,
  ExternalLink,
  FileText,
  ListChecks,
  RotateCcw,
  Sparkles,
  Square,
  StickyNote,
  XCircle,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { MarkdownView } from "../components/MarkdownView";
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
import { Field, Select, Textarea } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";
import {
  api,
  inlineDownloadUrl,
  streamAgentTask,
  type Artifact,
} from "../lib/api";
import { cn, formatBytes, formatRelative } from "../lib/utils";

const HISTORY_KEY = "kivora:assistant-history";
const PREVIEWABLE = new Set([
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
]);

type Mode = "create" | "summarize" | "breakdown";

type RunRequest =
  | {
      kind: "create";
      prompt: string;
      format: string;
      noteId: string;
    }
  | { kind: "summarize"; noteId: string }
  | { kind: "breakdown"; assignmentId: string };

interface Turn {
  id: string;
  kind: Mode;
  label: string;
  createdAt: string;
  status: "completed" | "failed" | "cancelled";
  request: RunRequest;
  runId?: string;
  output?: string;
  steps?: string[];
  artifact?: Artifact;
  error?: string;
  model?: string;
  provider?: string;
}

function newTurnId(): string {
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 8)}`;
}

function readHistory(): Turn[] {
  try {
    const raw = localStorage.getItem(HISTORY_KEY);
    const parsed = raw ? (JSON.parse(raw) as unknown) : [];
    return Array.isArray(parsed) ? (parsed as Turn[]).slice(0, 30) : [];
  } catch {
    return [];
  }
}

function requestTitle(
  request: RunRequest,
  notes: Array<{ id: string; title: string }>,
  assignments: Array<{ id: string; title: string }>,
  formats: Array<{ format: string; label: string }>,
): string {
  if (request.kind === "summarize") {
    return notes.find((note) => note.id === request.noteId)?.title ?? "Note";
  }
  if (request.kind === "breakdown") {
    return (
      assignments.find((assignment) => assignment.id === request.assignmentId)
        ?.title ?? "Assignment"
    );
  }
  return `${formats.find((format) => format.format === request.format)?.label ?? request.format} plan`;
}

function RunResult({ turn }: { turn: Turn }) {
  if (turn.status === "failed") {
    return (
      <div className="rounded-lg bg-danger-soft px-3 py-2 text-sm text-danger">
        This task did not complete: {turn.error ?? "The request did not complete."}
      </div>
    );
  }
  if (turn.status === "cancelled") {
    return (
      <p className="rounded-lg bg-surface-2 px-3 py-2 text-sm text-ink-2">
        Request cancelled in the interface.
      </p>
    );
  }
  if (turn.kind === "summarize" && turn.output) {
    return <MarkdownView>{turn.output}</MarkdownView>;
  }
  if (turn.kind === "breakdown" && turn.steps) {
    return (
      <ol className="space-y-1.5">
        {turn.steps.map((step, index) => (
          <li key={`${turn.id}-${index}`} className="flex gap-2.5 text-sm text-ink-2">
            <span className="mt-0.5 flex h-4 w-4 shrink-0 items-center justify-center rounded-full bg-surface-2 text-[10px] font-semibold text-ink-3">
              {index + 1}
            </span>
            {step}
          </li>
        ))}
      </ol>
    );
  }
  if (turn.artifact) {
    return (
      <div className="space-y-2">
        <div className="flex flex-wrap items-center gap-2">
          <FileText className="h-4 w-4 text-accent" />
          <p className="text-sm font-medium text-ink-1">{turn.artifact.title}</p>
          <Badge variant="success">{turn.artifact.format.toUpperCase()}</Badge>
          <span className="text-xs text-ink-3">
            {formatBytes(turn.artifact.size_bytes)} · validated
          </span>
        </div>
        <div className="flex flex-wrap gap-2">
          <a
            href={turn.artifact.download_url}
            className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-accent px-2.5 text-xs font-medium text-paper hover:opacity-90"
          >
            <ArrowDownToLine className="h-3.5 w-3.5" />
            Download
          </a>
          {PREVIEWABLE.has(turn.artifact.format) ? (
            <a
              href={inlineDownloadUrl(turn.artifact)}
              target="_blank"
              rel="noreferrer"
              className="inline-flex h-8 items-center gap-1.5 rounded-lg border border-border bg-surface-1 px-2.5 text-xs font-medium text-ink-2 hover:bg-surface-2"
            >
              <ExternalLink className="h-3.5 w-3.5" />
              Preview
            </a>
          ) : null}
        </div>
      </div>
    );
  }
  return <p className="text-sm text-ink-2">{turn.output ?? "Done."}</p>;
}

export default function AssistantPage() {
  const queryClient = useQueryClient();
  const config = useQuery({ queryKey: ["config"], queryFn: api.config });
  const notes = useQuery({
    queryKey: ["notes", { limit: 100 }],
    queryFn: () => api.notes({ limit: 100 }),
  });
  const assignments = useQuery({
    queryKey: ["assignments"],
    queryFn: () => api.assignments(),
  });
  const formats = useQuery({ queryKey: ["formats"], queryFn: api.formats });
  const [mode, setMode] = useState<Mode>("create");
  const [prompt, setPrompt] = useState("");
  const [format, setFormat] = useState("docx");
  const [noteId, setNoteId] = useState("");
  const [assignmentId, setAssignmentId] = useState("");
  const [review, setReview] = useState<RunRequest | null>(null);
  const [running, setRunning] = useState<RunRequest | null>(null);
  const [runningStage, setRunningStage] = useState("preparing");
  const [history, setHistory] = useState<Turn[]>(readHistory);
  const controllerRef = useRef<AbortController | null>(null);
  const taskIdRef = useRef<string | null>(null);

  useEffect(() => {
    try {
      localStorage.setItem(HISTORY_KEY, JSON.stringify(history.slice(0, 30)));
    } catch {
      // History is a convenience; private browsing may reject storage.
    }
  }, [history]);

  useEffect(
    () => () => {
      if (taskIdRef.current) {
        void api.cancelAgentTask(taskIdRef.current).catch(() => undefined);
      }
      controllerRef.current?.abort();
    },
    [],
  );

  const aiEnabled = Boolean(config.data?.ai.enabled);
  const noteList = notes.data ?? [];
  const assignmentList = assignments.data ?? [];
  const formatList = formats.data ?? [];
  const activeFormat = formatList.some((item) => item.format === format)
    ? format
    : (formatList[0]?.format ?? format);

  const reviewTitle = review
    ? requestTitle(review, noteList, assignmentList, formatList)
    : "";

  function buildRequest(): RunRequest | null {
    if (!aiEnabled) {
      toast.error("Enable AI in Settings first.");
      return null;
    }
    if (mode === "create") {
      if (!prompt.trim()) {
        toast.error("Describe what the file should contain.");
        return null;
      }
      return {
        kind: "create",
        prompt: prompt.trim(),
        format: activeFormat,
        noteId: noteId || "",
      };
    }
    if (mode === "summarize") {
      if (!noteId) {
        toast.error("Choose a note to summarize.");
        return null;
      }
      return { kind: "summarize", noteId };
    }
    if (!assignmentId) {
      toast.error("Choose an assignment to break down.");
      return null;
    }
    return { kind: "breakdown", assignmentId };
  }

  function reviewTask() {
    const request = buildRequest();
    if (request) setReview(request);
  }

  async function execute(request: RunRequest) {
    const controller = new AbortController();
    controllerRef.current = controller;
    setReview(null);
    setRunning(request);
    setRunningStage("preparing");
    const createdAt = new Date().toISOString();
    let taskId: string | null = null;
    try {
      const task = await api.startAgentTask(
        request.kind === "create"
          ? {
              kind: "create",
              request: request.prompt,
              format: request.format,
              note_id: request.noteId || undefined,
            }
          : request.kind === "summarize"
            ? { kind: "summarize", note_id: request.noteId }
            : { kind: "breakdown", assignment_id: request.assignmentId },
      );
      taskId = task.task_id;
      taskIdRef.current = task.task_id;
      const final = await streamAgentTask(
        task.task_id,
        (event) => {
          if (event.event === "stage") {
            setRunningStage(String(event.data.stage ?? "preparing"));
          }
        },
        controller.signal,
      );
      if (final.event === "cancelled") {
        setHistory((current) => [
          {
            id: newTurnId(),
            kind: request.kind,
            label: requestTitle(request, noteList, assignmentList, formatList),
            createdAt,
            status: "cancelled",
            request,
            error: String(final.data.message ?? "The task was cancelled."),
            model: config.data?.ai.model,
            provider: config.data?.ai.provider,
          },
          ...current,
        ]);
        toast.info("Request cancelled");
        return;
      }
      if (final.event === "failed") {
        throw new Error(
          String(final.data.message ?? "The request did not complete."),
        );
      }
      const data = final.data;
      const runId =
        typeof data.agent_run_id === "string" ? data.agent_run_id : undefined;
      if (request.kind === "summarize") {
        setHistory((current) => [
          {
            id: newTurnId(),
            kind: "summarize",
            label: requestTitle(request, noteList, assignmentList, formatList),
            createdAt,
            status: "completed",
            request,
            runId,
            output: String(data.summary ?? ""),
            model: config.data?.ai.model,
            provider: config.data?.ai.provider,
          },
          ...current,
        ]);
        void queryClient.invalidateQueries({ queryKey: ["notes"] });
        void queryClient.invalidateQueries({ queryKey: ["note-summaries"] });
        void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
        toast.success("Summary ready");
      } else if (request.kind === "breakdown") {
        const subtasks = Array.isArray(data.sub_tasks)
          ? (data.sub_tasks as Array<{ text?: string }>)
          : [];
        const steps = subtasks
          .map((item) => (typeof item.text === "string" ? item.text : ""))
          .filter(Boolean);
        setHistory((current) => [
          {
            id: newTurnId(),
            kind: "breakdown",
            label: requestTitle(request, noteList, assignmentList, formatList),
            createdAt,
            status: "completed",
            request,
            runId,
            steps,
            model: config.data?.ai.model,
            provider: config.data?.ai.provider,
          },
          ...current,
        ]);
        void queryClient.invalidateQueries({ queryKey: ["assignments"] });
        void queryClient.invalidateQueries({ queryKey: ["dashboard"] });
        toast.success(
          steps.length
            ? "Checklist steps ready"
            : "Nothing new to add — the checklist already covers this.",
        );
      } else {
        const artifact = data.artifact as Artifact | undefined;
        if (!artifact) throw new Error("The task completed without a file");
        const aiUsed = Boolean(data.ai_used);
        const notice =
          typeof data.notice === "string" ? data.notice : undefined;
        setHistory((current) => [
          {
            id: newTurnId(),
            kind: "create",
            label: requestTitle(request, noteList, assignmentList, formatList),
            createdAt,
            status: "completed",
            request,
            runId,
            artifact,
            model: config.data?.ai.model,
            provider: config.data?.ai.provider,
          },
          ...current,
        ]);
        void queryClient.invalidateQueries({ queryKey: ["artifacts"] });
        toast.success(aiUsed ? "File created with AI" : "File created with the local planner", {
          description: notice ?? artifact.title,
        });
      }
      setPrompt("");
    } catch (error) {
      const aborted =
        error instanceof DOMException && error.name === "AbortError";
      const turn: Turn = {
        id: newTurnId(),
        kind: request.kind,
        label: requestTitle(request, noteList, assignmentList, formatList),
        createdAt,
        status: aborted ? "cancelled" : "failed",
        request,
        error: aborted
          ? "Cancelled in the interface."
          : error instanceof Error
            ? error.message
            : "The request did not complete.",
        model: config.data?.ai.model,
        provider: config.data?.ai.provider,
      };
      setHistory((current) => [turn, ...current]);
      if (aborted) {
        toast.info("Request cancelled");
      } else {
        toast.error("The assistant could not complete that task", {
          description: turn.error,
        });
      }
    } finally {
      if (taskId) {
        taskIdRef.current = null;
      }
      if (controllerRef.current === controller) {
        controllerRef.current = null;
      }
      setRunning(null);
    }
  }

  function stop() {
    if (taskIdRef.current) {
      void api.cancelAgentTask(taskIdRef.current).catch(() => undefined);
    }
    controllerRef.current?.abort();
  }

  const modeTabs = [
    { id: "create" as const, label: "Plan a file", icon: FileText },
    { id: "summarize" as const, label: "Summarize a note", icon: StickyNote },
    { id: "breakdown" as const, label: "Break down an assignment", icon: ListChecks },
  ];

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Assistant"
        title="A quiet work assistant"
        description="Use the configured provider for a specific task. You review the request before anything is sent."
        actions={
          history.length ? (
            <Button
              variant="ghost"
              onClick={() => {
                setHistory([]);
                toast.success("Assistant history cleared");
              }}
            >
              Clear history
            </Button>
          ) : undefined
        }
      />

      <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_300px]">
        <div className="min-w-0 space-y-6">
          <Card>
            <CardHeader>
              <div className="flex items-center gap-2">
                <Sparkles className="h-4 w-4 text-accent" />
                <CardTitle>New task</CardTitle>
              </div>
              <CardDescription>
                Start with a clear request. Nothing is sent until you run it.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {!aiEnabled ? (
                <div className="rounded-lg bg-warn-soft px-3 py-3 text-sm text-warn">
                  AI is off. Enable a provider in{" "}
                  <Link to="/settings" className="font-medium underline">
                    Settings
                  </Link>{" "}
                  to use the assistant. The rest of the workspace still works
                  without it.
                </div>
              ) : null}

              <div className="flex flex-wrap gap-1 rounded-lg bg-surface-2 p-1">
                {modeTabs.map((tab) => {
                  const Icon = tab.icon;
                  const selected = mode === tab.id;
                  return (
                    <button
                      key={tab.id}
                      type="button"
                      aria-pressed={selected}
                      onClick={() => {
                        setMode(tab.id);
                        setReview(null);
                      }}
                      className={cn(
                        "inline-flex h-8 items-center gap-1.5 rounded-md px-2.5 text-[12px] font-medium transition-colors",
                        selected
                          ? "bg-surface-1 text-ink-1 shadow-sm"
                          : "text-ink-3 hover:text-ink-1",
                      )}
                    >
                      <Icon className="h-3.5 w-3.5" />
                      {tab.label}
                    </button>
                  );
                })}
              </div>

              {mode === "create" ? (
                <>
                  <Field
                    label="What do you need?"
                    htmlFor="assistant-prompt"
                    hint="A title, a format, and the outcome you want."
                  >
                    <Textarea
                      id="assistant-prompt"
                      value={prompt}
                      onChange={(event) => setPrompt(event.target.value)}
                      rows={4}
                      maxLength={20_000}
                      placeholder="Make a one-page revision plan for my biology exam with three sections and next steps."
                    />
                  </Field>
                  <div className="grid gap-4 sm:grid-cols-2">
                    <Field label="Format" htmlFor="assistant-format">
                      <Select
                        id="assistant-format"
                        value={activeFormat}
                        onChange={(event) => setFormat(event.target.value)}
                      >
                        {formatList.map((item) => (
                          <option key={item.format} value={item.format}>
                            {item.label} ({item.extension})
                          </option>
                        ))}
                      </Select>
                    </Field>
                    <Field
                      label="Source note (optional)"
                      htmlFor="assistant-source"
                    >
                      <Select
                        id="assistant-source"
                        value={noteId}
                        onChange={(event) => setNoteId(event.target.value)}
                      >
                        <option value="">No source note</option>
                        {noteList.map((note) => (
                          <option key={note.id} value={note.id}>
                            {note.title}
                          </option>
                        ))}
                      </Select>
                    </Field>
                  </div>
                </>
              ) : mode === "summarize" ? (
                <Field label="Note" htmlFor="assistant-note">
                  <Select
                    id="assistant-note"
                    value={noteId}
                    onChange={(event) => setNoteId(event.target.value)}
                  >
                    <option value="">Choose a note</option>
                    {noteList.map((note) => (
                      <option key={note.id} value={note.id}>
                        {note.course_name
                          ? `${note.course_name} · ${note.title}`
                          : note.title}
                      </option>
                    ))}
                  </Select>
                </Field>
              ) : (
                <Field label="Assignment" htmlFor="assistant-assignment">
                  <Select
                    id="assistant-assignment"
                    value={assignmentId}
                    onChange={(event) => setAssignmentId(event.target.value)}
                  >
                    <option value="">Choose an assignment</option>
                    {assignmentList.map((assignment) => (
                      <option key={assignment.id} value={assignment.id}>
                        {assignment.course_name} · {assignment.title}
                      </option>
                    ))}
                  </Select>
                </Field>
              )}

              {review ? (
                <div className="rounded-lg border border-accent/30 bg-accent-soft/50 p-3">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="text-[13px] font-medium text-ink-1">
                        Review: {reviewTitle}
                      </p>
                      <p className="mt-1 text-xs leading-5 text-ink-2">
                        {review.kind === "create"
                          ? review.prompt
                          : "This will read the selected item and save the result back to the workspace."}
                      </p>
                      <p className="mt-1 text-[11px] text-ink-3">
                        {config.data?.ai.provider} / {config.data?.ai.model}
                      </p>
                    </div>
                    <Badge variant="accent">Ready</Badge>
                  </div>
                  <div className="mt-3 flex gap-2">
                    <Button size="sm" onClick={() => void execute(review)}>
                      <Sparkles className="h-3.5 w-3.5" />
                      Run task
                    </Button>
                    <Button
                      size="sm"
                      variant="secondary"
                      onClick={() => setReview(null)}
                    >
                      Edit
                    </Button>
                  </div>
                </div>
              ) : (
                <Button onClick={reviewTask} disabled={!aiEnabled || Boolean(running)}>
                  <Sparkles className="h-4 w-4" />
                  Review task
                </Button>
              )}

              {running ? (
                <div className="rounded-lg border border-border bg-surface-2/50 p-3">
                  <div className="flex items-center justify-between gap-3">
                    <p className="flex items-center gap-2 text-[13px] font-medium text-ink-1">
                      <Spinner />{" "}
                      {runningStage === "cancelling"
                        ? "Cancelling the task"
                        : "Working on your task"}
                    </p>
                    <Button size="sm" variant="secondary" onClick={stop}>
                      <Square className="h-3 w-3" />
                      Cancel
                    </Button>
                  </div>
                  <div className="mt-3 space-y-2">
                    {[
                      ["preparing", "Preparing the request"],
                      ["provider", "Waiting for the provider"],
                      ["validating", "Validating the result"],
                      ["saving", "Saving the result"],
                    ].map(([stage, label]) => {
                      const order = ["preparing", "provider", "validating", "saving"];
                      const active =
                        runningStage === "cancelling" ||
                        order.indexOf(stage) <= order.indexOf(runningStage);
                      return (
                        <p key={stage} className="flex items-center gap-2 text-xs text-ink-3">
                          <span
                            className={cn(
                              "h-1.5 w-1.5 rounded-full",
                              active ? "bg-accent" : "bg-border-strong",
                            )}
                          />
                          {label}
                        </p>
                      );
                    })}
                  </div>
                </div>
              ) : null}
            </CardContent>
          </Card>

          <section className="space-y-3">
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-[13px] font-semibold text-ink-1">Recent tasks</h2>
              <span className="text-xs text-ink-3">{history.length} kept locally</span>
            </div>
            {history.length === 0 ? (
              <div className="rounded-xl border border-dashed border-border px-5 py-10 text-center">
                <Sparkles className="mx-auto h-5 w-5 text-ink-3" />
                <p className="mt-2 text-sm font-medium text-ink-1">
                  No tasks yet
                </p>
                <p className="mt-1 text-[13px] text-ink-3">
                  Review a request above. Finished tasks appear here and stay
                  in this browser.
                </p>
              </div>
            ) : (
              <div className="space-y-3">
                {history.map((turn, index) => (
                  <article
                    key={turn.id}
                    className="assistant-turn rounded-xl border border-border bg-surface-1"
                  >
                    <div className="border-b border-border px-4 py-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex min-w-0 items-center gap-2">
                          <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-surface-2 text-[10px] font-semibold uppercase text-ink-3">
                            {index + 1}
                          </span>
                          <p className="truncate text-[13px] font-medium text-ink-1">
                            {turn.label}
                          </p>
                        </div>
                        <div className="flex items-center gap-2">
                          {turn.status === "completed" ? (
                            <CheckCircle2 className="h-3.5 w-3.5 text-success" />
                          ) : turn.status === "failed" ? (
                            <XCircle className="h-3.5 w-3.5 text-danger" />
                          ) : (
                            <Square className="h-3.5 w-3.5 text-ink-3" />
                          )}
                          <span className="text-[11px] text-ink-3">
                            {formatRelative(turn.createdAt)}
                          </span>
                        </div>
                      </div>
                    </div>
                    <div className="px-4 py-3">
                      {turn.request.kind === "create" ? (
                        <p className="mb-2 text-[13px] leading-6 text-ink-2">
                          {turn.request.prompt}
                        </p>
                      ) : null}
                      <RunResult turn={turn} />
                      <details className="mt-3 text-xs text-ink-3">
                        <summary className="cursor-pointer select-none hover:text-ink-2">
                          Execution details
                        </summary>
                        <dl className="mt-1.5 grid gap-1 rounded-md bg-surface-2/60 px-2.5 py-2 sm:grid-cols-2">
                          <div>
                            <dt className="inline">Run ID: </dt>
                            <dd className="inline font-mono text-[11px] text-ink-2">
                              {turn.runId ?? "not assigned"}
                            </dd>
                          </div>
                          <div>
                            <dt className="inline">Provider: </dt>
                            <dd className="inline text-ink-2">
                              {turn.provider ?? "local"} / {turn.model ?? "n/a"}
                            </dd>
                          </div>
                        </dl>
                      </details>
                      {turn.status === "failed" ? (
                        <Button
                          size="sm"
                          variant="secondary"
                          className="mt-3"
                          onClick={() => void execute(turn.request)}
                        >
                          <RotateCcw className="h-3.5 w-3.5" />
                          Retry
                        </Button>
                      ) : null}
                    </div>
                  </article>
                ))}
              </div>
            )}
          </section>
        </div>

        <aside className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>Assistant setup</CardTitle>
              <CardDescription>
                The provider is configured once in Settings.
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3 text-[13px]">
              <div className="flex items-center justify-between gap-3">
                <span className="text-ink-3">Status</span>
                <Badge variant={aiEnabled ? "success" : "neutral"}>
                  {aiEnabled ? "AI enabled" : "AI off"}
                </Badge>
              </div>
              <div className="flex items-center justify-between gap-3">
                <span className="text-ink-3">Provider</span>
                <span className="font-medium text-ink-1">
                  {config.data?.ai.provider ?? "—"}
                </span>
              </div>
              <div className="flex items-center justify-between gap-3">
                <span className="text-ink-3">Model</span>
                <span className="max-w-40 truncate text-right font-medium text-ink-1">
                  {config.data?.ai.model ?? "—"}
                </span>
              </div>
              <Link
                to="/settings"
                className="inline-flex items-center gap-1 text-xs font-medium text-accent hover:underline"
              >
                Change AI settings
              </Link>
            </CardContent>
          </Card>
          <Card>
            <CardHeader>
              <CardTitle>What it can do</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2 text-xs leading-5 text-ink-3">
              <p>Summarize a saved note into three bullets.</p>
              <p>Turn an assignment brief into checklist steps.</p>
              <p>Plan a downloadable file in any supported format.</p>
              <p className="border-t border-border pt-2">
                Failed or cancelled requests stay in this local history. Raw
                provider traces are never shown.
              </p>
            </CardContent>
          </Card>
        </aside>
      </div>
    </div>
  );
}
