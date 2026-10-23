import { Check, ListChecks, Pencil, Plus, RotateCcw, Trash2, X } from "lucide-react";
import { useState } from "react";
import { toast } from "sonner";
import { ConfirmDialog } from "./ConfirmDialog";
import { Badge } from "./ui/Badge";
import { Button } from "./ui/Button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "./ui/Card";
import { Input } from "./ui/Input";
import { Spinner } from "./ui/Spinner";
import {
  api,
  type PlanStatus,
  type PlanStep,
  type PlanStepStatus,
  type RubricStatus,
  type WorkPlan,
} from "../lib/api";

const PLAN_STATUS_LABELS: Record<PlanStatus, string> = {
  draft: "Draft — review and edit",
  approved: "Approved",
  running: "Running",
  completed: "Completed",
  failed: "Failed",
  cancelled: "Cancelled",
};

const PLAN_STATUS_VARIANTS: Record<
  PlanStatus,
  "neutral" | "accent" | "success" | "warn" | "danger"
> = {
  draft: "neutral",
  approved: "accent",
  running: "accent",
  completed: "success",
  failed: "danger",
  cancelled: "warn",
};

const STEP_STATUS_LABELS: Record<PlanStepStatus, string> = {
  pending: "Pending",
  in_progress: "In progress",
  done: "Done",
  failed: "Failed",
  skipped: "Skipped",
};

const STEP_STATUS_VARIANTS: Record<
  PlanStepStatus,
  "neutral" | "accent" | "success" | "warn" | "danger"
> = {
  pending: "neutral",
  in_progress: "accent",
  done: "success",
  failed: "danger",
  skipped: "warn",
};

const RUBRIC_STATUS_LABELS: Record<RubricStatus, string> = {
  unverified: "Unverified",
  met: "Met",
  unmet: "Unmet",
  needs_review: "Needs review",
};

const RUBRIC_STATUS_VARIANTS: Record<
  RubricStatus,
  "neutral" | "success" | "warn" | "danger"
> = {
  unverified: "neutral",
  met: "success",
  unmet: "danger",
  needs_review: "warn",
};

interface StepDraft {
  title: string;
  detail: string;
  acceptance: string;
  depends_on: number[];
}

function toDraft(step: PlanStep): StepDraft {
  return {
    title: step.title,
    detail: step.detail,
    acceptance: step.acceptance,
    depends_on: [...step.depends_on],
  };
}

function MetaList({ label, items }: { label: string; items: string[] }) {
  if (items.length === 0) return null;
  return (
    <div className="text-xs leading-5">
      <span className="font-medium text-ink-2">{label}: </span>
      <span className="text-ink-3">{items.join(" · ")}</span>
    </div>
  );
}

