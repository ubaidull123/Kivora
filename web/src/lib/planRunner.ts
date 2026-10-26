// The plan producer (Phase 17): run an approved plan step by step and
// package the verified deliverables — one click, no per-file prompting.
// The backend remains the authority: step statuses, evidence, and approvals
// all live there, so reloading the page never loses progress.

import {
  api,
  type PackageOut,
  type WorkPlan,
} from "./api";
import { probeSandbox, runNotebookInSandbox } from "./sandbox/runner";

export interface PlanRunProgress {
  phase:
    | "preparing"
    | "step"
    | "executing"
    | "packaging"
    | "done"
    | "stopped"
    | "needs_approval"
    | "failed";
  stepIndex?: number;
  stepTotal?: number;
  stepTitle?: string;
  message: string;
}

export interface PlanRunResult {
  status: "completed" | "stopped" | "needs_approval" | "failed";
  message: string;
  package?: PackageOut;
}

const POLL_MS = 1_500;
const RUN_TIMEOUT_MS = 6 * 60 * 1_000;
const FINAL_RUN_STATUSES = new Set([
  "completed",
  "failed",
  "cancelled",
  "interrupted",
]);

export function cellSource(cell: { source: unknown }): string {
  const source = cell.source;
  if (typeof source === "string") return source;
  if (Array.isArray(source)) return source.map(String).join("");
  return String(source ?? "");
}

export function buildExecutedNotebook(
  raw: Record<string, unknown>,
  run: Awaited<ReturnType<typeof runNotebookInSandbox>>,
): string {
  const executed: Record<string, unknown> = JSON.parse(JSON.stringify(raw));
  const cells = executed.cells as Array<Record<string, unknown>>;
  const runByIndex = new Map(run.cells.map((cell) => [cell.index, cell]));
  let codeIndex = 0;
  for (const cell of cells) {
    if (cell.cell_type !== "code") continue;
    const result = runByIndex.get(codeIndex);
    cell.execution_count = codeIndex + 1;
    const outputs: Array<Record<string, unknown>> = [];
    if (result?.stdout) {
      outputs.push({ output_type: "stream", name: "stdout", text: result.stdout });
    }
    if (result?.result) {
      outputs.push({
        output_type: "execute_result",
        data: { "text/plain": result.result },
        metadata: {},
      });
    }
    if (result?.error) {
      const lines = result.error.split("\n").filter(Boolean);
      const last = lines[lines.length - 1] ?? "Error";
      const [ename, ...rest] = last.split(":");
      outputs.push({
        output_type: "error",
        ename: ename.trim() || "Error",
        evalue: rest.join(":").trim(),
        traceback: lines.slice(-6),
      });
    }
    cell.outputs = outputs;
    codeIndex += 1;
  }
  return JSON.stringify(executed);
}

async function waitForRun(
  runId: string,
  shouldStop: () => boolean,
): Promise<string> {
  const started = Date.now();
  while (Date.now() - started < RUN_TIMEOUT_MS) {
    if (shouldStop()) {
      await api.cancelAgentRun(runId).catch(() => {});
      return "cancelled";
    }
    const response = await api.agentRun(runId);
    const status = response.run.status;
    if (FINAL_RUN_STATUSES.has(status) || status === "awaiting_approval") {
      return status;
    }
    await new Promise((resolve) => setTimeout(resolve, POLL_MS));
  }
  throw new Error("The step took too long. Stop and retry it.");
}

// Record why a step stopped, but only while it is still open. A step that the
// backend already closed (for example a failed notebook run) keeps its record.
async function failOpenStep(
  planId: string,
  stepId: string,
  reason: string,
): Promise<void> {
  const plan = await api.plan(planId).catch(() => null);
  const step = plan?.steps.find((item) => item.id === stepId);
  if (!step || step.status !== "in_progress") return;
  await api
    .updatePlanStepStatus(planId, stepId, { status: "failed", output: reason })
    .catch(() => {});
}

async function latestStepRun(planId: string, stepId: string) {
  const response = await api.planStepRuns(planId, stepId).catch(() => null);
  return response?.runs[0] ?? null;
}

