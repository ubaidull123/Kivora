import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  ArchiveRestore,
  ArrowDownToLine,
  Check,
  CheckCircle2,
  ChevronDown,
  CircleAlert,
  ExternalLink,
  FileText,
  History,
  Loader2,
  Pencil,
  Plus,
  RotateCcw,
  Search,
  Send,
  Sparkles,
  Square,
  Trash2,
  Wrench,
  X,
} from "lucide-react";
import {
  useCallback,
  useDeferredValue,
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
} from "react";
import { Link } from "react-router-dom";
import { toast } from "sonner";
import { ChatMarkdown } from "../components/ChatMarkdown";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Input, Select, Textarea } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";
import {
  ApiError,
  api,
  inlineDownloadUrl,
  streamChatRun,
  type Artifact,
  type ChatApprovalDecision,
  type ChatContextType,
  type ChatConversation,
  type ChatMessage,
  type ChatMessageStarted,
  type ChatMode,
  type ChatRun,
  type ChatRunEvent,
} from "../lib/api";
import { cn, formatBytes, formatRelative } from "../lib/utils";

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


function contextPayload(value: string): {
  context_type?: ChatContextType;
  context_id?: string;
} {
  if (!value) return {};
  if (value === "workspace") return { context_type: "workspace" };
  const [type, id] = value.split(":");
  if (type === "course" || type === "assignment" || type === "note") {
    return { context_type: type, context_id: id };
  }
  return {};
}

function modelName(message: ChatMessage): string {
  return message.model_label || message.model || "Model";
}

function runForMessage(runs: ChatRun[], messageId: string): ChatRun | undefined {
  return runs.find((run) => run.assistant_message_id === messageId);
}

function toolLabel(value: unknown): string {
  return typeof value === "string" ? value.replaceAll("_", " ") : "Tool";
}

function runEventRun(run: ChatRun, event: ChatRunEvent): ChatRun {
  const seq = Number(event.data.seq ?? 0);
  if (
    event.event !== "message_delta" &&
    event.event !== "message_started" &&
    !run.events.some((item) => item.seq === seq && item.event === event.event)
  ) {
    return {
      ...run,
      events: [
        ...run.events,
        {
          seq,
          event: event.event,
          data: event.data,
        },
      ].sort((a, b) => a.seq - b.seq),
    };
  }
  return run;
}

function updateConversationRun(
  conversation: ChatConversation,
  runId: string,
  update: (run: ChatRun) => ChatRun,
): ChatConversation {
  const runs = conversation.runs.map((run) =>
    run.id === runId ? update(run) : run,
  );
  return {
    ...conversation,
    runs,
    active_run:
      conversation.active_run?.id === runId
        ? update(conversation.active_run)
        : conversation.active_run,
  };
}