export function PlanCard({
  plan,
  onChanged,
}: {
  plan: WorkPlan;
  onChanged: () => void;
}) {
  const [editSteps, setEditSteps] = useState(false);
  const [drafts, setDrafts] = useState<StepDraft[]>([]);
  const [busy, setBusy] = useState(false);
  const [deleteOpen, setDeleteOpen] = useState(false);

  const editable = plan.status === "draft" || plan.status === "failed";

  function fail(error: Error, title: string) {
    toast.error(title, { description: error.message });
  }

  async function run(action: () => Promise<unknown>, success: string) {
    setBusy(true);
    try {
      await action();
      toast.success(success);
      onChanged();
    } catch (error) {
      fail(error as Error, "The plan change was rejected");
    } finally {
      setBusy(false);
    }
  }

  function startEditing() {
    setDrafts(plan.steps.map(toDraft));
    setEditSteps(true);
  }

  async function saveSteps() {
    if (drafts.some((draft) => !draft.title.trim())) {
      toast.error("Every step needs a title");
      return;
    }
    await run(
      () =>
        api.replacePlanSteps(
          plan.id,
          drafts.map((draft) => ({
            title: draft.title.trim(),
            detail: draft.detail.trim(),
            acceptance: draft.acceptance.trim(),
            depends_on: draft.depends_on,
          })),
        ),
      "Plan steps updated",
    );
    setEditSteps(false);
  }

  const running = plan.status === "running";

  return (
    <Card>
      <CardHeader className="flex flex-row items-start justify-between gap-3">
        <div className="min-w-0">
          <CardTitle className="flex items-center gap-2 text-base">
            <ListChecks className="h-4 w-4 text-accent" />
            Work plan
            <Badge variant={PLAN_STATUS_VARIANTS[plan.status]}>
              {PLAN_STATUS_LABELS[plan.status]}
            </Badge>
          </CardTitle>
          {plan.goal ? (
            <CardDescription className="line-clamp-2">{plan.goal}</CardDescription>
          ) : null}
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          {busy ? <Spinner /> : null}
          {editable && !editSteps ? (
            <Button size="sm" variant="secondary" onClick={startEditing}>
              <Pencil className="h-3 w-3" />
              Edit steps
            </Button>
          ) : null}
          {editSteps ? (
            <>
              <Button
                size="sm"
                variant="secondary"
                onClick={() =>
                  setDrafts((current) => [
                    ...current,
                    {
                      title: "",
                      detail: "",
                      acceptance: "",
                      depends_on:
                        current.length > 0 ? [current.length - 1] : [],
                    },
                  ])
                }
              >
                <Plus className="h-3 w-3" />
                Add
              </Button>
              <Button
                size="sm"
                onClick={() => void saveSteps()}
                disabled={busy}
              >
                <Check className="h-3 w-3" />
                Save
              </Button>
              <Button
                size="sm"
                variant="ghost"
                onClick={() => setEditSteps(false)}
              >
                <X className="h-3 w-3" />
                Cancel
              </Button>
            </>
          ) : null}
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="space-y-1">
          <MetaList label="Deliverables" items={plan.deliverables} />
          <MetaList label="Constraints" items={plan.constraints} />
          <MetaList label="Assumptions" items={plan.assumptions} />
          <MetaList label="Risks" items={plan.risks} />
        </div>

        {editSteps ? (
          <div className="space-y-3">
            {drafts.map((draft, index) => (
              <div
                key={index}
                className="rounded-xl border border-border bg-surface-1 p-3"
              >
                <div className="flex items-center gap-2">
                  <Badge variant="neutral">{index + 1}</Badge>
                  <Input
                    value={draft.title}
                    onChange={(event) =>
                      setDrafts((current) =>
                        current.map((item, position) =>
                          position === index
                            ? { ...item, title: event.target.value }
                            : item,
                        ),
                      )
                    }
                    placeholder="Step title"
                    aria-label={`Step ${index + 1} title`}
                    maxLength={200}
                  />
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-label={`Remove step ${index + 1}`}
                    onClick={() =>
                      setDrafts((current) =>
                        current.filter((_, position) => position !== index),
                      )
                    }
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </Button>
                </div>
                <textarea
                  className="mt-2 w-full rounded-lg border border-border bg-surface-1 px-2.5 py-1.5 text-xs text-ink-1 outline-2 focus:outline-accent"
                  rows={2}
                  value={draft.detail}
                  placeholder="How this step gets done"
                  aria-label={`Step ${index + 1} detail`}
                  maxLength={5000}
                  onChange={(event) =>
                    setDrafts((current) =>
                      current.map((item, position) =>
                        position === index
                          ? { ...item, detail: event.target.value }
                          : item,
                      ),
                    )
                  }
                />
                <input
                  className="mt-2 w-full rounded-lg border border-border bg-surface-1 px-2.5 py-1.5 text-xs text-ink-1 outline-2 focus:outline-accent"
                  value={draft.acceptance}
                  placeholder="Acceptance criterion (how you will know it is done)"
                  aria-label={`Step ${index + 1} acceptance criterion`}
                  maxLength={2000}
                  onChange={(event) =>
                    setDrafts((current) =>
                      current.map((item, position) =>
                        position === index
                          ? { ...item, acceptance: event.target.value }
                          : item,
                      ),
                    )
                  }
                />
                {drafts.length > 1 ? (
                  <div className="mt-2 flex flex-wrap items-center gap-2 text-[11px] text-ink-3">
                    Depends on:
                    {drafts.map((_, other) =>
                      other === index ? null : (
                        <label
                          key={other}
                          className="flex items-center gap-1 rounded-md border border-border px-1.5 py-0.5"
                        >
                          <input
                            type="checkbox"
                            checked={draft.depends_on.includes(other)}
                            onChange={(event) =>
                              setDrafts((current) =>
                                current.map((item, position) =>
                                  position === index
                                    ? {
                                        ...item,
                                        depends_on: event.target.checked
                                          ? [...item.depends_on, other].sort(
                                              (a, b) => a - b,
                                            )
                                          : item.depends_on.filter(
                                              (value) => value !== other,
                                            ),
                                      }
                                    : item,
                                ),
                              )
                            }
                          />
                          {other + 1}
                        </label>
                      ),
                    )}
                  </div>
                ) : null}
              </div>
            ))}
            {plan.rubric.length > 0 ? (
              <p className="text-[11px] text-ink-3">
                Rubric criteria re-check their step mapping when you approve.
              </p>
            ) : null}
          </div>
        ) : (
          <ol className="space-y-2">
            {plan.steps.map((step) => (
              <li
                key={step.id}
                className="rounded-xl border border-border bg-surface-1 p-3"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <Badge variant="neutral">{step.position + 1}</Badge>
                  <span className="text-sm font-medium text-ink-1">
                    {step.title}
                  </span>
                  <Badge variant={STEP_STATUS_VARIANTS[step.status]}>
                    {STEP_STATUS_LABELS[step.status]}
                  </Badge>
                  {step.attempts > 0 ? (
                    <span className="text-[11px] text-ink-3">
                      attempt {step.attempts}
                    </span>
                  ) : null}
                  {step.depends_on.length > 0 ? (
                    <span className="text-[11px] text-ink-3">
                      after step {step.depends_on.map((n) => n + 1).join(", ")}
                    </span>
                  ) : null}
                </div>
                {step.detail ? (
                  <p className="mt-1 text-xs leading-5 text-ink-3">{step.detail}</p>
                ) : null}
                {step.acceptance ? (
                  <p className="mt-1 text-xs leading-5 text-ink-2">
                    <span className="font-medium">Accepts: </span>
                    {step.acceptance}
                  </p>
                ) : null}
                {step.output ? (
                  <p className="mt-1 truncate text-xs text-ink-3">
                    <span className="font-medium">Output: </span>
                    {step.output}
                  </p>
                ) : null}
                {step.verification ? (
                  <p className="mt-1 text-[11px] text-ink-3">
                    <span className="font-medium">Verified: </span>
                    {String(step.verification.detail ?? step.verification.ok)}
                  </p>
                ) : null}
              </li>
            ))}
          </ol>
        )}

        {plan.rubric.length > 0 && !editSteps ? (
          <div className="rounded-xl border border-border bg-surface-1 p-3">
            <p className="mb-2 text-xs font-medium text-ink-2">Rubric checks</p>
            <ul className="space-y-1.5">
              {plan.rubric.map((criterion) => (
                <li key={criterion.id} className="text-xs text-ink-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge variant={RUBRIC_STATUS_VARIANTS[criterion.status]}>
                      {RUBRIC_STATUS_LABELS[criterion.status]}
                    </Badge>
                    <span>{criterion.text}</span>
                    {criterion.step_position !== null ? (
                      <span className="text-[11px] text-ink-3">
                        step {criterion.step_position + 1}
                      </span>
                    ) : null}
                  </div>
                  {criterion.evidence ? (
                    <p className="mt-0.5 pl-1 text-[11px] text-ink-3">
                      {criterion.evidence}
                    </p>
                  ) : null}
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        <div className="flex flex-wrap items-center gap-1.5">
          {plan.status === "draft" ? (
            <Button
              size="sm"
              onClick={() => void run(() => api.transitionPlan(plan.id, "approved"), "Plan approved — ready to run")}
            >
              <Check className="h-3 w-3" />
              Approve plan
            </Button>
          ) : null}
          {plan.status === "approved" ? (
            <>
              <Button
                size="sm"
                onClick={() => void run(() => api.transitionPlan(plan.id, "running"), "Plan started")}
              >
                Start work
              </Button>
              <Button
                size="sm"
                variant="secondary"
                onClick={() => void run(() => api.transitionPlan(plan.id, "draft"), "Plan unlocked for editing")}
              >
                <Pencil className="h-3 w-3" />
                Back to draft
              </Button>
            </>
          ) : null}
          {plan.status === "failed" && !editSteps ? (
            <Button
              size="sm"
              variant="secondary"
              onClick={() => void run(() => api.transitionPlan(plan.id, "running"), "Plan restarted")}
            >
              <RotateCcw className="h-3 w-3" />
              Start again
            </Button>
          ) : null}
          {plan.status === "cancelled" ? (
            <Button
              size="sm"
              variant="secondary"
              onClick={() => void run(() => api.transitionPlan(plan.id, "draft"), "Plan moved back to draft")}
            >
              <RotateCcw className="h-3 w-3" />
              Re-draft
            </Button>
          ) : null}
          {running ? (
            <Button
              size="sm"
              variant="danger"
              onClick={() => void run(() => api.transitionPlan(plan.id, "cancelled"), "Plan cancelled")}
            >
              <X className="h-3 w-3" />
              Cancel plan
            </Button>
          ) : null}
          <Button
            size="sm"
            variant="ghost"
            onClick={() => setDeleteOpen(true)}
          >
            <Trash2 className="h-3 w-3" />
            Delete plan
          </Button>
        </div>
      </CardContent>
      <ConfirmDialog
        open={deleteOpen}
        title="Delete this work plan?"
        description="The plan and its steps are removed. Files the agent already created stay in Files."
        confirmText="DELETE"
        onConfirm={() => {
          setDeleteOpen(false);
          void run(() => api.deletePlan(plan.id), "Plan deleted");
        }}
        onCancel={() => setDeleteOpen(false)}
      />
    </Card>
  );
}