async function executeNotebookStep(
  plan: WorkPlan,
  stepId: string,
  knownArtifactIds: Set<string>,
  onProgress: (progress: PlanRunProgress) => void,
): Promise<void> {
  const probe = await probeSandbox();
  if (!probe.available) {
    throw new Error(
      probe.reason ??
        "Code execution is unavailable, so the notebook cannot be verified here.",
    );
  }
  const artifacts = await api.artifacts(50);
  const notebook = artifacts.find(
    (item) =>
      item.format === "ipynb" &&
      !knownArtifactIds.has(item.id) &&
      (!plan.assignment_id || item.assignment_id === plan.assignment_id),
  );
  if (!notebook) {
    throw new Error("The Agent did not create a notebook for this step.");
  }
  onProgress({
    phase: "executing",
    message: `Running ${notebook.title} in the sandbox…`,
  });
  const raw = (await (await fetch(notebook.download_url)).json()) as Record<
    string,
    unknown
  >;
  const codeCells = (raw.cells as Array<{ cell_type: string; source: unknown }>).filter(
    (cell) => cell.cell_type === "code",
  );
  if (codeCells.length === 0) {
    throw new Error("The notebook has no code cells to run.");
  }
  const run = await runNotebookInSandbox(
    codeCells.map((cell) => cellSource(cell)),
  );
  if (run.status === "completed") {
    onProgress({ phase: "executing", message: "Recording the evidence…" });
  }
  await api.recordExecution({
    plan_id: plan.id,
    step_id: stepId,
    assignment_id: plan.assignment_id ?? undefined,
    source_artifact_id: notebook.id,
    title: `Executed — ${notebook.title}`,
    notebook: buildExecutedNotebook(raw, run),
    duration_ms: run.durationMs,
    runner: "wasm",
  });
  if (run.status === "timeout") {
    throw new Error("The sandbox stopped the run at its time limit.");
  }
  if (run.status === "failed") {
    throw new Error("The notebook run had errors.");
  }
}

