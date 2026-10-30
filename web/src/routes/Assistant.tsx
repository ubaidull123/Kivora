import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  ArchiveRestore,
  ArrowDown,
  ArrowDownToLine,
  Check,
  CheckCircle2,
  ChevronDown,
  CircleAlert,
  ClipboardList,
  Copy,
  ExternalLink,
  FileCode2,
  FileText,
  History,
  Layers,
  ListTodo,
  Loader2,
  MoreHorizontal,
  PanelLeftClose,
  PanelLeftOpen,
  Paperclip,
  Pencil,
  Plus,
  RefreshCw,
  RotateCcw,
  Search,
  Send,
  ShieldCheck,
  SlidersHorizontal,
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
import { Link, useSearchParams } from "react-router-dom";
import { toast } from "sonner";
import { ChatMarkdown } from "../components/ChatMarkdown";
import { ClarificationCard } from "../components/ClarificationCard";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { AiUsageNotice } from "../components/AiUsageNotice";
import { PageHeader } from "../components/PageHeader";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Input, Select, Textarea } from "../components/ui/Input";
import { Spinner } from "../components/ui/Spinner";
import {
  ApiError,
  api,
  inlineDownloadUrl,
  streamChatRunResumable,
  type AgentFailure,
  type Artifact,
  type Attachment,
  type ChatApprovalDecision,
  type ChatContextType,
  type ChatConversation,
  type ChatMessage,
  type ChatMessageStarted,
  type ChatMode,
  type ChatRun,
  type ChatRunEvent,
  type ClarificationPayload,
  uploadTargetAttachment,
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

interface QuizQuestionItem {
  id: string;
  question: string;
  options: string[];
  correct_answer_index: number;
  explanation: string;
  source_reference: string;
  topic?: string;
  difficulty?: string;
}

interface QuizItem {
  id: string;
  title: string;
  questions: QuizQuestionItem[];
  course_id?: string | null;
  source_document?: string;
}

interface FlashcardItem {
  id: string;
  front: string;
  back: string;
  source_reference: string;
}

interface FlashcardDeckItem {
  id: string;
  title: string;
  cards: FlashcardItem[];
}

type InteractiveLearningItem =
  | { kind: "quiz"; item: QuizItem }
  | { kind: "flashcards"; item: FlashcardDeckItem };

function learningItemsForRun(run?: ChatRun): InteractiveLearningItem[] {
  if (!run) return [];
  return run.events.flatMap<InteractiveLearningItem>((event) => {
    if (event.event !== "learning_item_created") return [];
    const kind = event.data.kind;
    const item = event.data.learning_item;
    if (typeof item !== "object" || item === null) return [];
    if (kind === "quiz" && Array.isArray((item as QuizItem).questions)) {
      return [{ kind: "quiz", item: item as QuizItem }];
    }
    if (kind === "flashcards" && Array.isArray((item as FlashcardDeckItem).cards)) {
      return [{ kind: "flashcards", item: item as FlashcardDeckItem }];
    }
    return [];
  });
}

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

function formatCategory(category: string): string {
  return category
    .replaceAll("_", " ")
    .replace(/\b\w/g, (char) => char.toUpperCase());
}

function generateRequestId(): string {
  return "req_" + Date.now().toString(36) + "_" + Math.random().toString(36).slice(2, 10);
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
    <div className="mt-3 rounded-xl border border-accent/25 bg-accent-soft/30 p-3.5 transition-colors hover:border-accent/40">
      <div className="flex flex-wrap items-center gap-2">
        <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-accent/15 text-accent">
          <FileText className="h-4 w-4" />
        </div>
        <div className="min-w-0 flex-1">
          <p className="truncate text-[13px] font-medium text-ink-1">
            {artifact.title}
          </p>
          <p className="text-[11px] text-ink-3">
            {formatBytes(artifact.size_bytes)} ·{" "}
            {artifact.validation?.ok === false ? (
              <span className="text-danger">validation needs review</span>
            ) : (
              <span className="text-success">verified format</span>
            )}
          </p>
        </div>
        <Badge variant={artifact.validation?.ok === false ? "danger" : "accent"}>
          {artifact.format.toUpperCase()}
        </Badge>
      </div>
      <div className="mt-2.5 flex flex-wrap gap-2">
        <a
          href={artifact.download_url}
          className="inline-flex h-7 items-center gap-1.5 rounded-lg bg-accent px-2.5 text-xs font-medium text-paper hover:opacity-90 transition-opacity"
        >
          <ArrowDownToLine className="h-3.5 w-3.5" />
          Download
        </a>
        {PREVIEWABLE.has(artifact.format) ? (
          <a
            href={inlineDownloadUrl(artifact)}
            target="_blank"
            rel="noreferrer"
            className="inline-flex h-7 items-center gap-1.5 rounded-lg border border-border bg-surface-1 px-2.5 text-xs font-medium text-ink-2 hover:bg-surface-2 transition-colors"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            Preview
          </a>
        ) : null}
      </div>
    </div>
  );
}

function ActionableErrorCard({
  failure,
  legacyMessage,
  onRetry,
  retrying,
}: {
  failure?: AgentFailure | null;
  legacyMessage?: string | null;
  onRetry?: () => void;
  retrying: boolean;
}) {
  const [copied, setCopied] = useState(false);
  const category = failure?.category || "internal_error";
  const userMessage =
    failure?.message || legacyMessage || "The Agent failed unexpectedly.";
  const nextStep =
    failure?.next_step ||
    "Check Settings to confirm your model and API key, then retry.";
  const traceId = failure?.trace_id;
  const recoverable = failure?.recoverable !== false;

  function copyTrace() {
    if (!traceId) return;
    void navigator.clipboard.writeText(traceId);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
    toast.success("Trace ID copied to clipboard");
  }

  return (
    <div className="mt-3 rounded-xl border border-danger/25 bg-danger-soft/40 p-3.5 text-ink-1">
      <div className="flex items-start gap-2.5">
        <CircleAlert className="mt-0.5 h-4 w-4 shrink-0 text-danger" />
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-1.5">
            <span className="text-xs font-semibold text-danger">
              {formatCategory(category)}
            </span>
            {traceId ? (
              <button
                type="button"
                onClick={copyTrace}
                title="Copy trace ID for diagnostics"
                className="inline-flex items-center gap-1 rounded bg-surface-1/80 px-1.5 py-0.5 font-mono text-[10px] text-ink-3 hover:text-ink-1"
              >
                <span>trace:{traceId.slice(0, 8)}</span>
                {copied ? (
                  <Check className="h-2.5 w-2.5 text-success" />
                ) : (
                  <Copy className="h-2.5 w-2.5" />
                )}
              </button>
            ) : null}
          </div>
          <p className="mt-1 text-[13px] leading-snug text-ink-1">{userMessage}</p>
          <div className="mt-2 rounded-lg bg-surface-1/70 px-2.5 py-2 text-xs text-ink-2">
            <span className="font-medium text-ink-1">Action: </span>
            {nextStep}
          </div>
        </div>
      </div>
      {recoverable && onRetry ? (
        <div className="mt-3 flex justify-end">
          <Button
            size="sm"
            variant="secondary"
            onClick={onRetry}
            disabled={retrying}
            className="gap-1.5"
          >
            {retrying ? (
              <Spinner />
            ) : (
              <RotateCcw className="h-3.5 w-3.5 text-accent" />
            )}
            Retry step
          </Button>
        </div>
      ) : null}
    </div>
  );
}

function ReceiptsDrawer({
  runId,
  open,
  onClose,
}: {
  runId: string | null;
  open: boolean;
  onClose: () => void;
}) {
  const query = useQuery({
    queryKey: ["agent-run-receipts", runId],
    queryFn: () => (runId ? api.agentRunReceipts(runId) : null),
    enabled: Boolean(runId && open),
  });

  if (!open || !runId) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-ink-1/30 backdrop-blur-[2px]">
      <div className="relative flex max-h-[85vh] w-full max-w-2xl flex-col rounded-2xl border border-border bg-surface-1 shadow-2xl overflow-hidden">
        <header className="flex items-center justify-between border-b border-border px-5 py-3.5">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-accent" />
            <h3 className="text-sm font-semibold text-ink-1">
              Audit Tool Receipts
            </h3>
            <span className="font-mono text-xs text-ink-3">run:{runId.slice(0, 8)}</span>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close receipts"
            className="rounded-lg p-1 text-ink-3 hover:bg-surface-2 hover:text-ink-1"
          >
            <X className="h-4 w-4" />
          </button>
        </header>

        <div className="flex-1 overflow-y-auto p-5 space-y-3">
          {query.isPending ? (
            <div className="flex items-center justify-center py-10 gap-2 text-xs text-ink-3">
              <Spinner /> Loading audit trail
            </div>
          ) : query.data?.receipts.length ? (
            query.data.receipts.map((receipt) => (
              <div
                key={receipt.id}
                className="rounded-xl border border-border bg-surface-2/40 p-3 text-xs space-y-1.5"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <span className="font-mono font-medium text-ink-1">
                      {receipt.tool}
                    </span>
                    <Badge
                      variant={
                        receipt.status === "completed"
                          ? "success"
                          : receipt.status === "failed"
                            ? "danger"
                            : "warn"
                      }
                    >
                      {receipt.status}
                    </Badge>
                    <Badge variant="neutral">
                      {receipt.side_effect.toUpperCase()}
                    </Badge>
                  </div>
                  <span className="text-[10px] text-ink-3">
                    {formatRelative(receipt.started_at)}
                  </span>
                </div>
                {receipt.args && Object.keys(receipt.args).length > 0 ? (
                  <div className="rounded bg-surface-1 px-2.5 py-1.5 font-mono text-[11px] text-ink-2 overflow-x-auto">
                    {JSON.stringify(receipt.args, null, 2)}
                  </div>
                ) : null}
                {receipt.result_summary ? (
                  <p className="text-ink-2 truncate">
                    <span className="font-medium">Output: </span>
                    {receipt.result_summary}
                  </p>
                ) : null}
                {receipt.error ? (
                  <p className="text-danger">
                    <span className="font-medium">Error: </span>
                    {receipt.error}
                  </p>
                ) : null}
              </div>
            ))
          ) : (
            <p className="py-8 text-center text-xs text-ink-3">
              No tool receipts recorded for this run.
            </p>
          )}
        </div>

        <footer className="border-t border-border px-5 py-3 flex justify-between items-center text-xs text-ink-3">
          <span>Idempotent execution ledger (spec §3, §4).</span>
          <Button size="sm" variant="secondary" onClick={onClose}>
            Close
          </Button>
        </footer>
      </div>
    </div>
  );
}