function ArtifactCard({ artifact }: { artifact: Artifact }) {
  return (
    <div className="mt-3 rounded-lg border border-accent/25 bg-accent-soft/35 p-3">
      <div className="flex flex-wrap items-center gap-2">
        <FileText className="h-4 w-4 text-accent" />
        <p className="min-w-0 flex-1 truncate text-sm font-medium text-ink-1">
          {artifact.title}
        </p>
        <Badge variant="success">{artifact.format.toUpperCase()}</Badge>
      </div>
      <p className="mt-1 text-xs text-ink-3">
        {formatBytes(artifact.size_bytes)} ·{" "}
        {artifact.validation?.ok === false ? "validation needs attention" : "validated"}
      </p>
      <div className="mt-2 flex flex-wrap gap-2">
        <a
          href={artifact.download_url}
          className="inline-flex h-8 items-center gap-1.5 rounded-lg bg-accent px-2.5 text-xs font-medium text-paper hover:opacity-90"
        >
          <ArrowDownToLine className="h-3.5 w-3.5" />
          Download
        </a>
        {PREVIEWABLE.has(artifact.format) ? (
          <a
            href={inlineDownloadUrl(artifact)}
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

function RunActivity({
  run,
  streaming,
}: {
  run?: ChatRun;
  streaming: boolean;
}) {
  if (!run) return null;
  const tools = new Map<
    string,
    { label: string; status: string; detail: string }
  >();
  const artifacts: Artifact[] = [];
  for (const item of run.events) {
    if (item.event === "artifact_created") {
      const artifact = item.data.artifact as Artifact | undefined;
      if (artifact?.id) artifacts.push(artifact);
    }
    if (
      item.event !== "tool_started" &&
      item.event !== "tool_progress" &&
      item.event !== "tool_completed" &&
      item.event !== "tool_failed"
    ) {
      continue;
    }
    const tool = String(item.data.tool ?? "tool");
    const current = tools.get(tool) ?? {
      label: toolLabel(tool),
      status: "running",
      detail: "",
    };
    const message =
      typeof item.data.summary === "string"
        ? item.data.summary
        : typeof item.data.message === "string"
          ? item.data.message
          : "";
    if (item.event === "tool_completed") {
      current.status = "completed";
      current.detail = message || "Completed";
    } else if (item.event === "tool_failed") {
      current.status = "failed";
      current.detail = message || "Failed";
    } else if (message) {
      current.detail = message;
    }
    tools.set(tool, current);
  }

  const hasActivity = run.plan.length > 0 || tools.size > 0 || artifacts.length > 0;
  if (!hasActivity) return null;

  return (
    <div className="mt-3 space-y-2">
      <details
        open={streaming ? true : undefined}
        className="rounded-lg border border-border bg-surface-2/35 px-3 py-2"
      >
        <summary className="cursor-pointer select-none text-xs font-medium text-ink-2">
          Activity
          {run.plan.length ? ` · ${run.plan.length} step${run.plan.length === 1 ? "" : "s"}` : ""}
          {tools.size ? ` · ${tools.size} tool${tools.size === 1 ? "" : "s"}` : ""}
        </summary>
        <div className="mt-2 space-y-2">
          {run.plan.length ? (
            <ol className="space-y-1 text-xs text-ink-3">
              {run.plan.map((step, index) => (
                <li key={`${run.id}-plan-${index}`} className="flex gap-2">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-accent/70" />
                  {step}
                </li>
              ))}
            </ol>
          ) : null}
          {[...tools.entries()].map(([key, tool]) => (
            <div
              key={`${run.id}-${key}`}
              className="flex items-start gap-2 text-xs text-ink-3"
            >
              {tool.status === "running" ? (
                <Loader2 className="mt-0.5 h-3 w-3 shrink-0 animate-spin text-accent" />
              ) : tool.status === "failed" ? (
                <CircleAlert className="mt-0.5 h-3 w-3 shrink-0 text-danger" />
              ) : (
                <CheckCircle2 className="mt-0.5 h-3 w-3 shrink-0 text-success" />
              )}
              <span>
                <span className="font-medium text-ink-2">{tool.label}</span>
                {tool.detail ? <span> · {tool.detail}</span> : null}
              </span>
            </div>
          ))}
        </div>
      </details>
      {artifacts.map((artifact) => (
        <ArtifactCard key={artifact.id} artifact={artifact} />
      ))}
    </div>
  );
}

function pendingApprovalActions(run?: ChatRun): Array<Record<string, unknown>> {
  if (!run || run.status !== "awaiting_approval") return [];
  const pending = run.result?.pending_approval;
  return Array.isArray(pending)
    ? pending.filter(
        (item): item is Record<string, unknown> =>
          typeof item === "object" && item !== null,
      )
    : [];
}

function ApprovalCard({
  run,
  onDecision,
  busy,
}: {
  run: ChatRun;
  onDecision: (decisions: ChatApprovalDecision[]) => void;
  busy: boolean;
}) {
  const actions = pendingApprovalActions(run);
  if (!actions.length) return null;
  return (
    <div className="mt-3 rounded-lg border border-warn/30 bg-warn-soft/50 p-3">
      <div className="flex items-start gap-2">
        <CircleAlert className="mt-0.5 h-4 w-4 shrink-0 text-warn" />
        <div className="min-w-0">
          <p className="text-xs font-semibold text-ink-1">Approval needed</p>
          <p className="mt-1 text-xs leading-5 text-ink-2">
            The Agent wants to change your workspace or create a file.
          </p>
        </div>
      </div>
      <div className="mt-2 space-y-1.5">
        {actions.map((action, index) => {
          const args =
            typeof action.args === "object" && action.args !== null
              ? JSON.stringify(action.args)
              : "";
          return (
            <div
              key={`${run.id}-approval-${index}`}
              className="rounded-md bg-surface-1/70 px-2.5 py-2"
            >
              <p className="text-xs font-medium text-ink-1">
                {typeof action.label === "string"
                  ? action.label
                  : String(action.name ?? "Tool")}
              </p>
              {args ? (
                <p className="mt-0.5 break-words font-mono text-[10px] leading-4 text-ink-3">
                  {args.slice(0, 280)}
                </p>
              ) : null}
            </div>
          );
        })}
      </div>
      <div className="mt-2 flex flex-wrap gap-2">
        <Button
          size="sm"
          onClick={() => onDecision(actions.map(() => ({ type: "approve" })))}
          disabled={busy}
        >
          {busy ? <Spinner /> : <CheckCircle2 className="h-3.5 w-3.5" />}
          Approve
        </Button>
        <Button
          size="sm"
          variant="secondary"
          onClick={() =>
            onDecision(
              actions.map(() => ({
                type: "reject",
                message:
                  "The user rejected this action. Do not retry it unless the user asks again.",
              })),
            )
          }
          disabled={busy}
        >
          Reject
        </Button>
      </div>
    </div>
  );
}

function MessageBubble({
  message,
  run,
  streaming,
  onRetry,
  retrying,
  onApproval,
  approving,
}: {
  message: ChatMessage;
  run?: ChatRun;
  streaming: boolean;
  onRetry?: () => void;
  retrying: boolean;
  onApproval?: (decisions: ChatApprovalDecision[]) => void;
  approving: boolean;
}) {
  const isAssistant = message.role === "assistant";
  const failed = ["failed", "interrupted"].includes(message.status);
  return (
    <article
      className={cn(
        "min-w-0",
        isAssistant ? "mr-auto max-w-[94%] sm:max-w-[88%]" : "ml-auto max-w-[92%] sm:max-w-[80%]",
      )}
    >
      <div
        className={cn(
          "rounded-xl px-3.5 py-3",
          isAssistant
            ? "border border-border bg-surface-1"
            : "bg-accent-soft/55 text-ink-1",
        )}
      >
        {!isAssistant ? (
          <p className="whitespace-pre-wrap text-[13px] leading-6">{message.content}</p>
        ) : message.content ? (
          <ChatMarkdown>{message.content}</ChatMarkdown>
        ) : streaming ? (
          <p className="flex items-center gap-2 text-xs text-ink-3">
            <Loader2 className="h-3.5 w-3.5 animate-spin text-accent" />
            Thinking
          </p>
        ) : failed ? (
          <p className="text-xs text-danger">
            {message.error_message ?? "This reply did not complete."}
          </p>
        ) : null}
        {isAssistant && failed && message.content ? (
          <p className="mt-3 border-t border-danger/20 pt-2 text-xs text-danger">
            {message.error_message ?? "This reply did not complete."}
          </p>
        ) : null}
        {isAssistant ? (
          <RunActivity run={run} streaming={streaming} />
        ) : null}
        {isAssistant && run && onApproval ? (
          <ApprovalCard run={run} onDecision={onApproval} busy={approving} />
        ) : null}
      </div>
      <div
        className={cn(
          "mt-1.5 flex flex-wrap items-center gap-2 text-[10px] text-ink-3",
          isAssistant ? "justify-start" : "justify-end",
        )}
      >
        {!isAssistant ? (
          <>
            <span>{message.mode === "work" ? "Work" : "Ask"}</span>
            {message.context_label ? <span>· {message.context_label}</span> : null}
          </>
        ) : (
          <>
            <span>{modelName(message)}</span>
            <span>·</span>
            <span>{message.status}</span>
            {message.error_code === "cancelled" ? <span>· cancelled</span> : null}
          </>
        )}
        {isAssistant && failed && onRetry ? (
          <button
            type="button"
            onClick={onRetry}
            disabled={retrying || streaming}
            className="inline-flex items-center gap-1 font-medium text-accent hover:underline disabled:opacity-50"
          >
            <RotateCcw className="h-3 w-3" />
            Retry
          </button>
        ) : null}
      </div>
    </article>
  );
}


interface ContextOption {
  value: string;
  label: string;
}

interface ContextGroup {
  label: string;
  items: ContextOption[];
}

function ContextPicker({
  value,
  selectedLabel,
  groups,
  disabled,
  onChange,
}: {
  value: string;
  selectedLabel: string | null;
  groups: ContextGroup[];
  disabled: boolean;
  onChange: (value: string) => void;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const rootRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;
    const onPointer = (event: PointerEvent) => {
      if (!rootRef.current?.contains(event.target as Node)) setOpen(false);
    };
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    document.addEventListener("pointerdown", onPointer);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onPointer);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const needle = query.trim().toLowerCase();
  const filtered = groups
    .map((group) => ({
      ...group,
      items: group.items.filter(
        (item) => !needle || item.label.toLowerCase().includes(needle),
      ),
    }))
    .filter((group) => group.items.length > 0);

  function choose(next: string) {
    onChange(next);
    setOpen(false);
    setQuery("");
  }

  return (
    <div ref={rootRef} className="relative min-w-0">
      <button
        type="button"
        aria-label={`Workspace context: ${selectedLabel ?? "No context"}`}
        aria-haspopup="listbox"
        aria-expanded={open}
        disabled={disabled}
        onClick={() => setOpen((current) => !current)}
        className="inline-flex h-7 max-w-52 items-center gap-1.5 rounded-lg border border-border bg-surface-1 px-2 text-[11px] text-ink-2 hover:bg-surface-2 disabled:cursor-not-allowed disabled:opacity-50"
      >
        <span className="max-w-40 truncate">
          {selectedLabel ?? "No context"}
        </span>
        <ChevronDown className="h-3 w-3 shrink-0 text-ink-3" />
      </button>
      {open ? (
        <div className="absolute bottom-full left-0 z-40 mb-2 w-[min(22rem,calc(100vw-2rem))] overflow-hidden rounded-xl border border-border bg-surface-1 shadow-xl">
          <div className="border-b border-border p-2">
            <div className="relative">
              <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-3" />
              <input
                autoFocus
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter") event.preventDefault();
                }}
                aria-label="Search context"
                placeholder="Search courses, assignments, notes"
                className="h-8 w-full rounded-lg border border-border bg-surface-1 pl-8 pr-2 text-[12px] text-ink-1 placeholder:text-ink-3 focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
              />
            </div>
          </div>
          <div
            role="listbox"
            aria-label="Context options"
            className="max-h-64 overflow-y-auto p-1"
          >
            {filtered.length ? (
              filtered.map((group) => (
                <div key={group.label}>
                  <p className="px-2 pb-1 pt-2 text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-3">
                    {group.label}
                  </p>
                  {group.items.map((item) => {
                    const selected = item.value === value;
                    return (
                      <button
                        key={item.value || "none"}
                        type="button"
                        role="option"
                        aria-selected={selected}
                        onClick={() => choose(item.value)}
                        className={cn(
                          "flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-[12px]",
                          selected
                            ? "bg-accent-soft text-accent"
                            : "text-ink-2 hover:bg-surface-2 hover:text-ink-1",
                        )}
                      >
                        <span className="min-w-0 flex-1 truncate">
                          {item.label}
                        </span>
                        {selected ? <Check className="h-3 w-3 shrink-0" /> : null}
                      </button>
                    );
                  })}
                </div>
              ))
            ) : (
              <p className="px-3 py-4 text-center text-xs text-ink-3">
                No matching context.
              </p>
            )}
          </div>
        </div>
      ) : null}
    </div>
  );
}

export default function AssistantPage() {
  const queryClient = useQueryClient();
  const config = useQuery({ queryKey: ["config"], queryFn: api.config });
  const courses = useQuery({ queryKey: ["courses"], queryFn: api.courses });
  const assignments = useQuery({
    queryKey: ["assignments"],
    queryFn: () => api.assignments(),
  });
  const notes = useQuery({
    queryKey: ["notes", { limit: 100 }],
    queryFn: () => api.notes({ limit: 100 }),
  });
  const [activeId, setActiveId] = useState<string | null>(null);
  const [newDraft, setNewDraft] = useState(false);
  const [search, setSearch] = useState("");
  const deferredSearch = useDeferredValue(search);
  const [archived, setArchived] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [modeOverride, setModeOverride] = useState<ChatMode | null>(null);
  const [requestedModelId, setRequestedModelId] = useState("");
  const [contextValueState, setContextValueState] = useState("");
  const [draft, setDraft] = useState("");
  const [renaming, setRenaming] = useState(false);
  const [titleDraft, setTitleDraft] = useState("");
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [requesting, setRequesting] = useState(false);
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [retryingId, setRetryingId] = useState<string | null>(null);
  const [approvingRunId, setApprovingRunId] = useState<string | null>(null);
  const streamControllerRef = useRef<AbortController | null>(null);
  const connectedRunRef = useRef<string | null>(null);
  const failedRunsRef = useRef<Set<string>>(new Set());

  const conversations = useQuery({
    queryKey: ["agent-conversations", { q: deferredSearch, archived }],
    queryFn: () =>
      api.agentConversations({
        q: deferredSearch.trim() || undefined,
        archived,
      }),
  });
  const rows = conversations.data?.conversations ?? [];
  const selectedId =
    activeId ?? (newDraft ? null : (rows[0]?.id ?? null));
  const conversation = useQuery({
    queryKey: ["agent-conversation", selectedId],
    queryFn: () => api.agentConversation(selectedId as string),
    enabled: Boolean(selectedId),
  });
  const capabilities = useQuery({
    queryKey: ["agent-capabilities"],
    queryFn: api.agentCapabilities,
  });

  const models = useMemo(() => {
    const configured = config.data?.ai.chat_models ?? [];
    if (configured.length) return configured;
    const fallback = config.data?.ai.model;
    return fallback
      ? [{ id: "default", label: fallback, model: fallback }]
      : [];
  }, [config.data]);
  const preferredModelId = config.data?.ai.default_chat_model;
  const modelId =
    requestedModelId && models.some((item) => item.id === requestedModelId)
      ? requestedModelId
      : preferredModelId &&
          models.some((item) => item.id === preferredModelId)
        ? preferredModelId
        : (models[0]?.id ?? "");
  const selectedModel = models.find((item) => item.id === modelId) ?? models[0];
  const selectedContextLabel =
    contextValueState === "workspace"
      ? "Workspace overview"
      : contextValueState.startsWith("course:")
        ? courses.data?.find((item) => item.id === contextValueState.slice(7))?.name
        : contextValueState.startsWith("assignment:")
          ? assignments.data?.find(
              (item) => item.id === contextValueState.slice(11),
            )?.title
          : contextValueState.startsWith("note:")
            ? notes.data?.find((item) => item.id === contextValueState.slice(5))
                ?.title
            : null;
  const contextGroups = useMemo<ContextGroup[]>(
    () =>
      [
        {
          label: "Global",
          items: [
            { value: "", label: "No context" },
            { value: "workspace", label: "Workspace overview" },
          ],
        },
        {
          label: "Courses",
          items: (courses.data ?? []).map((course) => ({
            value: `course:${course.id}`,
            label: course.name,
          })),
        },
        {
          label: "Assignments",
          items: (assignments.data ?? []).map((assignment) => ({
            value: `assignment:${assignment.id}`,
            label: `${assignment.course_name} · ${assignment.title}`,
          })),
        },
        {
          label: "Notes",
          items: (notes.data ?? []).map((note) => ({
            value: `note:${note.id}`,
            label: note.title,
          })),
        },
      ].filter((group) => group.items.length > 0),
    [assignments.data, courses.data, notes.data],
  );
  const aiEnabled = Boolean(config.data?.ai.enabled);
  const streaming = Boolean(activeRunId);
  const messages = conversation.data?.messages ?? [];
  const runs = conversation.data?.runs ?? [];
  const lastUserMessage = [...messages]
    .reverse()
    .find((message) => message.role === "user");
  const mode = modeOverride ?? lastUserMessage?.mode ?? "ask";
  const headerContextLabel =
    selectedContextLabel ?? lastUserMessage?.context_label ?? null;

  const patchAssistant = useCallback(
    (
      conversationId: string,
      messageId: string,
      update: (message: ChatMessage) => ChatMessage,
    ) => {
      queryClient.setQueryData<ChatConversation>(
        ["agent-conversation", conversationId],
        (current) =>
          current
            ? {
                ...current,
                messages: current.messages.map((message) =>
                  message.id === messageId ? update(message) : message,
                ),
              }
            : current,
      );
    },
    [queryClient],
  );

  const handleRunEvent = useCallback(
    (conversationId: string, event: ChatRunEvent) => {
      const data = event.data;
      const runId = String(data.run_id ?? "");
      const assistantId = String(data.message_id ?? "");
      if (event.event === "message_started" && assistantId) {
        patchAssistant(conversationId, assistantId, (message) => ({
          ...message,
          content: "",
          status: "streaming",
        }));
        return;
      }
      if (event.event === "message_delta" && assistantId) {
        const text = String(data.text ?? "");
        patchAssistant(conversationId, assistantId, (message) => ({
          ...message,
          content: `${message.content}${text}`,
          status: "streaming",
        }));
        return;
      }
      if (event.event === "status_changed" && runId) {
        queryClient.setQueryData<ChatConversation>(
          ["agent-conversation", conversationId],
          (current) =>
            current
              ? updateConversationRun(current, runId, (run) => ({
                  ...run,
                  status: String(data.status ?? run.status),
                  plan: Array.isArray(data.plan)
                    ? data.plan.map((item) => String(item))
                    : run.plan,
                }))
              : current,
        );
        return;
      }
      if (
        [
          "tool_started",
          "tool_progress",
          "tool_completed",
          "tool_failed",
          "artifact_created",
          "usage_updated",
        ].includes(event.event) &&
        runId
      ) {
        queryClient.setQueryData<ChatConversation>(
          ["agent-conversation", conversationId],
          (current) =>
            current
              ? updateConversationRun(current, runId, (run) =>
                  runEventRun(run, event),
                )
              : current,
        );
        return;
      }
      if (event.event === "approval_required") {
        if (runId) {
          const actions = Array.isArray(data.actions)
            ? data.actions.filter(
                (item): item is Record<string, unknown> =>
                  typeof item === "object" && item !== null,
              )
            : [];
          queryClient.setQueryData<ChatConversation>(
            ["agent-conversation", conversationId],
            (current) =>
              current
                ? updateConversationRun(current, runId, (run) => ({
                    ...run,
                    status: "awaiting_approval",
                    result: { ...run.result, pending_approval: actions },
                  }))
                : current,
          );
          if (assistantId) {
            patchAssistant(conversationId, assistantId, (message) => ({
              ...message,
              status: "awaiting_approval",
            }));
          }
        }
        connectedRunRef.current = null;
        setActiveRunId(null);
        toast.info("The Agent is waiting for approval");
        return;
      }
      if (event.event === "message_completed") {
        const content = String(data.content ?? "");
        if (assistantId) {
          patchAssistant(conversationId, assistantId, (message) => ({
            ...message,
            content,
            status: "completed",
            error_code: null,
            error_message: null,
          }));
        }
        if (runId) {
          queryClient.setQueryData<ChatConversation>(
            ["agent-conversation", conversationId],
            (current) =>
              current
                ? {
                    ...updateConversationRun(current, runId, (run) => ({
                      ...run,
                      status: "completed",
                      result:
                        typeof data.result === "object" && data.result !== null
                          ? (data.result as Record<string, unknown>)
                          : run.result,
                    })),
                    active_run: null,
                  }
                : current,
          );
        }
        connectedRunRef.current = null;
        setActiveRunId(null);
        void queryClient.invalidateQueries({
          queryKey: ["agent-conversation", conversationId],
        });
        void queryClient.invalidateQueries({ queryKey: ["agent-conversations"] });
        return;
      }
      if (event.event === "message_failed") {
        const content = String(data.content ?? "");
        if (assistantId) {
          patchAssistant(conversationId, assistantId, (message) => ({
            ...message,
            content,
            status: "failed",
            error_code: String(data.code ?? "failed"),
            error_message: String(data.message ?? "The reply did not complete."),
          }));
        }
        if (runId) {
          queryClient.setQueryData<ChatConversation>(
            ["agent-conversation", conversationId],
            (current) =>
              current
                ? {
                    ...updateConversationRun(current, runId, (run) => ({
                      ...run,
                      status: "failed",
                      error_code: String(data.code ?? "failed"),
                      error_message: String(data.message ?? "The reply did not complete."),
                    })),
                    active_run: null,
                  }
                : current,
          );
        }
        connectedRunRef.current = null;
        setActiveRunId(null);
        toast.error("The Agent could not complete that reply", {
          description: String(data.message ?? "Try again or change the model."),
        });
        return;
      }
      if (event.event === "generation_cancelled") {
        const content = String(data.content ?? "");
        if (assistantId) {
          patchAssistant(conversationId, assistantId, (message) => ({
            ...message,
            content,
            status: "cancelled",
            error_code: "cancelled",
            error_message: "Generation cancelled.",
          }));
        }
        if (runId) {
          queryClient.setQueryData<ChatConversation>(
            ["agent-conversation", conversationId],
            (current) =>
              current
                ? {
                    ...updateConversationRun(current, runId, (run) => ({
                      ...run,
                      status: "cancelled",
                    })),
                    active_run: null,
                  }
                : current,
          );
        }
        connectedRunRef.current = null;
        setActiveRunId(null);
        toast.info("Reply cancelled");
      }
    },
    [patchAssistant, queryClient],
  );

  const connectRun = useCallback(
    async (conversationId: string, runId: string, assistantId: string) => {
      if (connectedRunRef.current === runId) return;
      if (failedRunsRef.current.has(runId)) return;
      connectedRunRef.current = runId;
      const controller = new AbortController();
      streamControllerRef.current = controller;
      setActiveRunId(runId);
      try {
        await streamChatRun(
          runId,
          (event) => handleRunEvent(conversationId, event),
          controller.signal,
          0,
        );
      } catch (error) {
        if (controller.signal.aborted) return;
        if (!(error instanceof DOMException && error.name === "AbortError")) {
          failedRunsRef.current.add(runId);
          connectedRunRef.current = null;
          setActiveRunId(null);
          patchAssistant(conversationId, assistantId, (message) => ({
            ...message,
            status: "failed",
            error_code: "connection_lost",
            error_message:
              "The live connection was lost. Reopen the conversation to check the saved result.",
          }));
          toast.error("The Agent connection was lost", {
            description: "Reopen this conversation to retry or check the saved result.",
          });
        }
      } finally {
        if (streamControllerRef.current === controller) {
          streamControllerRef.current = null;
        }
      }
    },
    [handleRunEvent, patchAssistant],
  );

  const activeConversationId = conversation.data?.id;
  const persistedActiveRun = conversation.data?.active_run;
  useEffect(() => {
    if (
      !persistedActiveRun ||
      !activeConversationId ||
      !persistedActiveRun.assistant_message_id ||
      persistedActiveRun.status === "awaiting_approval"
    ) {
      return;
    }
    if (connectedRunRef.current === persistedActiveRun.id) return;
    void connectRun(
      activeConversationId,
      persistedActiveRun.id,
      persistedActiveRun.assistant_message_id,
    );
  }, [activeConversationId, connectRun, persistedActiveRun]);

  function applyStarted(conversationId: string, started: ChatMessageStarted) {
    queryClient.setQueryData<ChatConversation>(
      ["agent-conversation", conversationId],
      (current) => {
        const base: ChatConversation =
          current ?? {
            ...started.conversation,
            messages: [],
            runs: [],
            active_run: null,
          };
        const existing = new Set(base.messages.map((message) => message.id));
        const newMessages = [started.user_message, started.assistant_message].filter(
          (message) => !existing.has(message.id),
        );
        return {
          ...base,
          ...started.conversation,
          messages: [...base.messages, ...newMessages],
          runs: [
            started.run,
            ...base.runs.filter((run) => run.id !== started.run.id),
          ],
          active_run: started.run,
        };
      },
    );
    void queryClient.invalidateQueries({ queryKey: ["agent-conversations"] });
  }

  async function sendMessage() {
    const content = draft.trim();
    if (!content || requesting || streaming || !aiEnabled) return;
    setRequesting(true);
    try {
      let conversationId = selectedId;
      if (!conversationId) {
        const created = await api.createAgentConversation();
        conversationId = created.id;
        setActiveId(conversationId);
        setNewDraft(false);
        queryClient.setQueryData<ChatConversation>(
          ["agent-conversation", conversationId],
          {
            ...created,
            messages: [],
            runs: [],
            active_run: null,
          },
        );
      }
      const started = await api.sendAgentMessage(conversationId, {
        content,
        mode,
        model_id: selectedModel?.id,
        ...contextPayload(contextValueState),
      });
      applyStarted(conversationId, started);
      setDraft("");
      setShowHistory(false);
      void connectRun(
        conversationId,
        started.run.id,
        started.assistant_message.id,
      );
    } catch (error) {
      const detail = error instanceof ApiError ? error.message : "Try again.";
      toast.error("Could not start the Agent", { description: detail });
    } finally {
      setRequesting(false);
    }
  }

  async function retryMessage(messageId: string) {
    if (!selectedId || streaming) return;
    setRetryingId(messageId);
    try {
      const started = await api.retryAgentMessage(selectedId, messageId);
      applyStarted(selectedId, started);
      void connectRun(selectedId, started.run.id, started.assistant_message.id);
    } catch (error) {
      toast.error("Could not retry that reply", {
        description: error instanceof ApiError ? error.message : "Try again.",
      });
    } finally {
      setRetryingId(null);
    }
  }

  async function decideRun(
    run: ChatRun,
    decisions: ChatApprovalDecision[],
  ) {
    if (!selectedId || !run.assistant_message_id) return;
    setApprovingRunId(run.id);
    try {
      await api.approveAgentRun(run.id, decisions);
      failedRunsRef.current.delete(run.id);
      connectedRunRef.current = null;
      queryClient.setQueryData<ChatConversation>(
        ["agent-conversation", selectedId],
        (current) =>
          current
            ? updateConversationRun(current, run.id, (item) => ({
                ...item,
                status: "running",
              }))
            : current,
      );
      await connectRun(selectedId, run.id, run.assistant_message_id);
    } catch (error) {
      toast.error("Could not continue the Agent", {
        description: error instanceof ApiError ? error.message : "Try again.",
      });
    } finally {
      setApprovingRunId(null);
    }
  }

  const rename = useMutation({
    mutationFn: (title: string) =>
      api.updateAgentConversation(selectedId as string, { title }),
    onSuccess: (updated) => {
      setRenaming(false);
      queryClient.setQueryData<ChatConversation>(
        ["agent-conversation", selectedId],
        (current) => (current ? { ...current, ...updated } : current),
      );
      void queryClient.invalidateQueries({ queryKey: ["agent-conversations"] });
      toast.success("Conversation renamed");
    },
    onError: (error: Error) =>
      toast.error("Could not rename the conversation", {
        description: error.message,
      }),
  });

  const archive = useMutation({
    mutationFn: (next: boolean) =>
      api.updateAgentConversation(selectedId as string, { archived: next }),
    onSuccess: () => {
      setActiveId(null);
      setNewDraft(false);
      setRenaming(false);
      void queryClient.invalidateQueries({ queryKey: ["agent-conversations"] });
      toast.success(archived ? "Conversation restored" : "Conversation archived");
    },
    onError: (error: Error) =>
      toast.error("Could not archive the conversation", {
        description: error.message,
      }),
  });

  const remove = useMutation({
    mutationFn: () => api.deleteAgentConversation(selectedId as string),
    onSuccess: () => {
      setDeleteOpen(false);
      setActiveId(null);
      setNewDraft(false);
      queryClient.removeQueries({ queryKey: ["agent-conversation"] });
      void queryClient.invalidateQueries({ queryKey: ["agent-conversations"] });
      toast.success("Conversation deleted");
    },
    onError: (error: Error) =>
      toast.error("Could not delete the conversation", {
        description: error.message,
      }),
  });

  function selectConversation(id: string) {
    if (streaming) return;
    setActiveId(id);
    setNewDraft(false);
    setRequestedModelId("");
    setModeOverride(null);
    setContextValueState("");
    setRenaming(false);
    setDraft("");
    setShowHistory(false);
  }

  function newConversation() {
    if (streaming) return;
    setActiveId(null);
    setNewDraft(true);
    setRequestedModelId("");
    setModeOverride(null);
    setContextValueState("");
    setRenaming(false);
    setDraft("");
    setDeleteOpen(false);
    setShowHistory(false);
  }

  function submitRename(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const title = titleDraft.trim();
    if (!title || !selectedId) return;
    rename.mutate(title);
  }

  const conversationPanel = (
    <div className="space-y-3">
      <div className="flex gap-2">
        <div className="relative min-w-0 flex-1">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-3" />
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search conversations"
            aria-label="Search conversations"
            className="h-8 w-full rounded-lg border border-border bg-surface-1 pl-8 pr-2 text-[12px] text-ink-1 placeholder:text-ink-3 focus:border-accent focus:outline-none focus:ring-2 focus:ring-accent/15"
          />
        </div>
        <Button
          size="sm"
          variant="secondary"
          onClick={newConversation}
          disabled={streaming}
          aria-label="New conversation"
        >
          <Plus className="h-3.5 w-3.5" />
        </Button>
      </div>
      <div className="flex items-center justify-between">
        <p className="text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-3">
          {archived ? "Archived" : "History"}
        </p>
        <button
          type="button"
          onClick={() => {
            setArchived((current) => !current);
            setActiveId(null);
            setNewDraft(false);
            setShowHistory(false);
          }}
          className="inline-flex items-center gap-1 text-[10px] font-medium text-ink-3 hover:text-ink-1"
        >
          {archived ? <ArchiveRestore className="h-3 w-3" /> : <Archive className="h-3 w-3" />}
          {archived ? "Active" : "Archived"}
        </button>
      </div>
      {conversations.isPending ? (
        <div className="flex items-center gap-2 px-2 py-4 text-xs text-ink-3">
          <Spinner /> Loading history
        </div>
      ) : rows.length ? (
        <div className="space-y-0.5">
          {rows.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => selectConversation(item.id)}
              disabled={streaming && selectedId !== item.id}
              className={cn(
                "w-full rounded-lg px-2.5 py-2 text-left transition-colors disabled:opacity-50",
                item.id === selectedId
                  ? "bg-accent-soft/70 text-ink-1"
                  : "text-ink-2 hover:bg-surface-2",
              )}
            >
              <span className="flex items-center gap-2">
                <span className="min-w-0 flex-1 truncate text-[12px] font-medium">
                  {item.title}
                </span>
                <span className="shrink-0 text-[10px] text-ink-3">
                  {formatRelative(item.updated_at)}
                </span>
              </span>
              {item.preview ? (
                <span className="mt-0.5 block truncate text-[11px] text-ink-3">
                  {item.preview}
                </span>
              ) : null}
            </button>
          ))}
        </div>
      ) : (
        <p className="rounded-lg border border-dashed border-border px-3 py-5 text-center text-xs text-ink-3">
          {search
            ? "No conversations match that search."
            : archived
              ? "No archived conversations."
              : "No conversations yet."}
        </p>
      )}
    </div>
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-ink-3">
            Library · Agent
          </p>
          <h1 className="mt-1 text-[26px] font-semibold leading-tight tracking-[-0.025em] text-ink-1">
            Agent
          </h1>
          <p className="mt-1 max-w-2xl text-[13px] leading-6 text-ink-2">
            Ask a question, or switch to Work to let the Agent use your workspace
            and create a real file.
          </p>
        </div>
        <div className="flex gap-2 lg:hidden">
          <Button variant="secondary" onClick={() => setShowHistory((v) => !v)}>
            <History className="h-4 w-4" />
            Conversations
          </Button>
          <Button onClick={newConversation} disabled={streaming}>
            <Plus className="h-4 w-4" />
            New
          </Button>
        </div>
      </div>

      {!aiEnabled ? (
        <div className="rounded-xl border border-warn/25 bg-warn-soft/60 px-4 py-3 text-sm text-warn">
          AI is off. Enable a provider and pin a model in{" "}
          <Link to="/settings" className="font-medium underline">
            Settings
          </Link>{" "}
          to use the Agent. Your workspace still works normally.
        </div>
      ) : null}

      {showHistory ? (
        <div className="rounded-xl border border-border bg-surface-1 p-3 lg:hidden">
          {conversationPanel}
        </div>
      ) : null}

      <div className="grid gap-4 lg:grid-cols-[250px_minmax(0,1fr)]">
        <aside className="hidden self-start rounded-xl border border-border bg-surface-1 p-3 lg:sticky lg:top-20 lg:block">
          {conversationPanel}
          <div className="mt-4 border-t border-border pt-3 text-[10px] leading-5 text-ink-3">
            {capabilities.data?.tools.length ?? 4} built-in tools ·{" "}
            {capabilities.data?.external_integrations
              ? "external integrations on"
              : "local only"}
          </div>
        </aside>

        <section className="flex min-h-[560px] min-w-0 flex-col overflow-hidden rounded-xl border border-border bg-surface-1">
          <header className="flex flex-wrap items-center justify-between gap-2 border-b border-border px-4 py-3">
            <div className="min-w-0">
              {renaming && selectedId ? (
                <form onSubmit={submitRename} className="flex items-center gap-1.5">
                  <Input
                    aria-label="Conversation title"
                    value={titleDraft}
                    onChange={(event) => setTitleDraft(event.target.value)}
                    maxLength={160}
                    className="h-8 max-w-64"
                    autoFocus
                  />
                  <Button type="submit" size="sm" disabled={rename.isPending || !titleDraft.trim()}>
                    Save
                  </Button>
                  <Button
                    type="button"
                    size="sm"
                    variant="ghost"
                    onClick={() => setRenaming(false)}
                  >
                    <X className="h-3.5 w-3.5" />
                  </Button>
                </form>
              ) : (
                <div className="flex items-center gap-2">
                  <h2 className="truncate text-[14px] font-semibold text-ink-1">
                    {conversation.data?.title ?? "New conversation"}
                  </h2>
                  {conversation.data ? (
                    <button
                      type="button"
                      aria-label="Rename conversation"
                      onClick={() => {
                        setTitleDraft(conversation.data?.title ?? "");
                        setRenaming(true);
                      }}
                      className="rounded p-1 text-ink-3 hover:bg-surface-2 hover:text-ink-1"
                    >
                      <Pencil className="h-3 w-3" />
                    </button>
                  ) : null}
                </div>
              )}
              <div className="mt-1 flex flex-wrap items-center gap-1.5 text-[10px] text-ink-3">
                <Badge variant={mode === "work" ? "accent" : "neutral"}>
                  {mode === "work" ? "Work" : "Ask"}
                </Badge>
                <span>{selectedModel?.label ?? "No model"}</span>
                {headerContextLabel ? (
                  <>
                    <span>·</span>
                    <span>{headerContextLabel}</span>
                  </>
                ) : null}
              </div>
            </div>
            {conversation.data ? (
              <div className="flex items-center gap-1">
                <Button
                  size="sm"
                  variant="ghost"
                  aria-label={conversation.data?.archived ? "Restore conversation" : "Archive conversation"}
                  onClick={() => archive.mutate(!conversation.data?.archived)}
                  disabled={streaming || archive.isPending}
                >
                  {conversation.data?.archived ? (
                    <ArchiveRestore className="h-3.5 w-3.5" />
                  ) : (
                    <Archive className="h-3.5 w-3.5" />
                  )}
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  aria-label="Delete conversation"
                  onClick={() => setDeleteOpen(true)}
                  disabled={streaming || remove.isPending}
                >
                  <Trash2 className="h-3.5 w-3.5" />
                </Button>
              </div>
            ) : null}
          </header>

          <div className="flex-1 space-y-4 overflow-y-auto px-4 py-5">
            {conversation.isPending && selectedId ? (
              <div className="flex items-center justify-center gap-2 py-16 text-xs text-ink-3">
                <Spinner /> Loading conversation
              </div>
            ) : messages.length ? (
              messages.map((message) => (
                <MessageBubble
                  key={message.id}
                  message={message}
                  run={runForMessage(runs, message.id)}
                  streaming={
                    message.role === "assistant" &&
                    message.status === "streaming" &&
                    Boolean(activeRunId)
                  }
                  onRetry={
                    message.role === "assistant" &&
                    ["failed", "interrupted", "cancelled"].includes(message.status)
                      ? () => void retryMessage(message.id)
                      : undefined
                  }
                  retrying={retryingId === message.id}
                  onApproval={
                    message.role === "assistant" &&
                    runForMessage(runs, message.id)?.status ===
                      "awaiting_approval"
                      ? (decisions) => {
                          const run = runForMessage(runs, message.id);
                          if (run) void decideRun(run, decisions);
                        }
                      : undefined
                  }
                  approving={approvingRunId === runForMessage(runs, message.id)?.id}
                />
              ))
            ) : (
              <div className="flex min-h-72 flex-col items-center justify-center px-4 text-center">
                <span className="flex h-10 w-10 items-center justify-center rounded-full bg-accent-soft text-accent">
                  <Sparkles className="h-5 w-5" />
                </span>
                <p className="mt-3 text-sm font-medium text-ink-1">
                  {selectedId ? "Start the conversation" : "A quiet work assistant"}
                </p>
                <p className="mt-1 max-w-md text-[13px] leading-6 text-ink-3">
                  Ask for an explanation, or switch to Work to search your
                  workspace, summarize a note, break down an assignment, or
                  create a validated file.
                </p>
              </div>
            )}
            {streaming && messages.length === 0 ? (
              <div className="flex items-center gap-2 text-xs text-ink-3">
                <Loader2 className="h-3.5 w-3.5 animate-spin text-accent" />
                Connecting to the Agent
              </div>
            ) : null}
          </div>

          <div className="border-t border-border px-3 pb-3 pt-2">
            {selectedContextLabel ? (
              <div className="mb-2 flex flex-wrap items-center gap-1.5">
                <span className="rounded-full bg-accent-soft px-2 py-0.5 text-[10px] font-medium text-accent">
                  Context: {selectedContextLabel}
                </span>
                <button
                  type="button"
                  onClick={() => setContextValueState("")}
                  aria-label="Clear context"
                  className="rounded-full p-0.5 text-ink-3 hover:bg-surface-2 hover:text-ink-1"
                >
                  <X className="h-3 w-3" />
                </button>
              </div>
            ) : null}
            <div className="mb-2 flex flex-wrap items-center gap-1.5">
              <span className="inline-flex rounded-lg bg-surface-2 p-0.5">
                {(["ask", "work"] as const).map((item) => (
                  <button
                    key={item}
                    type="button"
                    aria-pressed={mode === item}
                    onClick={() => setModeOverride(item)}
                    disabled={streaming}
                    className={cn(
                      "inline-flex h-7 items-center gap-1.5 rounded-md px-2.5 text-[11px] font-medium transition-colors",
                      mode === item
                        ? "bg-surface-1 text-ink-1 shadow-sm"
                        : "text-ink-3 hover:text-ink-1",
                    )}
                  >
                    {item === "ask" ? <Sparkles className="h-3 w-3" /> : <Wrench className="h-3 w-3" />}
                    {item === "ask" ? "Ask" : "Work"}
                  </button>
                ))}
              </span>
              <span className="text-[10px] text-ink-3">
                {mode === "ask"
                  ? "Read-only answers"
                  : "Can use workspace tools and create files"}
              </span>
            </div>
            <form
              onSubmit={(event) => {
                event.preventDefault();
                void sendMessage();
              }}
              className="rounded-xl border border-border bg-surface-1 p-1.5 focus-within:border-accent focus-within:ring-2 focus-within:ring-accent/15"
            >
              <Textarea
                aria-label="Message the Agent"
                value={draft}
                onChange={(event) => setDraft(event.target.value)}
                onKeyDown={(event) => {
                  if (event.key === "Enter" && !event.shiftKey) {
                    event.preventDefault();
                    void sendMessage();
                  }
                }}
                rows={3}
                maxLength={20_000}
                placeholder={
                  mode === "ask"
                    ? "Ask about a concept, note, assignment, or course…"
                    : "Describe the task or file you need…"
                }
                disabled={!aiEnabled || streaming}
                className="min-h-20 resize-none border-0 bg-transparent px-2 py-1.5 focus:ring-0"
              />
              <div className="flex flex-wrap items-center justify-between gap-2 px-1 pt-1">
                <div className="flex min-w-0 flex-wrap items-center gap-1.5">
                  <Select
                    aria-label="Chat model"
                    value={selectedModel?.id ?? ""}
                    onChange={(event) => setRequestedModelId(event.target.value)}
                    disabled={!models.length || streaming}
                    className="h-7 w-auto max-w-48 text-[11px]"
                  >
                    {models.map((item) => (
                      <option key={item.id} value={item.id}>
                        {item.label} · {item.model}
                      </option>
                    ))}
                  </Select>
                  <ContextPicker
                    value={contextValueState}
                    selectedLabel={selectedContextLabel ?? null}
                    groups={contextGroups}
                    disabled={streaming}
                    onChange={setContextValueState}
                  />
                </div>
                <div className="flex items-center gap-2">
                  <span className="hidden text-[10px] text-ink-3 sm:inline">
                    Enter to send · Shift+Enter for a new line
                  </span>
                  {streaming ? (
                    <Button
                      type="button"
                      size="sm"
                      variant="secondary"
                      onClick={() => {
                        if (activeRunId) {
                          void api.cancelAgentRun(activeRunId).catch((error: Error) => {
                            toast.error("Could not stop the reply", {
                              description: error.message,
                            });
                          });
                        }
                      }}
                    >
                      <Square className="h-3 w-3" />
                      Stop
                    </Button>
                  ) : (
                    <Button
                      type="submit"
                      size="sm"
                      disabled={
                        !draft.trim() ||
                        !aiEnabled ||
                        requesting ||
                        !selectedModel
                      }
                      aria-label="Send message"
                    >
                      {requesting ? <Spinner /> : <Send className="h-3.5 w-3.5" />}
                      Send
                    </Button>
                  )}
                </div>
              </div>
            </form>
          </div>
        </section>
      </div>

      <ConfirmDialog
        open={deleteOpen}
        title="Delete this conversation?"
        description="Its messages and run receipts will be removed from this workspace. Generated files remain in Files."
        confirmText="DELETE"
        confirmLabel="Delete conversation"
        busy={remove.isPending}
        onCancel={() => setDeleteOpen(false)}
        onConfirm={() => remove.mutate()}
      />
      {!capabilities.isPending ? (
        <p className="text-[10px] leading-5 text-ink-3">
          Work mode uses built-in local tools only. External MCP servers and
          plugins are not available in this release.
        </p>
      ) : null}
    </div>
  );
}