export async function producePackage(
  planId: string,
  {
    onProgress,
    shouldStop,
  }: {
    onProgress: (progress: PlanRunProgress) => void;
    shouldStop: () => boolean;
  },
): Promise<PlanRunResult> {
  let activeRunId: string | null = null;
  let conversationId: string | null = null;
  try {
    onProgress({ phase: "preparing", message: "Preparing the plan…" });
    let plan = await api.plan(planId);
    if (plan.status === "approved") {
      plan = await api.transitionPlan(planId, "running");
    }
    if (plan.status === "completed") {
      return { status: "completed", message: "The plan is already complete." };
    }
    const total = plan.steps.length;

    for (const step of [...plan.steps].sort((a, b) => a.position - b.position)) {
      if (shouldStop()) {
        return { status: "stopped", message: "Stopped by the user." };
      }
      const current = await api.plan(planId);
      const freshSteps = [...current.steps].sort((a, b) => a.position - b.position);
      const fresh = freshSteps.find((item) => item.id === step.id);
      if (!fresh || fresh.status === "done" || fresh.status === "skipped") continue;
      const depsDone = fresh.depends_on.every((position) => {
        const dependency = freshSteps[position];
        return (
          !dependency ||
          dependency.status === "done" ||
          dependency.status === "skipped"
        );
      });
      if (!depsDone) continue;

      const label = `Step ${fresh.position + 1}`;
      try {
        onProgress({
          phase: "step",
          stepIndex: fresh.position + 1,
          stepTotal: total,
          stepTitle: fresh.title,
          message: "Working on this step with the Agent…",
        });
        if (fresh.status === "pending" || fresh.status === "failed") {
          await api.updatePlanStepStatus(planId, fresh.id, { status: "in_progress" });
        }
        const goal = [
          `Step ${fresh.position + 1}: ${fresh.title}.`,
          fresh.detail,
          fresh.acceptance ? `Acceptance: ${fresh.acceptance}.` : "",
          fresh.deliverable_path && fresh.deliverable_format
            ? `Create the deliverable "${fresh.deliverable_path}" (format: ${fresh.deliverable_format}).`
            : "",
          "Work only on this step; produce the complete file(s) now.",
        ]
          .filter(Boolean)
          .join(" ");
        let knownArtifactIds = new Set<string>();
        const previous =
          fresh.status === "in_progress"
            ? await latestStepRun(planId, fresh.id)
            : null;
        let status: string;
        if (previous?.status === "awaiting_approval") {
          return {
            status: "needs_approval",
            message:
              "The Agent is waiting for your approval on this step. Approve it in Agent, then press Produce again.",
          };
        } else if (
          previous &&
          (previous.status === "queued" || previous.status === "running")
        ) {
          activeRunId = previous.id;
          status = await waitForRun(previous.id, shouldStop);
          activeRunId = null;
        } else if (previous?.status === "completed") {
          // It finished before this press: check its evidence, never rerun it.
          status = "completed";
        } else {
          if (fresh.deliverable_format === "ipynb") {
            knownArtifactIds = new Set(
              (await api.artifacts(50)).map((item) => item.id),
            );
          }
          if (!conversationId) {
            const conversation = await api.createAgentConversation(plan.title);
            conversationId = conversation.id;
          }
          const started = await api.sendAgentMessage(conversationId, {
            content: goal,
            mode: "work",
            context_type: plan.assignment_id ? "assignment" : undefined,
            context_id: plan.assignment_id ?? undefined,
            plan_step_id: fresh.id,
          });
          activeRunId = started.run.id;
          status = await waitForRun(started.run.id, shouldStop);
          activeRunId = null;
        }
        if (status === "cancelled" && shouldStop()) {
          return { status: "stopped", message: "Stopped by the user." };
        }
        if (status === "awaiting_approval") {
          // The step stays in progress; approving in Agent lets a retry resume.
          return {
            status: "needs_approval",
            message:
              "The Agent asked for an approval outside the plan. Approve it in Agent, then press Produce again.",
          };
        }
        if (status !== "completed") {
          const reason = `The Agent run ended (${status}) before the step finished.`;
          await failOpenStep(planId, fresh.id, reason);
          return {
            status: "failed",
            message: `${label} did not finish (${status}). It is marked failed; press Produce to retry.`,
          };
        }

        const afterRun = await api.plan(planId);
        const updated = afterRun.steps.find((item) => item.id === fresh.id);
        if (updated && updated.status === "in_progress") {
          if (updated.deliverable_format === "ipynb") {
            await executeNotebookStep(plan, updated.id, knownArtifactIds, onProgress);
          } else if (!updated.deliverable_format) {
            await api.updatePlanStepStatus(planId, updated.id, {
              status: "done",
              output: "Completed by the Agent",
              verification: {
                ok: true,
                detail: "The Agent completed this step; review its answer in Agent.",
              },
            });
          } else {
            // A document step that ends without its file is not a success.
            const expected = updated.deliverable_path ?? updated.deliverable_format;
            const reason = `The Agent finished without creating ${expected}.`;
            await failOpenStep(planId, updated.id, reason);
            return {
              status: "failed",
              message: `${label} finished without creating ${expected}. It is marked failed; press Produce to retry.`,
            };
          }
        }
        const finished = (await api.plan(planId)).steps.find(
          (item) => item.id === fresh.id,
        );
        if (finished?.status === "failed") {
          return {
            status: "failed",
            message: `${label} failed: ${finished.output ?? "see the step for details"}. Press Produce to retry.`,
          };
        }
        plan = await api.plan(planId);
      } catch (error) {
        const reason = error instanceof Error ? error.message : String(error);
        await failOpenStep(planId, fresh.id, reason);
        return {
          status: "failed",
          message: `${label}: ${reason}`,
        };
      }
    }

    if (shouldStop()) {
      return { status: "stopped", message: "Stopped by the user." };
    }
    const finalPlan = await api.plan(planId);
    const openSteps = finalPlan.steps.filter(
      (step) => step.status !== "done" && step.status !== "skipped",
    );
    if (openSteps.length > 0) {
      return {
        status: "failed",
        message: `${openSteps.length} step(s) still need work: ${openSteps
          .map((step) => step.title)
          .join(", ")}.`,
      };
    }
    onProgress({ phase: "packaging", message: "Packaging the deliverables…" });
    const packageOut = await api.packagePlan(planId);
    onProgress({
      phase: "done",
      message: `Package ready: ${packageOut.manifest.files.length} file(s).`,
    });
    return {
      status: "completed",
      message: "The assignment package is ready.",
      package: packageOut,
    };
  } catch (error) {
    if (activeRunId) {
      await api.cancelAgentRun(activeRunId).catch(() => {});
    }
    return {
      status: "failed",
      message: error instanceof Error ? error.message : String(error),
    };
  }
}