function TaskTimeline({
  run,
  streaming,
  onOpenLearning,
}: {
  run?: ChatRun;
  streaming: boolean;
  onOpenLearning: (item: InteractiveLearningItem, sourceMessageId?: string | null) => void;
}) {
  if (!run) return null;
  const tools = new Map<
    string,
    { label: string; status: string; detail: string; args?: Record<string, unknown> }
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
      args: typeof item.data.args === "object" ? (item.data.args as Record<string, unknown>) : undefined,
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

  const hasPlan = run.plan && run.plan.length > 0;
  const hasTools = tools.size > 0;
  const hasArtifacts = artifacts.length > 0;
  const learningItems = learningItemsForRun(run);
  if (!hasPlan && !hasTools && !hasArtifacts && !learningItems.length) return null;

  return (
    <div className="mt-3 space-y-2">
      <details
        open={streaming ? true : undefined}
        className="group rounded-xl border border-border/80 bg-surface-2/30 p-2.5 transition-all"
      >
        <summary className="flex cursor-pointer select-none items-center justify-between text-xs font-medium text-ink-2">
          <div className="flex items-center gap-1.5">
            <Layers className="h-3.5 w-3.5 text-accent" />
            <span>Task Execution</span>
            {hasPlan ? (
              <span className="text-[11px] text-ink-3">
                · {run.plan.length} plan step{run.plan.length === 1 ? "" : "s"}
              </span>
            ) : null}
            {hasTools ? (
              <span className="text-[11px] text-ink-3">
                · {tools.size} tool{tools.size === 1 ? "" : "s"}
              </span>
            ) : null}
          </div>
          <div className="flex items-center gap-2">
            <ChevronDown className="h-3 w-3 text-ink-3 transition-transform group-open:rotate-180" />
          </div>
        </summary>

        <div className="mt-3 space-y-2.5 border-t border-border/60 pt-2.5">
          {hasPlan ? (
            <div className="space-y-1">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-3">
                Structured Plan
              </p>
              <div className="space-y-1">
                {run.plan.map((step, index) => {
                  const isDone = step.startsWith("✓");
                  const inProgress = step.startsWith("→");
                  const text = step.replace(/^[✓→]\s*/, "");
                  return (
                    <div
                      key={`${run.id}-plan-${index}`}
                      className="flex items-start gap-2 text-xs text-ink-2"
                    >
                      {isDone ? (
                        <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-success" />
                      ) : inProgress ? (
                        <Loader2 className="mt-0.5 h-3.5 w-3.5 shrink-0 animate-spin text-accent" />
                      ) : (
                        <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-ink-3/40" />
                      )}
                      <span className={cn(isDone && "line-through opacity-70")}>
                        {text}
                      </span>
                    </div>
                  );
                })}
              </div>
            </div>
          ) : null}

          {hasTools ? (
            <div className="space-y-1">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-ink-3">
                Tools Used
              </p>
              <div className="space-y-1.5">
                {[...tools.entries()].map(([key, tool]) => (
                  <div
                    key={`${run.id}-${key}`}
                    className="flex items-start gap-2 rounded-lg bg-surface-1/70 px-2 py-1.5 text-xs text-ink-2"
                  >
                    {tool.status === "running" ? (
                      <Loader2 className="mt-0.5 h-3.5 w-3.5 shrink-0 animate-spin text-accent" />
                    ) : tool.status === "failed" ? (
                      <CircleAlert className="mt-0.5 h-3.5 w-3.5 shrink-0 text-danger" />
                    ) : (
                      <CheckCircle2 className="mt-0.5 h-3.5 w-3.5 shrink-0 text-success" />
                    )}
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center gap-1.5">
                        <span className="font-medium text-ink-1 font-mono text-[11px]">
                          {tool.label}
                        </span>
                        {tool.status === "completed" ? (
                          <span className="text-[10px] text-success">✓ done</span>
                        ) : null}
                      </div>
                      {tool.detail ? (
                        <p className="text-[11px] text-ink-3 truncate mt-0.5">
                          {tool.detail}
                        </p>
                      ) : null}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : null}
        </div>
      </details>

      {artifacts.map((artifact) => (
        <ArtifactCard key={artifact.id} artifact={artifact} />
      ))}
      {learningItems.map((learning) => (
        <div key={learning.item.id} className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-accent/20 bg-accent-soft/40 p-3">
          <div className="flex min-w-0 items-center gap-2.5">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-accent/10 text-accent">
              {learning.kind === "quiz" ? <ClipboardList className="h-4 w-4" /> : <Layers className="h-4 w-4" />}
            </span>
            <div className="min-w-0">
              <p className="truncate text-xs font-semibold text-ink-1">{learning.item.title}</p>
              <p className="text-[11px] text-ink-3">{learning.kind === "quiz" ? `${learning.item.questions.length} questions` : `${learning.item.cards.length} flashcards`}</p>
            </div>
          </div>
          <Button size="sm" onClick={() => onOpenLearning(learning, run.user_message_id)}>
            {learning.kind === "quiz"
              ? learning.item.questions.length >= 10 ? "Take quiz" : "Build 10+ question quiz"
              : "Study cards"}
          </Button>
        </div>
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

  const clarificationAction = actions.find(
    (a) => a.name === "request_user_clarification",
  );
  const regularActions = actions.filter(
    (a) => a.name !== "request_user_clarification",
  );

  return (
    <div className="space-y-3">
      {clarificationAction ? (
        <ClarificationCard
          clarification={
            (clarificationAction.clarification ||
              clarificationAction.args ||
              {}) as ClarificationPayload
          }
          onSubmit={onDecision}
          busy={busy}
        />
      ) : null}

      {regularActions.length > 0 ? (
        <div className="mt-3 rounded-xl border border-warn/30 bg-warn-soft/60 p-3.5">
          <div className="flex items-start gap-2">
            <CircleAlert className="mt-0.5 h-4 w-4 shrink-0 text-warn" />
            <div className="min-w-0 flex-1">
              <p className="text-xs font-semibold text-ink-1">
                Permission approval required
              </p>
              <p className="mt-0.5 text-xs text-ink-2">
                The Agent wants to perform workspace modifications or generate files.
              </p>
            </div>
          </div>
          <div className="mt-2.5 space-y-1.5">
            {regularActions.map((action, index) => {
              const args =
                typeof action.args === "object" && action.args !== null
                  ? JSON.stringify(action.args, null, 1)
                  : "";
              return (
                <div
                  key={`${run.id}-approval-${index}`}
                  className="rounded-lg bg-surface-1/90 p-2.5 border border-border/50 text-xs"
                >
                  <div className="flex items-center gap-1.5">
                    <Wrench className="h-3 w-3 text-accent" />
                    <span className="font-semibold text-ink-1">
                      {typeof action.label === "string"
                        ? action.label
                        : String(action.name ?? "Tool")}
                    </span>
                  </div>
                  {args ? (
                    <pre className="mt-1 max-h-32 overflow-y-auto whitespace-pre-wrap break-words rounded bg-surface-2/60 p-1.5 font-mono text-[10px] text-ink-3">
                      {args.slice(0, 1500)}
                    </pre>
                  ) : null}
                </div>
              );
            })}
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            <Button
              size="sm"
              onClick={() => onDecision(regularActions.map(() => ({ type: "approve" })))}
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
                  regularActions.map(() => ({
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
      ) : null}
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
  onInspectReceipts,
  onOpenLearning,
}: {
  message: ChatMessage;
  run?: ChatRun;
  streaming: boolean;
  onRetry?: () => void;
  retrying: boolean;
  onApproval?: (decisions: ChatApprovalDecision[]) => void;
  approving: boolean;
  onInspectReceipts: (runId: string) => void;
  onOpenLearning: (item: InteractiveLearningItem, sourceMessageId?: string | null) => void;
}) {
  const isAssistant = message.role === "assistant";
  const failed = ["failed", "interrupted"].includes(message.status);
  const failure = (run?.result?.failure as AgentFailure | undefined) || null;

  return (
    <article
      className={cn(
        "min-w-0 transition-opacity",
        isAssistant
          ? "mr-auto max-w-[96%] sm:max-w-[90%]"
          : "ml-auto max-w-[92%] sm:max-w-[82%]",
      )}
    >
      <div
        className={cn(
          isAssistant
            ? "py-1"
          : "rounded-2xl bg-accent px-4 py-3 text-paper shadow-sm",
        )}
      >
        {!isAssistant ? (
          <>
          <p className="whitespace-pre-wrap text-[13px] leading-6">
            {message.content}
          </p>
          {message.attachment_ids?.length ? <p className="mt-2 flex items-center gap-1 text-[11px] text-paper/75"><Paperclip className="h-3 w-3" /> {message.attachment_ids.length} reference {message.attachment_ids.length === 1 ? "file" : "files"}</p> : null}
          </>
        ) : message.content ? (
          <ChatMarkdown>{message.content}</ChatMarkdown>
        ) : streaming ? (
          <div className="flex items-center gap-2 text-xs text-ink-3 py-2">
            <Loader2 className="h-4 w-4 animate-spin text-accent" />
            <span>Thinking and gathering context...</span>
          </div>
        ) : failed ? (
          <ActionableErrorCard
            failure={failure}
            legacyMessage={message.error_message}
            onRetry={onRetry}
            retrying={retrying}
          />
        ) : null}

        {isAssistant && failed && message.content ? (
          <ActionableErrorCard
            failure={failure}
            legacyMessage={message.error_message}
            onRetry={onRetry}
            retrying={retrying}
          />
        ) : null}

        {isAssistant ? (
          <TaskTimeline
            run={run}
            streaming={streaming}
            onOpenLearning={onOpenLearning}
          />
        ) : null}

        {isAssistant && run && onApproval ? (
          <ApprovalCard run={run} onDecision={onApproval} busy={approving} />
        ) : null}
      </div>

      <div
        className={cn(
          "mt-1.5 flex flex-wrap items-center gap-2 text-[10px] text-ink-3",
          isAssistant ? "justify-start px-1" : "justify-end px-1",
        )}
      >
        {!isAssistant ? (
          <>
            <span className="font-medium text-ink-2">
              {message.mode === "work" ? "Work" : "Ask"}
            </span>
            {message.context_label ? (
              <span>· {message.context_label}</span>
            ) : null}
          </>
        ) : (
          <>
            <span className="font-medium text-ink-2">{modelName(message)}</span>
            <span>·</span>
            <span>{message.status}</span>
            {message.error_code === "cancelled" ? (
              <span className="text-warn">· cancelled</span>
            ) : null}
            {run?.id ? (
              <button
                type="button"
                onClick={() => onInspectReceipts(run.id)}
                className="hover:underline text-ink-3 ml-1"
                title="View audit receipts"
              >
                receipts
              </button>
            ) : null}
          </>
        )}
        {isAssistant && failed && onRetry && !failure ? (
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
        className="inline-flex h-8 max-w-56 items-center gap-1.5 rounded-lg border border-border bg-surface-1 px-2.5 text-[11px] text-ink-2 hover:bg-surface-2 disabled:cursor-not-allowed disabled:opacity-50 transition-colors"
      >
        <span className="max-w-44 truncate font-medium">
          {selectedLabel ?? "No context"}
        </span>
        <ChevronDown className="h-3 w-3 shrink-0 text-ink-3" />
      </button>
      {open ? (
        <div className="absolute bottom-full left-0 z-40 mb-2 w-[min(22rem,calc(100vw-2rem))] overflow-hidden rounded-xl border border-border bg-surface-1 shadow-2xl">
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
                className="h-8 w-full rounded-lg bg-surface-2 pl-8 pr-2 text-[12px] text-ink-1 placeholder:text-ink-3 focus:outline-none focus:ring-2 focus:ring-accent/20"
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
                          "flex w-full items-center gap-2 rounded-md px-2 py-1.5 text-left text-[12px] transition-colors",
                          selected
                            ? "bg-accent-soft text-accent font-medium"
                            : "text-ink-2 hover:bg-surface-2 hover:text-ink-1",
                        )}
                      >
                        <span className="min-w-0 flex-1 truncate">
                          {item.label}
                        </span>
                        {selected ? (
                          <Check className="h-3 w-3 shrink-0" />
                        ) : null}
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

function LearningOverlay({
  learning,
  onClose,
  onReteach,
}: {
  learning: InteractiveLearningItem;
  onClose: () => void;
  onReteach: (prompt: string, courseId?: string | null) => void;
}) {
  return learning.kind === "quiz" ? (
    <QuizOverlay learning={learning.item} onClose={onClose} onReteach={onReteach} />
  ) : (
    <FlashcardOverlay learning={learning.item} onClose={onClose} />
  );
}

function QuizOverlay({
  learning,
  onClose,
  onReteach,
}: {
  learning: QuizItem;
  onClose: () => void;
  onReteach: (prompt: string, courseId?: string | null) => void;
}) {
  const [answers, setAnswers] = useState<Record<number, number>>({});
  const [current, setCurrent] = useState(0);
  const [finished, setFinished] = useState(false);
  const questions = learning.questions;
  const question = questions[current];
  const correct = questions.reduce(
    (total, item, index) => total + (answers[index] === item.correct_answer_index ? 1 : 0),
    0,
  );
  const topics = new Map<string, { correct: number; total: number }>();
  questions.forEach((item, index) => {
    const topic = item.topic?.trim() || "General";
    const scores = topics.get(topic) ?? { correct: 0, total: 0 };
    scores.total += 1;
    if (answers[index] === item.correct_answer_index) scores.correct += 1;
    topics.set(topic, scores);
  });
  const weakTopics = [...topics.entries()]
    .filter(([, score]) => score.correct < score.total)
    .sort(([, a], [, b]) => a.correct / a.total - b.correct / b.total);

  if (!questions.length) return null;

  return (
    <div className="fixed inset-0 z-[70] flex items-center justify-center bg-ink-1/55 p-3 backdrop-blur-sm sm:p-6" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section role="dialog" aria-modal="true" aria-labelledby="quiz-title" className="flex max-h-[92vh] w-full max-w-3xl flex-col overflow-hidden rounded-2xl border border-border bg-surface-1 shadow-2xl">
        <header className="flex items-start justify-between gap-4 border-b border-border px-5 py-4 sm:px-6">
          <div className="min-w-0">
            <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-accent">Practice quiz</p>
            <h2 id="quiz-title" className="mt-1 truncate text-lg font-semibold text-ink-1">{learning.title}</h2>
            <p className="mt-1 text-xs text-ink-3">{questions.length} questions · {finished ? "Results" : `Question ${current + 1} of ${questions.length}`}</p>
          </div>
          <Button variant="ghost" size="sm" onClick={onClose} aria-label="Close quiz"><X className="h-4 w-4" /></Button>
        </header>

        <div className="min-h-0 flex-1 overflow-y-auto px-5 py-5 sm:px-6">
          {!finished ? (
            question ? <div>
              <div className="mb-3 flex flex-wrap items-center gap-2">
                <Badge variant="accent">{question.topic || "General"}</Badge>
                <Badge variant="neutral">{question.difficulty || "medium"}</Badge>
              </div>
              <h3 className="text-base font-semibold leading-7 text-ink-1">{question.question}</h3>
              <div className="mt-5 space-y-2.5">
                {question.options.map((option, index) => {
                  const selected = answers[current] === index;
                  return <button key={`${question.id}-${index}`} type="button" aria-pressed={selected} onClick={() => setAnswers((value) => ({ ...value, [current]: index }))} className={cn("flex w-full items-start gap-3 rounded-xl border p-3.5 text-left text-sm transition-colors", selected ? "border-accent bg-accent-soft/60 text-ink-1" : "border-border bg-surface-1 text-ink-2 hover:bg-surface-2")}>
                    <span className={cn("mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border text-[10px] font-semibold", selected ? "border-accent bg-accent text-paper" : "border-border text-ink-3")}>{String.fromCharCode(65 + index)}</span>
                    <span>{option}</span>
                  </button>;
                })}
              </div>
              {question.source_reference ? <p className="mt-4 text-[11px] text-ink-3">Source: {question.source_reference}</p> : null}
            </div> : null
          ) : (
            <div className="space-y-5">
              <div className="rounded-2xl bg-accent-soft/50 p-5 text-center">
                <p className="text-xs font-medium text-ink-3">Your score</p>
                <p className="mt-1 text-4xl font-bold tracking-tight text-ink-1">{correct}<span className="text-xl font-medium text-ink-3"> / {questions.length}</span></p>
                <p className="mt-1 text-sm text-ink-2">{Math.round((correct / questions.length) * 100)}% correct</p>
              </div>
              <section>
                <h3 className="text-sm font-semibold text-ink-1">Topic analysis</h3>
                <div className="mt-2 space-y-2">
                  {[...topics.entries()].map(([topic, score]) => <div key={topic} className="flex items-center justify-between gap-3 rounded-lg border border-border px-3 py-2.5"><span className="text-xs font-medium text-ink-2">{topic}</span><span className={cn("text-xs font-semibold", score.correct === score.total ? "text-success" : "text-warn")}>{score.correct}/{score.total} correct</span></div>)}
                </div>
                {!weakTopics.length ? <p className="mt-3 text-xs text-success">Great work — no weak topics showed up in this quiz.</p> : <p className="mt-3 text-xs text-ink-3">We found {weakTopics.length} topic{weakTopics.length === 1 ? "" : "s"} to review.</p>}
              </section>
              {questions.some((item, index) => answers[index] !== item.correct_answer_index) ? <details className="rounded-xl border border-border p-3"><summary className="cursor-pointer text-xs font-semibold text-ink-2">Review missed answers</summary><div className="mt-3 space-y-3">{questions.map((item, index) => answers[index] === item.correct_answer_index ? null : <div key={item.id} className="border-t border-border pt-2.5"><p className="text-xs font-medium text-ink-1">{item.topic || "General"}: {item.question}</p><p className="mt-1 text-xs text-ink-2">Answer: {item.options[item.correct_answer_index]}</p><p className="mt-1 text-xs leading-5 text-ink-3">{item.explanation}</p></div>)}</div></details> : null}
            </div>
          )}
        </div>

        <footer className="flex flex-wrap items-center justify-between gap-2 border-t border-border px-5 py-3.5 sm:px-6">
          {!finished ? <>
            <Button variant="secondary" onClick={() => setCurrent((value) => Math.max(0, value - 1))} disabled={current === 0}>Previous</Button>
            <Button onClick={() => current === questions.length - 1 ? setFinished(true) : setCurrent((value) => Math.min(questions.length - 1, value + 1))} disabled={answers[current] === undefined}>
              {current === questions.length - 1 ? "Finish quiz" : "Next question"}
            </Button>
          </> : <>
            <Button variant="secondary" onClick={onClose}>Close</Button>
            {weakTopics.length ? <Button onClick={() => {
              const topicsText = weakTopics.map(([topic, score]) => `${topic} (${score.correct}/${score.total} correct)`).join(", ");
              const missed = questions.filter((item, index) => answers[index] !== item.correct_answer_index).map((item) => `- ${item.topic || "General"}: ${item.question} — ${item.explanation}`).join("\n");
              onReteach(`I just finished “${learning.title}” and scored ${correct}/${questions.length}. Please reteach my weak topics: ${topicsText}. Explain each clearly with a simple example, address these missed questions, then give me one short check question:\n${missed}`, learning.course_id);
            }}><Sparkles className="h-4 w-4" /> Teach me weak topics</Button> : null}
          </>}
        </footer>
      </section>
    </div>
  );
}

function FlashcardOverlay({ learning, onClose }: { learning: FlashcardDeckItem; onClose: () => void }) {
  const [current, setCurrent] = useState(0);
  const [flipped, setFlipped] = useState(false);
  const card = learning.cards[current];
  if (!card) return null;
  return (
    <div className="fixed inset-0 z-[70] flex items-center justify-center bg-ink-1/55 p-3 backdrop-blur-sm sm:p-6" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section role="dialog" aria-modal="true" aria-labelledby="cards-title" className="flex max-h-[92vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl border border-border bg-surface-1 shadow-2xl">
        <header className="flex items-start justify-between gap-4 border-b border-border px-5 py-4 sm:px-6"><div><p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-accent">Flashcards</p><h2 id="cards-title" className="mt-1 text-lg font-semibold text-ink-1">{learning.title}</h2><p className="mt-1 text-xs text-ink-3">Card {current + 1} of {learning.cards.length}</p></div><Button variant="ghost" size="sm" onClick={onClose} aria-label="Close flashcards"><X className="h-4 w-4" /></Button></header>
        <div className="flex min-h-72 flex-1 flex-col items-center justify-center px-5 py-8 sm:px-10">
          <button type="button" onClick={() => setFlipped((value) => !value)} className="flex min-h-64 w-full flex-col items-center justify-center rounded-2xl border border-border-strong/60 bg-study-card p-8 text-center transition-colors hover:bg-study-card/80">
            <span className="text-[10px] font-semibold uppercase tracking-[0.16em] text-accent">{flipped ? "Answer" : "Prompt"}</span>
            <span className="mt-4 text-lg font-medium leading-8 text-ink-1">{flipped ? card.back : card.front}</span>
            <span className="mt-6 text-[11px] text-ink-3">Tap to {flipped ? "show prompt" : "flip card"}</span>
          </button>
          {flipped && card.source_reference ? <p className="mt-3 text-[11px] text-ink-3">Source: {card.source_reference}</p> : null}
        </div>
        <footer className="flex items-center justify-between border-t border-border px-5 py-3.5 sm:px-6"><Button variant="secondary" onClick={() => { setCurrent((value) => Math.max(0, value - 1)); setFlipped(false); }} disabled={current === 0}>Previous</Button><Button onClick={() => { if (current === learning.cards.length - 1) onClose(); else setCurrent((value) => value + 1); setFlipped(false); }}>{current === learning.cards.length - 1 ? "Finish" : "Next card"}</Button></footer>
      </section>
    </div>
  );
}

function QuizCountDialog({
  open,
  count,
  onChange,
  onClose,
  onCreate,
}: {
  open: boolean;
  count: string;
  onChange: (value: string) => void;
  onClose: () => void;
  onCreate: () => void;
}) {
  if (!open) return null;
  const value = Number(count);
  const valid = Number.isInteger(value) && value >= 10;
  return (
    <div className="fixed inset-0 z-[65] flex items-center justify-center bg-ink-1/50 p-4 backdrop-blur-sm" onMouseDown={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <section role="dialog" aria-modal="true" aria-labelledby="quiz-count-title" className="w-full max-w-md rounded-2xl border border-border bg-surface-1 p-5 shadow-2xl sm:p-6">
        <div className="flex items-start justify-between gap-3"><div><p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-accent">Practice</p><h2 id="quiz-count-title" className="mt-1 text-lg font-semibold text-ink-1">Build a course quiz</h2></div><Button variant="ghost" size="sm" onClick={onClose} aria-label="Close quiz setup"><X className="h-4 w-4" /></Button></div>
        <p className="mt-3 text-sm leading-6 text-ink-2">Choose how many questions to generate from your selected course, assignment, or uploaded study files.</p>
        <label className="mt-5 block text-xs font-semibold text-ink-2" htmlFor="quiz-question-count">Number of questions</label>
        <Input id="quiz-question-count" type="number" min={10} step={1} value={count} onChange={(event) => onChange(event.target.value)} className="mt-1.5" />
        <p className="mt-1.5 text-[11px] text-ink-3">At least 10 questions.</p>
        {!valid ? <p className="mt-2 text-xs text-danger">Enter a whole number of 10 or more.</p> : null}
        <div className="mt-5 flex justify-end gap-2"><Button variant="secondary" onClick={onClose}>Cancel</Button><Button onClick={onCreate} disabled={!valid}>Create quiz</Button></div>
      </section>
    </div>
  );
}

export default function AssistantPage() {
  const [searchParams] = useSearchParams();
  const workspaceContext = searchParams.get("workspace");
  const workspaceWorkflow = searchParams.get("workflow");
  const workspaceStarters: Record<string, string> = {
    slides: "Help me create a presentation. Start by asking about the audience and goal.",
    documents: "Help me create a document. Ask what it should accomplish and who will read it.",
    data: "Help me analyze data. Ask what file or question I want to start with.",
    code: "Help me with a coding task. Ask about the goal and language if it is not clear.",
  };
  const hasWorkspaceContext = Boolean(
    workspaceContext && Object.hasOwn(workspaceStarters, workspaceContext),
  );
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

  // undefined means "use the first conversation"; null is an intentional blank chat.
  const [activeId, setActiveId] = useState<string | null | undefined>(undefined);
  const [search, setSearch] = useState("");
  const deferredSearch = useDeferredValue(search);
  const [archived, setArchived] = useState(false);
  const [historyOpen, setHistoryOpen] = useState(() =>
    typeof window !== "undefined" && window.matchMedia("(min-width: 1024px)").matches,
  );
  const [modeOverride, setModeOverride] = useState<ChatMode | null>(null);
  // A dismissed "use Work mode" hint stays dismissed for this conversation.
  const [modeHintDismissed, setModeHintDismissed] = useState(false);
  const [requestedModelId, setRequestedModelId] = useState("");
  const [contextValueState, setContextValueState] = useState(
    hasWorkspaceContext ? "workspace" : "",
  );
  const [draft, setDraft] = useState(() =>
    hasWorkspaceContext && workspaceContext
      ? `${workspaceStarters[workspaceContext]} ${workspaceWorkflow ? `Use this preference: ${workspaceWorkflow}.` : ""}`
      : "",
  );
  const [uploadFiles, setUploadFiles] = useState<File[]>([]);
  const uploadInputRef = useRef<HTMLInputElement>(null);
  const [quizDialogOpen, setQuizDialogOpen] = useState(false);
  const [quizQuestionCount, setQuizQuestionCount] = useState("10");
  const [learningOverlay, setLearningOverlay] = useState<InteractiveLearningItem | null>(null);
  const [learningAttachmentIds, setLearningAttachmentIds] = useState<string[]>([]);
  const [renaming, setRenaming] = useState(false);
  const [titleDraft, setTitleDraft] = useState("");
  const [deleteOpen, setDeleteOpen] = useState(false);
  const [requesting, setRequesting] = useState(false);
  const [activeRunId, setActiveRunId] = useState<string | null>(null);
  const [reconnectingAttempt, setReconnectingAttempt] = useState<number>(0);
  const [retryingId, setRetryingId] = useState<string | null>(null);
  const [approvingRunId, setApprovingRunId] = useState<string | null>(null);
  const [receiptsRunId, setReceiptsRunId] = useState<string | null>(null);

  // Contextual Inspector: closed by default per specification
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [moreMenuOpen, setMoreMenuOpen] = useState(false);
  const [toolsMenuOpen, setToolsMenuOpen] = useState(false);
  const [showScrollBottom, setShowScrollBottom] = useState(false);
  const scrollContainerRef = useRef<HTMLDivElement | null>(null);
  const isAtBottomRef = useRef(true);
  const prevMessagesLengthRef = useRef(0);
  const moreMenuRef = useRef<HTMLDivElement>(null);
  const toolsMenuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!moreMenuOpen && !toolsMenuOpen && !inspectorOpen) return;
    const handlePointerDown = (event: PointerEvent) => {
      const target = event.target as Node;
      if (moreMenuOpen && moreMenuRef.current && !moreMenuRef.current.contains(target)) {
        setMoreMenuOpen(false);
      }
      if (toolsMenuOpen && toolsMenuRef.current && !toolsMenuRef.current.contains(target)) {
        setToolsMenuOpen(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        if (moreMenuOpen) setMoreMenuOpen(false);
        if (toolsMenuOpen) setToolsMenuOpen(false);
        if (inspectorOpen && window.matchMedia("(max-width: 1023px)").matches) {
          setInspectorOpen(false);
        }
      }
    };
    document.addEventListener("pointerdown", handlePointerDown);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("pointerdown", handlePointerDown);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [moreMenuOpen, toolsMenuOpen, inspectorOpen]);

  const streamControllerRef = useRef<AbortController | null>(null);
  const connectedRunRef = useRef<string | null>(null);
  const failedRunsRef = useRef<Set<string>>(new Set());
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

  const conversations = useQuery({
    queryKey: ["agent-conversations", { q: deferredSearch, archived }],
    queryFn: () =>
      api.agentConversations({
        q: deferredSearch.trim() || undefined,
        archived,
        limit: 50,
      }),
  });

  const rows = conversations.data?.conversations ?? [];
  const selectedId = activeId === undefined ? rows[0]?.id ?? null : activeId;

  const conversation = useQuery({
    queryKey: ["agent-conversation", selectedId],
    queryFn: () => api.agentConversation(selectedId as string),
    enabled: Boolean(selectedId),
  });

  const capabilities = useQuery({
    queryKey: ["agent-capabilities"],
    queryFn: api.agentCapabilities,
  });

  const aiConfig = config.data?.ai;
  const aiEnabled = Boolean(aiConfig?.enabled && aiConfig.base_url?.trim());
  const models = useMemo(
    () => aiConfig?.chat_models ?? [],
    [aiConfig?.chat_models],
  );
  const defaultModelId =
    aiConfig?.default_chat_model || models[0]?.id || "";
  const selectedModelId = requestedModelId || defaultModelId;
  const selectedModel =
    models.find((item) => item.id === selectedModelId) ?? models[0];

  const mode: ChatMode =
    modeOverride ??
    (conversation.data?.messages.at(-1)?.mode === "work" ? "work" : "ask");

  const contextGroups: ContextGroup[] = useMemo(() => {
    const list: ContextGroup[] = [
      {
        label: "Workspace",
        items: [
          { value: "", label: "No context (general knowledge)" },
          { value: "workspace", label: "Workspace overview" },
        ],
      },
    ];
    const courseItems = (courses.data ?? []).map((item) => ({
      value: `course:${item.id}`,
      label: `Course · ${item.name}`,
    }));
    if (courseItems.length) list.push({ label: "Courses", items: courseItems });

    const assignmentItems = (assignments.data ?? []).map((item) => ({
      value: `assignment:${item.id}`,
      label: `Assignment · ${item.title}`,
    }));
    if (assignmentItems.length) {
      list.push({ label: "Assignments", items: assignmentItems });
    }

    const noteItems = (notes.data ?? []).map((item) => ({
      value: `note:${item.id}`,
      label: `Note · ${item.title}`,
    }));
    if (noteItems.length) list.push({ label: "Notes", items: noteItems });

    return list;
  }, [assignments.data, courses.data, notes.data]);

  const selectedContextLabel = useMemo(() => {
    if (!contextValueState) return null;
    for (const group of contextGroups) {
      const match = group.items.find((item) => item.value === contextValueState);
      if (match) return match.label;
    }
    return null;
  }, [contextGroups, contextValueState]);

  const messages = conversation.data?.messages ?? [];
  const runs = conversation.data?.runs ?? [];
  const streaming = Boolean(activeRunId);
  const lastMessageContent = messages.at(-1)?.content;

  const handleScroll = useCallback(() => {
    const el = scrollContainerRef.current;
    if (!el) return;
    const distanceToBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    const atBottom = distanceToBottom < 100;
    isAtBottomRef.current = atBottom;
    setShowScrollBottom(!atBottom && messages.length > 2);
  }, [messages.length]);

  const scrollToBottom = useCallback((smooth = true) => {
    if (scrollContainerRef.current) {
      scrollContainerRef.current.scrollTo({
        top: scrollContainerRef.current.scrollHeight,
        behavior: smooth ? "smooth" : "auto",
      });
      isAtBottomRef.current = true;
      setShowScrollBottom(false);
    }
  }, []);

  // When a new message is added, smoothly scroll to bottom
  useEffect(() => {
    if (messages.length > prevMessagesLengthRef.current) {
      scrollToBottom(true);
    }
    prevMessagesLengthRef.current = messages.length;
  }, [messages.length, scrollToBottom]);

  // While streaming tokens, only follow bottom if user was already at the bottom
  useEffect(() => {
    if (streaming && isAtBottomRef.current) {
      scrollToBottom(false);
    }
  }, [lastMessageContent, streaming, scrollToBottom]);

  const patchAssistant = useCallback(
    (
      conversationId: string,
      messageId: string,
      updater: (message: ChatMessage) => ChatMessage,
    ) => {
      queryClient.setQueryData<ChatConversation>(
        ["agent-conversation", conversationId],
        (current) => {
          if (!current) return current;
          return {
            ...current,
            messages: current.messages.map((message) =>
              message.id === messageId ? updater(message) : message,
            ),
          };
        },
      );
    },
    [queryClient],
  );

  const handleRunEvent = useCallback(
    (conversationId: string, event: ChatRunEvent) => {
      const data = event.data;
      const runId = String(data.run_id ?? "");
      const assistantId = String(data.message_id ?? "");

      if (event.event === "message_started") {
        if (assistantId) {
          patchAssistant(conversationId, assistantId, (message) => ({
            ...message,
            status: "streaming",
            content: data.reset ? "" : message.content,
            error_code: null,
            error_message: null,
          }));
        }
        return;
      }

      if (event.event === "message_delta") {
        const text = String(data.text ?? "");
        if (assistantId && text) {
          patchAssistant(conversationId, assistantId, (message) => ({
            ...message,
            content: message.content + text,
            status: "streaming",
          }));
        }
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
          "learning_item_created",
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
        const category = String(data.category ?? data.code ?? "failed");
        const userMsg = String(data.message ?? "The reply did not complete.");
        if (assistantId) {
          patchAssistant(conversationId, assistantId, (message) => ({
            ...message,
            content,
            status: "failed",
            error_code: category,
            error_message: userMsg,
          }));
        }
        if (runId) {
          const failureObj: AgentFailure = {
            category,
            message: userMsg,
            next_step: String(
              data.next_step ?? "Check Settings or retry the request.",
            ),
            recoverable: data.recoverable !== false,
            trace_id: String(data.trace_id ?? ""),
          };
          queryClient.setQueryData<ChatConversation>(
            ["agent-conversation", conversationId],
            (current) =>
              current
                ? {
                    ...updateConversationRun(current, runId, (run) => ({
                      ...run,
                      status: "failed",
                      error_code: category,
                      error_message: userMsg,
                      result: {
                        ...run.result,
                        failure: failureObj,
                      },
                    })),
                    active_run: null,
                  }
                : current,
          );
        }
        connectedRunRef.current = null;
        setActiveRunId(null);
        toast.error("The Agent encountered an issue", {
          description: userMsg,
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
      setReconnectingAttempt(0);

      try {
        await streamChatRunResumable(
          runId,
          (event) => handleRunEvent(conversationId, event),
          controller.signal,
          {
            after: 0,
            onReconnecting: (attempt) => setReconnectingAttempt(attempt),
          },
        );
      } catch (error) {
        if (controller.signal.aborted) return;
        if (!(error instanceof DOMException && error.name === "AbortError")) {
          failedRunsRef.current.add(runId);
          connectedRunRef.current = null;
          setActiveRunId(null);
          setReconnectingAttempt(0);
          patchAssistant(conversationId, assistantId, (message) => ({
            ...message,
            status: "failed",
            error_code: "connection_lost",
            error_message:
              "The connection was interrupted. Reopen the conversation to inspect the durable result.",
          }));
          toast.error("The Agent connection was lost", {
            description: "Reopen the conversation to retry.",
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

  async function sendMessage(
    contentOverride?: string,
    options: { mode?: ChatMode; contextValue?: string; attachmentIds?: string[] } = {},
  ) {
    const content = contentOverride?.trim() || draft.trim() || (uploadFiles.length ? "Read these uploaded files and help me understand or work with them." : "");
    if (!content || requesting || streaming || !aiEnabled) return;
    setRequesting(true);
    try {
      let conversationId = selectedId;
      if (!conversationId) {
        const created = await api.createAgentConversation();
        conversationId = created.id;
        setActiveId(conversationId);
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
      const uploaded: Attachment[] = [];
      for (const file of uploadFiles) {
        uploaded.push(await uploadTargetAttachment("conversation", conversationId, file, "agent_upload"));
      }
      const requestId = generateRequestId();
      const started = await api.sendAgentMessage(conversationId, {
        content,
        mode: options.mode ?? mode,
        model_id: selectedModel?.id,
        client_request_id: requestId,
        attachment_ids: [...uploaded.map((item) => item.id), ...(options.attachmentIds ?? [])],
        ...contextPayload(options.contextValue ?? contextValueState),
      });
      applyStarted(conversationId, started);
      setDraft("");
      setUploadFiles([]);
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

  function openLearningItem(item: InteractiveLearningItem, sourceMessageId?: string | null) {
    const sourceMessage = conversation.data?.messages.find((message) => message.id === sourceMessageId);
    setLearningAttachmentIds(sourceMessage?.attachment_ids ?? []);
    const requestedCount = sourceMessage?.content.match(/exactly\s+(\d+)\s+questions/i)?.[1];
    const targetCount = Math.max(10, requestedCount ? Number(requestedCount) : 10);
    if (item.kind === "quiz" && item.item.questions.length < targetCount) {
      setModeOverride("work");
      void sendMessage(
        `The previous quiz “${item.item.title}” contained only ${item.item.questions.length} questions, but I requested ${targetCount}. Create a complete source-grounded interactive quiz with exactly ${targetCount} multiple-choice questions. Use the generate_quiz tool and include a topic, four options, correct answer, teaching explanation, and source reference for every question. Ensure option parity: all 4 choices per question must be balanced in length and detail so the correct answer is not obvious by length.`,
        { mode: "work", attachmentIds: sourceMessage?.attachment_ids },
      );
      return;
    }
    if (item.kind === "quiz" && requestedCount && item.item.questions.length > targetCount) {
      setLearningOverlay({ kind: "quiz", item: { ...item.item, questions: item.item.questions.slice(0, targetCount) } });
      return;
    }
    setLearningOverlay(item);
  }

  function requestInteractiveQuiz() {
    const count = Number(quizQuestionCount);
    if (!Number.isInteger(count) || count < 10) return;
    setQuizDialogOpen(false);
    setModeOverride("work");
    const courseId = contextValueState.startsWith("course:")
      ? contextValueState.slice("course:".length)
      : "";
    const courseClause = courseId ? ` Associate it with course_id ${courseId}.` : "";
    void sendMessage(
      `Create a source-grounded interactive practice quiz using my selected context. Use the generate_quiz tool and create exactly ${count} questions. The quiz must have at least 10 questions. Every question needs a concise topic label, four choices, one correct answer, a clear teaching explanation, a difficulty, and a source reference.${courseClause} Ensure option parity: all 4 choices per question must be balanced in length and level of detail so the correct answer is not noticeably longer than distractors. After creating it, tell me the quiz is ready and invite me to take it.`,
      { mode: "work" },
    );
  }

  function requestFlashcards() {
    setModeOverride("work");
    void sendMessage(
      "Create a source-grounded interactive flashcard deck from my selected context. Use the generate_flashcards tool, make concise single-concept cards with source references, and tell me when the deck is ready to study.",
      { mode: "work" },
    );
  }

  function reteachWeakTopics(prompt: string, courseId?: string | null) {
    const contextValue = courseId ? `course:${courseId}` : contextValueState;
    setLearningOverlay(null);
    setModeOverride("ask");
    void sendMessage(prompt, { mode: "ask", contextValue, attachmentIds: learningAttachmentIds });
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

  async function decideRun(run: ChatRun, decisions: ChatApprovalDecision[]) {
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
      setActiveId(undefined);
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
      setActiveId(undefined);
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
    if (streaming || requesting) return;
    setActiveId(id);
    setRequestedModelId("");
    setModeOverride(null);
    setContextValueState("");
    setRenaming(false);
    setDraft("");
    setMoreMenuOpen(false);
    setToolsMenuOpen(false);
    if (window.matchMedia("(max-width: 1023px)").matches) setHistoryOpen(false);
  }

  function newConversation() {
    if (streaming || requesting) return;
    setActiveId(null);
    setRequestedModelId("");
    setModeOverride(null);
    setContextValueState("");
    setRenaming(false);
    setDraft("");
    setDeleteOpen(false);
    setMoreMenuOpen(false);
    setToolsMenuOpen(false);
    if (window.matchMedia("(max-width: 1023px)").matches) setHistoryOpen(false);
  }

  function submitRename(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const title = titleDraft.trim();
    if (!title || !selectedId) return;
    rename.mutate(title);
  }

  const conversationHistoryPanel = (
    <div className="flex h-full flex-col min-h-0">
      <div className="flex items-center gap-2 pb-3">
        <div className="relative min-w-0 flex-1">
          <Search className="pointer-events-none absolute left-2.5 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-ink-3" />
          <input
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Search conversations"
            aria-label="Search conversations"
            className="h-8 w-full rounded-lg border border-border/80 bg-surface-2/60 pl-8 pr-2 text-[12px] text-ink-1 placeholder:text-ink-3 focus:outline-none focus:ring-2 focus:ring-accent/20 transition-all"
          />
        </div>
        <Button
          size="sm"
          variant="secondary"
          onClick={newConversation}
          disabled={streaming || requesting}
          aria-label="New conversation"
          title="New conversation"
          className="h-8 w-8 p-0 shrink-0"
        >
          <Plus className="h-3.5 w-3.5" />
        </Button>
      </div>

      <div className="flex items-center justify-between pb-2 px-0.5">
        <span className="text-[10px] font-semibold uppercase tracking-[0.12em] text-ink-3">
          {archived ? "Archived" : "History"}
        </span>
        <button
          type="button"
          onClick={() => {
            setArchived((current) => !current);
            setActiveId(undefined);
          }}
          className="inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[11px] font-medium text-ink-3 hover:bg-surface-2 hover:text-ink-1 transition-colors"
        >
          {archived ? (
            <ArchiveRestore className="h-3 w-3" />
          ) : (
            <Archive className="h-3 w-3" />
          )}
          <span>{archived ? "Active" : "Archived"}</span>
        </button>
      </div>

      <div className="flex-1 overflow-y-auto space-y-1 pr-0.5">
        {conversations.isPending ? (
          <div className="flex items-center gap-2 px-2 py-6 text-xs text-ink-3">
            <Spinner /> Loading history
          </div>
        ) : rows.length ? (
          rows.map((item) => (
            <button
              key={item.id}
              type="button"
              onClick={() => selectConversation(item.id)}
              disabled={streaming && selectedId !== item.id}
              className={cn(
                "w-full rounded-xl p-2.5 text-left transition-all disabled:opacity-50 group",
                item.id === selectedId
                  ? "bg-surface-2 text-ink-1 font-medium shadow-2xs border border-border/70"
                  : "text-ink-2 hover:bg-surface-2/60 hover:text-ink-1 border border-transparent",
              )}
            >
              <div className="flex items-center justify-between gap-1.5">
                <span className="min-w-0 flex-1 truncate text-[12px] leading-snug">
                  {item.title}
                </span>
                <span className="shrink-0 text-[10px] text-ink-3">
                  {formatRelative(item.updated_at)}
                </span>
              </div>
              {item.preview ? (
                <span className="mt-0.5 block truncate text-[11px] text-ink-3 font-normal">
                  {item.preview}
                </span>
              ) : null}
            </button>
          ))
        ) : (
          <p className="px-2 py-8 text-center text-xs text-ink-3">
            {search
              ? "No conversations match that search."
              : archived
                ? "No archived conversations."
                : "No conversations yet."}
          </p>
        )}
      </div>

      <div className="mt-2.5 border-t border-border pt-2.5 text-[10.5px] leading-4 text-ink-3">
        {capabilities.data?.tools.length ?? 8} built-in local tools · durable memory
      </div>
    </div>
  );

  const inspectorPanel = (
    <div className="flex h-full flex-col min-h-0 overflow-y-auto p-4 space-y-5">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-border pb-3">
        <div className="flex items-center gap-2">
          <SlidersHorizontal className="h-4 w-4 text-accent" />
          <h3 className="text-sm font-semibold text-ink-1">Conversation Details</h3>
        </div>
        <button
          type="button"
          aria-label="Close inspector"
          onClick={() => setInspectorOpen(false)}
          className="rounded-lg p-1 text-ink-3 hover:bg-surface-2 hover:text-ink-1 transition-colors"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Conversation Info */}
      <section className="space-y-2">
        <p className="label-caps">In this chat</p>
        <div className="rounded-xl border border-border bg-surface-2/40 p-3 space-y-1">
          <p className="truncate text-xs font-semibold text-ink-1">
            {conversation.data?.title ?? "New conversation"}
          </p>
          <div className="flex items-center gap-2 text-[11px] text-ink-3">
            <span>{messages.length} {messages.length === 1 ? "message" : "messages"}</span>
            <span>·</span>
            <span>{conversation.data?.archived ? "Archived" : "Active"}</span>
            {conversation.data?.updated_at ? (
              <>
                <span>·</span>
                <span>{formatRelative(conversation.data.updated_at)}</span>
              </>
            ) : null}
          </div>
        </div>
      </section>

      {/* Workspace Context (Compact & Actionable) */}
      <section className="space-y-2">
        <div className="flex items-center justify-between">
          <p className="label-caps">Workspace context</p>
          {selectedContextLabel ? (
            <button
              type="button"
              onClick={() => setContextValueState("")}
              className="text-[10px] font-medium text-ink-3 hover:text-danger"
            >
              Clear
            </button>
          ) : null}
        </div>

        {selectedContextLabel ? (
          <div className="rounded-xl border border-accent/20 bg-accent-soft/30 p-3">
            <div className="flex items-start gap-2">
              <FileText className="mt-0.5 h-4 w-4 shrink-0 text-accent" />
              <div className="min-w-0 flex-1">
                <p className="text-xs font-semibold text-ink-1 truncate">
                  {selectedContextLabel}
                </p>
                <p className="mt-0.5 text-[11px] text-ink-3 leading-snug">
                  Used by the Agent to answer questions and reference lecture materials.
                </p>
              </div>
            </div>
          </div>
        ) : (
          <div className="rounded-xl border border-border bg-surface-2/30 p-2.5 flex items-center justify-between gap-2">
            <span className="text-xs text-ink-3">No context attached</span>
            <span className="text-[10px] text-ink-3">Select in composer</span>
          </div>
        )}
      </section>

      {/* Agent Setup */}
      <section className="space-y-2">
        <p className="label-caps">Agent setup</p>
        <div className="rounded-xl border border-border bg-surface-2/30 divide-y divide-border/60 text-xs">
          <div className="flex items-center justify-between p-2.5">
            <span className="text-ink-3">Mode</span>
            <Badge variant={mode === "work" ? "accent" : "neutral"}>
              {mode === "work" ? "Work" : "Ask"}
            </Badge>
          </div>
          <div className="flex items-center justify-between p-2.5">
            <span className="text-ink-3">Model</span>
            <span className="font-medium text-ink-1 truncate max-w-40">
              {selectedModel?.label ?? "Not connected"}
            </span>
          </div>
          {aiConfig?.provider ? (
            <div className="flex items-center justify-between p-2.5">
              <span className="text-ink-3">Provider</span>
              <span className="text-ink-2 capitalize">{aiConfig.provider}</span>
            </div>
          ) : null}
        </div>
      </section>

      {/* Tool Capabilities & Permissions (Collapsible group) */}
      <section className="space-y-2">
        <details className="group rounded-xl border border-border bg-surface-2/30 transition-all">
          <summary className="flex cursor-pointer select-none items-center justify-between p-3 text-xs font-medium text-ink-2">
            <div className="flex items-center gap-1.5">
              <ShieldCheck className="h-3.5 w-3.5 text-accent" />
              <span>Available Tools ({capabilities.data?.tools.length ?? 8})</span>
            </div>
            <ChevronDown className="h-3.5 w-3.5 text-ink-3 transition-transform group-open:rotate-180" />
          </summary>
          <div className="border-t border-border/60 p-3 pt-2 space-y-2">
            <p className="text-[11px] text-ink-3 leading-snug">
              Tools operate within your local workspace. Actions that modify notes or build files require user approval.
            </p>
            <div className="space-y-1.5 pt-1">
              {(capabilities.data?.tools ?? []).map((tool) => (
                <div
                  key={tool.id}
                  className="flex items-center justify-between gap-2 rounded-lg bg-surface-1 p-2 border border-border/50 text-xs"
                >
                  <div className="min-w-0 flex-1">
                    <p className="font-medium text-ink-1 truncate">{tool.label}</p>
                    <p className="text-[10px] text-ink-3 truncate">{tool.description || tool.id}</p>
                  </div>
                  <Badge variant={tool.permission === "write" ? "warn" : "neutral"} className="shrink-0 text-[10px]">
                    {tool.permission === "write" ? "Write" : "Read"}
                  </Badge>
                </div>
              ))}
            </div>
          </div>
        </details>
      </section>

      {/* Tool Audit Trail link if runs exist */}
      {runs.length > 0 ? (
        <section className="space-y-2 pt-1">
          <p className="label-caps">Audit receipts</p>
          <button
            type="button"
            onClick={() => setReceiptsRunId(runs[0].id)}
            className="w-full flex items-center justify-between rounded-xl border border-border bg-surface-1 p-3 text-xs font-medium text-ink-2 hover:bg-surface-2 hover:text-ink-1 transition-colors"
          >
            <div className="flex items-center gap-2">
              <ShieldCheck className="h-4 w-4 text-accent" />
              <span>Inspect Tool Receipts</span>
            </div>
            <span className="text-[10px] text-ink-3 font-mono">
              {runs.length} run{runs.length === 1 ? "" : "s"}
            </span>
          </button>
        </section>
      ) : null}
    </div>
  );

  return (
    <div className="flex h-full min-h-0 flex-col gap-3">
      {/* Accessible PageHeader preserved for navigation & e2e expectations */}
      <PageHeader
        eyebrow="Your study space"
        title="Chat"
        className="shrink-0 [&_.label-caps]:mb-1 [&_h1]:font-sans [&_h1]:text-[24px] [&_h1]:font-semibold [&_h1]:tracking-tight"
        actions={
          <div className="flex items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setHistoryOpen((v) => !v)}
              className="lg:hidden"
              aria-label="Toggle history"
            >
              <History className="h-4 w-4" />
              Conversations
            </Button>
            <Button
              size="sm"
              onClick={newConversation}
              disabled={streaming || requesting}
              className="bg-accent text-paper hover:bg-accent/90"
            >
              <Plus className="h-4 w-4" />
              New chat
            </Button>
          </div>
        }
      />

      <AiUsageNotice ai={config.data?.ai} />

      {!aiEnabled ? (
        <div className="rounded-xl border border-warn/30 bg-warn-soft/50 px-4 py-3 text-sm text-warn flex items-center justify-between">
          <span>
            AI is offline. Connect a local or provider endpoint in{" "}
            <Link to="/settings" className="font-semibold underline">
              Settings
            </Link>{" "}
            to enable the Agent.
          </span>
        </div>
      ) : null}

      {/* Main tight workspace container: fixed height with collapsible history */}
      <div className="relative flex min-h-[500px] min-w-0 flex-1 overflow-hidden rounded-2xl border border-border bg-surface-1 shadow-[var(--k-shadow-soft)]">
        {/* Left History Panel (Desktop: collapsible 245px sidebar) */}
        {historyOpen ? (
          <aside
            className="hidden w-[245px] shrink-0 flex-col border-r border-border bg-surface-1/95 p-3 lg:flex min-h-0"
            aria-label="Conversation history"
          >
            {conversationHistoryPanel}
          </aside>
        ) : null}

        {/* Mobile History Drawer */}
        {historyOpen ? (
          <div className="fixed inset-0 z-40 lg:hidden">
            <div
              className="absolute inset-0 bg-ink-1/30 backdrop-blur-[2px]"
              onClick={() => setHistoryOpen(false)}
            />
            <aside
              className="relative flex h-full w-[260px] max-w-[85vw] flex-col border-r border-border bg-surface-1 shadow-2xl p-3"
              aria-label="Conversation history"
            >
              {conversationHistoryPanel}
            </aside>
          </div>
        ) : null}

        {/* Center Active Conversation Canvas */}
        <section className="flex min-w-0 flex-1 flex-col overflow-hidden bg-surface-1">
          {/* Header Bar */}
          <header className="flex h-13 shrink-0 items-center justify-between border-b border-border px-4 py-2 bg-surface-1/90 backdrop-blur-sm z-10">
            <div className="flex items-center gap-2.5 min-w-0">
              <button
                type="button"
                onClick={() => setHistoryOpen((v) => !v)}
                aria-label={historyOpen ? "Collapse history" : "Expand history"}
                className="inline-flex rounded-lg p-1.5 text-ink-3 hover:bg-surface-2 hover:text-ink-1 transition-colors"
                title={historyOpen ? "Collapse history" : "Expand history"}
              >
                {historyOpen ? (
                  <PanelLeftClose className="h-4 w-4" />
                ) : (
                  <PanelLeftOpen className="h-4 w-4" />
                )}
              </button>

              {renaming && selectedId ? (
                <form
                  onSubmit={submitRename}
                  className="flex items-center gap-1.5"
                >
                  <Input
                    aria-label="Conversation title"
                    value={titleDraft}
                    onChange={(event) => setTitleDraft(event.target.value)}
                    maxLength={160}
                    className="h-7 text-xs max-w-64"
                    autoFocus
                  />
                  <Button
                    type="submit"
                    size="sm"
                    disabled={rename.isPending || !titleDraft.trim()}
                  >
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
                <div className="flex items-center gap-1.5 min-w-0">
                  <h2 className="truncate text-sm font-semibold text-ink-1 max-w-[180px] sm:max-w-xs md:max-w-md">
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
                      className="rounded p-1 text-ink-3 hover:bg-surface-2 hover:text-ink-1 transition-colors"
                      title="Rename conversation"
                    >
                      <Pencil className="h-3 w-3" />
                    </button>
                  ) : null}
                </div>
              )}

              {/* Unobtrusive Ask/Work indicator */}
              <div className="hidden sm:flex items-center gap-1.5 pl-1">
                <span
                  className={cn(
                    "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10.5px] font-medium border",
                    mode === "work"
                      ? "border-accent/30 bg-accent-soft/70 text-accent font-semibold"
                      : "border-border bg-surface-2/80 text-ink-2",
                  )}
                >
                  {mode === "work" ? (
                    <Wrench className="h-2.5 w-2.5" />
                  ) : (
                    <Sparkles className="h-2.5 w-2.5" />
                  )}
                  <span>{mode === "work" ? "Work" : "Ask"}</span>
                </span>
              </div>
            </div>

            <div className="flex items-center gap-1">
              {/* Contextual Inspector Toggle Button */}
              <button
                type="button"
                aria-label={inspectorOpen ? "Close details" : "Conversation details"}
                title={inspectorOpen ? "Close details" : "Open conversation details"}
                aria-expanded={inspectorOpen}
                onClick={() => setInspectorOpen((v) => !v)}
                className={cn(
                  "inline-flex h-8 items-center gap-1.5 rounded-lg border px-2.5 text-xs font-medium transition-colors",
                  inspectorOpen
                    ? "border-accent/40 bg-accent-soft text-accent"
                    : "border-border bg-surface-1 text-ink-2 hover:bg-surface-2 hover:text-ink-1",
                )}
              >
                <SlidersHorizontal className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Details</span>
              </button>

              {/* Secondary More Options Dropdown Menu */}
              {conversation.data ? (
                <div ref={moreMenuRef} className="relative">
                  <button
                    type="button"
                    aria-label="Conversation options"
                    aria-haspopup="menu"
                    aria-expanded={moreMenuOpen}
                    title="Conversation options"
                    onClick={() => setMoreMenuOpen((v) => !v)}
                    className={cn(
                      "rounded-lg p-1.5 text-ink-3 hover:bg-surface-2 hover:text-ink-1 transition-colors",
                      moreMenuOpen && "bg-surface-2 text-ink-1",
                    )}
                  >
                    <MoreHorizontal className="h-4 w-4" />
                  </button>

                  {moreMenuOpen ? (
                    <div
                      role="menu"
                      aria-label="Conversation menu"
                      className="absolute right-0 top-full mt-1.5 z-30 w-52 rounded-xl border border-border bg-surface-1 p-1 shadow-xl animate-in fade-in zoom-in-95 duration-100"
                    >
                      <button
                        type="button"
                        role="menuitem"
                        aria-label="Rename conversation"
                        onClick={() => {
                          setTitleDraft(conversation.data?.title ?? "");
                          setRenaming(true);
                          setMoreMenuOpen(false);
                        }}
                        className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs font-medium text-ink-2 hover:bg-surface-2 hover:text-ink-1 transition-colors"
                      >
                        <Pencil className="h-3.5 w-3.5 text-ink-3" />
                        <span>Rename conversation</span>
                      </button>

                      {runs.length > 0 ? (
                        <button
                          type="button"
                          role="menuitem"
                          aria-label="Inspect tool receipts"
                          onClick={() => {
                            setReceiptsRunId(runs[0].id);
                            setMoreMenuOpen(false);
                          }}
                          className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs font-medium text-ink-2 hover:bg-surface-2 hover:text-ink-1 transition-colors"
                        >
                          <ShieldCheck className="h-3.5 w-3.5 text-accent" />
                          <span>Audit receipts</span>
                        </button>
                      ) : null}

                      <button
                        type="button"
                        role="menuitem"
                        aria-label={
                          conversation.data?.archived
                            ? "Restore conversation"
                            : "Archive conversation"
                        }
                        onClick={() => {
                          archive.mutate(!conversation.data?.archived);
                          setMoreMenuOpen(false);
                        }}
                        disabled={streaming || archive.isPending}
                        className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs font-medium text-ink-2 hover:bg-surface-2 hover:text-ink-1 transition-colors"
                      >
                        {conversation.data?.archived ? (
                          <>
                            <ArchiveRestore className="h-3.5 w-3.5 text-ink-3" />
                            <span>Restore conversation</span>
                          </>
                        ) : (
                          <>
                            <Archive className="h-3.5 w-3.5 text-ink-3" />
                            <span>Archive conversation</span>
                          </>
                        )}
                      </button>

                      <div className="my-1 border-t border-border" />

                      <button
                        type="button"
                        role="menuitem"
                        aria-label="Delete conversation"
                        onClick={() => {
                          setDeleteOpen(true);
                          setMoreMenuOpen(false);
                        }}
                        disabled={streaming || remove.isPending}
                        className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs font-medium text-danger hover:bg-danger-soft/60 transition-colors"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        <span>Delete conversation</span>
                      </button>
                    </div>
                  ) : null}
                </div>
              ) : null}
            </div>
          </header>

          {/* Reconnecting banner if SSE was interrupted */}
          {reconnectingAttempt > 0 ? (
            <div className="flex items-center gap-2 border-b border-warn/30 bg-warn-soft/70 px-4 py-1.5 text-xs text-warn font-medium">
              <RefreshCw className="h-3.5 w-3.5 animate-spin" />
              <span>
                Reconnecting Agent stream (attempt {reconnectingAttempt}/5)...
              </span>
            </div>
          ) : null}

          {/* Message Stream: Bounded Single Scroll Canvas with Comfortable Maximum Width */}
          <div
            ref={scrollContainerRef}
            onScroll={handleScroll}
            className="flex-1 overflow-y-auto bg-paper/30 px-4 py-5 md:px-7 relative"
          >
            <div className="max-w-3xl mx-auto w-full space-y-5">
              {conversation.isPending && selectedId ? (
                <div className="flex items-center justify-center gap-2 py-20 text-xs text-ink-3">
                  <Spinner /> Loading conversation...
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
                    approving={
                      approvingRunId === runForMessage(runs, message.id)?.id
                    }
                    onInspectReceipts={(id) => setReceiptsRunId(id)}
                    onOpenLearning={openLearningItem}
                  />
                ))
              ) : (
                /* Useful compact empty state */
                <div className="flex min-h-[300px] flex-col items-center justify-center p-6 text-center">
                  <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-accent text-white shadow-sm">
                    <Sparkles className="h-5 w-5" />
                  </div>
                  <h3 className="mt-3 text-sm font-semibold text-ink-1">
                    Kivora Agent Workspace
                  </h3>
                  <p className="mt-1 max-w-sm text-xs text-ink-3 leading-relaxed">
                    Ask conceptual questions or switch to Work to inspect course
                    context, plan deliverables, and generate professional files.
                  </p>

                  <div className="mt-6 grid max-w-md gap-2 sm:grid-cols-2 text-left">
                    <button
                      type="button"
                      onClick={() => {
                        setModeOverride("ask");
                        setDraft("Explain the core difference between eigenvectors and eigenvalues.");
                      }}
                      className="rounded-xl border border-border bg-surface-2/40 p-2.5 text-xs transition-colors hover:border-accent/40 hover:bg-surface-2"
                    >
                      <span className="font-semibold text-ink-1 flex items-center gap-1.5">
                        <Sparkles className="h-3.5 w-3.5 text-accent" /> Ask a concept
                      </span>
                      <span className="mt-1 block text-[11px] text-ink-3">
                        Ask about lecture topics or notes with citations
                      </span>
                    </button>

                    <button
                      type="button"
                      onClick={() => {
                        setModeOverride("work");
                        setDraft("Summarize my latest lecture note into 3 actionable bullets.");
                      }}
                      className="rounded-xl border border-border bg-surface-2/40 p-2.5 text-xs transition-colors hover:border-accent/40 hover:bg-surface-2"
                    >
                      <span className="font-semibold text-ink-1 flex items-center gap-1.5">
                        <Wrench className="h-3.5 w-3.5 text-accent" /> Summarize note
                      </span>
                      <span className="mt-1 block text-[11px] text-ink-3">
                        Update a note with a concise 3-bullet summary
                      </span>
                    </button>

                    <button
                      type="button"
                      onClick={() => {
                        setModeOverride("work");
                        setDraft("Break down the upcoming assignment checklist.");
                      }}
                      className="rounded-xl border border-border bg-surface-2/40 p-2.5 text-xs transition-colors hover:border-accent/40 hover:bg-surface-2"
                    >
                      <span className="font-semibold text-ink-1 flex items-center gap-1.5">
                        <ListTodo className="h-3.5 w-3.5 text-accent" /> Plan assignment
                      </span>
                      <span className="mt-1 block text-[11px] text-ink-3">
                        Add structured milestone sub-tasks to an assignment
                      </span>
                    </button>

                    <button
                      type="button"
                      onClick={() => {
                        setModeOverride("work");
                        setDraft("Create a linear algebra revision guide markdown file.");
                      }}
                      className="rounded-xl border border-border bg-surface-2/40 p-2.5 text-xs transition-colors hover:border-accent/40 hover:bg-surface-2"
                    >
                      <span className="font-semibold text-ink-1 flex items-center gap-1.5">
                        <FileCode2 className="h-3.5 w-3.5 text-accent" /> Build artifact
                      </span>
                      <span className="mt-1 block text-[11px] text-ink-3">
                        Generate validated reports, slides, or revision docs
                      </span>
                    </button>
                  </div>
                </div>
              )}
              <div ref={messagesEndRef} />
            </div>

            {/* Floating button to jump to latest message when scrolled up */}
            {showScrollBottom ? (
              <div className="sticky bottom-2 flex justify-center pointer-events-none">
                <button
                  type="button"
                  onClick={() => scrollToBottom(true)}
                  aria-label="Scroll to latest messages"
                  className="pointer-events-auto inline-flex items-center gap-1.5 rounded-full border border-border bg-surface-1/95 px-3 py-1.5 text-xs font-medium text-ink-2 shadow-lg backdrop-blur hover:bg-surface-2 hover:text-ink-1 transition-all"
                >
                  <ArrowDown className="h-3.5 w-3.5 text-accent" />
                  <span>Latest messages</span>
                </button>
              </div>
            ) : null}
          </div>

          {/* Anchored Bottom Redesigned Composer */}
          <div className="shrink-0 border-t border-border bg-surface-1 p-3">
            <div className="max-w-3xl mx-auto w-full">
              {selectedContextLabel ? (
                <div className="mb-2 flex items-center gap-1.5">
                  <span className="rounded-full bg-accent-soft px-2.5 py-0.5 text-[11px] font-medium text-accent flex items-center gap-1">
                    <span>Context: {selectedContextLabel}</span>
                    <button
                      type="button"
                      onClick={() => setContextValueState("")}
                      aria-label="Clear context"
                      className="rounded-full p-0.5 hover:bg-surface-2 hover:text-ink-1"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </span>
                </div>
              ) : null}

              <form
                onSubmit={(event) => {
                  event.preventDefault();
                  void sendMessage();
                }}
                className="rounded-2xl border border-border bg-surface-2/40 p-2 transition-all focus-within:border-accent/40 focus-within:bg-surface-1 focus-within:ring-2 focus-within:ring-accent/10"
              >
                {mode === "ask" && !modeHintDismissed && (uploadFiles.length > 0 || contextValueState) ? (
                  <div className="mx-1 mb-2 flex flex-wrap items-center gap-2 rounded-xl border border-accent/25 bg-accent-soft/40 px-3 py-2 text-[11px] text-ink-1">
                    <Wrench className="h-3.5 w-3.5 shrink-0 text-accent" />
                    <span className="min-w-0 flex-1 leading-snug">
                      {uploadFiles.length
                        ? "You have files attached."
                        : "You have workspace context selected."}{" "}
                      Work mode can act on them — read them, edit notes, and build
                      files. Ask mode only reads them to answer.
                    </span>
                    <button
                      type="button"
                      onClick={() => setModeOverride("work")}
                      disabled={streaming}
                      className="shrink-0 rounded-lg bg-accent px-2.5 py-1 text-[11px] font-semibold text-paper hover:bg-accent/90 disabled:opacity-50"
                    >
                      Switch to Work
                    </button>
                    <button
                      type="button"
                      onClick={() => setModeHintDismissed(true)}
                      aria-label="Dismiss mode suggestion"
                      className="shrink-0 rounded-md p-1 text-ink-3 hover:text-ink-1"
                    >
                      <X className="h-3 w-3" />
                    </button>
                  </div>
                ) : null}

                {uploadFiles.length ? (
                  <div className="flex flex-wrap gap-1.5 px-2 pb-2">
                    {uploadFiles.map((file, index) => (
                      <span
                        key={`${file.name}-${index}`}
                        className="inline-flex max-w-full items-center gap-1 rounded-lg border border-border bg-surface-1 px-2 py-1 text-[11px] text-ink-2"
                      >
                        <Paperclip className="h-3 w-3 shrink-0" />
                        <span className="max-w-52 truncate">{file.name}</span>
                        <button
                          type="button"
                          aria-label={`Remove ${file.name}`}
                          onClick={() =>
                            setUploadFiles((current) =>
                              current.filter((_, itemIndex) => itemIndex !== index),
                            )
                          }
                          className="ml-1 text-ink-3 hover:text-danger"
                        >
                          <X className="h-3 w-3" />
                        </button>
                      </span>
                    ))}
                  </div>
                ) : null}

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
                  rows={2}
                  maxLength={20_000}
                  placeholder={
                    mode === "ask"
                      ? "Ask about a concept, note, assignment, or course..."
                      : "Describe the task or file to build in Work mode..."
                  }
                  disabled={!aiEnabled || streaming}
                  className="min-h-16 max-h-48 resize-none border-0 bg-transparent px-2.5 py-1.5 text-xs focus:ring-0 text-ink-1 placeholder:text-ink-3"
                />

                <div className="flex flex-wrap items-center justify-between gap-2 border-t border-border/50 pt-2 px-1">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <input
                      ref={uploadInputRef}
                      type="file"
                      multiple
                      className="sr-only"
                      aria-label="Attach files to Agent message"
                      accept=".pdf,.docx,.pptx,.xlsx,.txt,.md,.csv,.py,.js,.ts,.sql,.ipynb,.png,.jpg,.jpeg"
                      onChange={(event) => {
                        const selected = Array.from(event.target.files ?? []);
                        setUploadFiles((current) => [...current, ...selected].slice(0, 12));
                        event.currentTarget.value = "";
                      }}
                    />

                    {/* Compact Attachment Button */}
                    <button
                      type="button"
                      aria-label="Attach files"
                      title="Attach course files, assignment briefs, or other references"
                      onClick={() => uploadInputRef.current?.click()}
                      disabled={streaming || requesting}
                      className="inline-flex h-8 items-center gap-1 rounded-lg border border-border bg-surface-1 px-2.5 text-[11px] font-medium text-ink-2 hover:bg-surface-2 hover:text-ink-1 disabled:opacity-50 transition-colors"
                    >
                      <Paperclip className="h-3.5 w-3.5" />
                      <span className="hidden sm:inline">Attach</span>
                    </button>

                    {/* Compact Tools Menu (Quiz & Flashcards) */}
                    <div ref={toolsMenuRef} className="relative">
                      <button
                        type="button"
                        aria-label="Study tools"
                        aria-haspopup="menu"
                        aria-expanded={toolsMenuOpen}
                        onClick={() => setToolsMenuOpen((v) => !v)}
                        disabled={streaming || requesting || !aiEnabled}
                        className={cn(
                          "inline-flex h-8 items-center gap-1 rounded-lg border border-border bg-surface-1 px-2.5 text-[11px] font-medium text-ink-2 hover:bg-surface-2 hover:text-ink-1 disabled:opacity-50 transition-colors",
                          toolsMenuOpen && "bg-surface-2 text-ink-1 border-accent/40",
                        )}
                      >
                        <Wrench className="h-3.5 w-3.5 text-accent" />
                        <span>Tools</span>
                        <ChevronDown className="h-3 w-3 text-ink-3" />
                      </button>

                      {toolsMenuOpen ? (
                        <div
                          role="menu"
                          aria-label="Study tools menu"
                          className="absolute bottom-full left-0 mb-1.5 z-30 w-48 rounded-xl border border-border bg-surface-1 p-1 shadow-xl animate-in fade-in zoom-in-95 duration-100"
                        >
                          <button
                            type="button"
                            role="menuitem"
                            onClick={() => {
                              setQuizDialogOpen(true);
                              setToolsMenuOpen(false);
                            }}
                            className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs font-medium text-ink-2 hover:bg-surface-2 hover:text-ink-1 transition-colors"
                          >
                            <ClipboardList className="h-3.5 w-3.5 text-accent" />
                            <span>Practice Quiz...</span>
                          </button>
                          <button
                            type="button"
                            role="menuitem"
                            onClick={() => {
                              void requestFlashcards();
                              setToolsMenuOpen(false);
                            }}
                            className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs font-medium text-ink-2 hover:bg-surface-2 hover:text-ink-1 transition-colors"
                          >
                            <Layers className="h-3.5 w-3.5 text-accent" />
                            <span>Flashcard Deck...</span>
                          </button>
                        </div>
                      ) : null}
                    </div>

                    {/* Mode switcher: Ask / Work */}
                    <div className="inline-flex rounded-lg bg-surface-1 border border-border/80 p-0.5 shadow-xs">
                      {(["ask", "work"] as const).map((item) => (
                        <button
                          key={item}
                          type="button"
                          aria-pressed={mode === item}
                          onClick={() => setModeOverride(item)}
                          disabled={streaming}
                          className={cn(
                            "inline-flex h-7 items-center gap-1.5 rounded-md px-2 text-[11px] font-medium transition-colors",
                            mode === item
                              ? "bg-accent-soft text-accent font-semibold"
                              : "text-ink-3 hover:text-ink-1",
                          )}
                        >
                          {item === "ask" ? (
                            <Sparkles className="h-3 w-3" />
                          ) : (
                            <Wrench className="h-3 w-3" />
                          )}
                          {item === "ask" ? "Ask" : "Work"}
                        </button>
                      ))}
                    </div>

                    {/* Model Selector */}
                    <Select
                      aria-label="Chat model"
                      value={selectedModel?.id ?? ""}
                      onChange={(event) => setRequestedModelId(event.target.value)}
                      disabled={!models.length || streaming}
                      className="h-8 w-auto max-w-44 text-[11px] bg-surface-1"
                    >
                      {models.map((item) => (
                        <option key={item.id} value={item.id}>
                          {item.label} · {item.model}
                        </option>
                      ))}
                    </Select>

                    {/* Context Picker */}
                    <ContextPicker
                      value={contextValueState}
                      selectedLabel={selectedContextLabel ?? null}
                      groups={contextGroups}
                      disabled={streaming}
                      onChange={setContextValueState}
                    />
                  </div>

                  <div className="flex items-center gap-2">
                    <span className="hidden text-[10px] text-ink-3 lg:inline">
                      Enter to send · Shift+Enter for new line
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
                        className="gap-1.5"
                      >
                        <Square className="h-3 w-3 text-danger" />
                        Stop
                      </Button>
                    ) : (
                      <Button
                        type="submit"
                        size="sm"
                        disabled={
                          (!draft.trim() && !uploadFiles.length) ||
                          !aiEnabled ||
                          requesting ||
                          !selectedModel
                        }
                        aria-label="Send message"
                        className="gap-1.5 bg-accent text-paper hover:bg-accent/90"
                      >
                        {requesting ? (
                          <Spinner />
                        ) : (
                          <Send className="h-3.5 w-3.5" />
                        )}
                        Send
                      </Button>
                    )}
                  </div>
                </div>
              </form>
            </div>
          </div>
        </section>

        {/* Right Inspector Panel (Desktop: 300px panel when open, closed by default) */}
        {inspectorOpen ? (
          <aside
            aria-label="Conversation context"
            tabIndex={0}
            className="hidden w-[300px] shrink-0 flex-col border-l border-border bg-surface-1/95 lg:flex min-h-0 overflow-hidden"
          >
            {inspectorPanel}
          </aside>
        ) : null}

        {/* Mobile Inspector Drawer */}
        {inspectorOpen ? (
          <div className="fixed inset-0 z-40 lg:hidden">
            <div
              className="absolute inset-0 bg-ink-1/30 backdrop-blur-[2px]"
              onClick={() => setInspectorOpen(false)}
            />
            <aside
              aria-label="Conversation context"
              tabIndex={0}
              className="absolute right-0 top-0 flex h-full w-[310px] max-w-[85vw] flex-col border-l border-border bg-surface-1 shadow-2xl p-4 overflow-y-auto"
            >
              {inspectorPanel}
            </aside>
          </div>
        ) : null}
      </div>

      <ConfirmDialog
        open={deleteOpen}
        title="Delete this conversation?"
        description="Its messages, runs, and tool receipts will be deleted. Generated files remain in Files."
        confirmText="DELETE"
        confirmLabel="Delete conversation"
        busy={remove.isPending}
        onCancel={() => setDeleteOpen(false)}
        onConfirm={() => remove.mutate()}
      />

      <ReceiptsDrawer
        runId={receiptsRunId}
        open={Boolean(receiptsRunId)}
        onClose={() => setReceiptsRunId(null)}
      />
      <QuizCountDialog
        open={quizDialogOpen}
        count={quizQuestionCount}
        onChange={setQuizQuestionCount}
        onClose={() => setQuizDialogOpen(false)}
        onCreate={requestInteractiveQuiz}
      />
      {learningOverlay ? <LearningOverlay learning={learningOverlay} onClose={() => setLearningOverlay(null)} onReteach={reteachWeakTopics} /> : null}
    </div>
  );
}
