"""Structured work plans: lifecycle, transitions, and validation (B-083, B-084).

A plan is data, not a prompt. The service owns the state machine:

- Plans: draft → approved → running → completed | failed | cancelled;
  approved can go back to draft (unlock editing); failed can be started
  again; cancelled can be re-drafted.
- Steps: pending → in_progress → done | failed | skipped; failed steps can
  retry (bounded); skipped can return to pending.

Editing is locked once a plan leaves draft. Every claim of completion must
carry verification evidence recorded by the runner (never the model's word).
"""

from __future__ import annotations

from pathlib import PurePosixPath
from typing import cast

from pydantic import BaseModel, Field
from sqlalchemy import func, select

from kivora.core.context import AppContext
from kivora.core.ids import new_id
from kivora.models import Assignment, PlanStep, RubricCriterion, WorkPlan, utcnow
from kivora.schemas import (
    PlanCreate,
    PlanOut,
    PlanPatch,
    PlanStatus,
    PlanStepIn,
    PlanStepOut,
    PlanStepPatch,
    RubricCriterionIn,
    RubricCriterionOut,
    RubricStatus,
    StepStatusUpdate,
)

MAX_STEP_RETRIES = 3


class PlanStepProposal(BaseModel):
    """One proposed step from the planner (AI output shape)."""

    title: str
    detail: str = ""
    depends_on: list[int] = Field(default_factory=list)
    acceptance: str = ""
    deliverable_path: str = ""
    deliverable_format: str = ""


class RubricProposal(BaseModel):
    text: str
    step_position: int


class PlanProposal(BaseModel):
    """The planner's proposed plan, before service-side validation."""

    title: str
    goal: str = ""
    constraints: list[str] = Field(default_factory=list)
    assumptions: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)
    deliverables: list[str] = Field(default_factory=list)
    steps: list[PlanStepProposal]
    rubric: list[RubricProposal] = Field(default_factory=list)


def proposal_to_create(
    proposal: PlanProposal, assignment_id: str | None = None
) -> PlanCreate:
    """Clamp a proposal into a validated PlanCreate.

    Planner output is untrusted: field counts and lengths are cut to the
    schema's limits here so a runaway provider answer cannot create an
    oversized or malformed plan.
    """
    steps: list[PlanStepIn] = []
    for step in proposal.steps[:24]:
        deliverable_path, deliverable_format = normalize_deliverable(
            (step.deliverable_path or "").strip()[:200],
            (step.deliverable_format or "").strip()[:24],
            strict=False,
        )
        steps.append(
            PlanStepIn(
                title=str(step.title).strip()[:200],
                detail=str(step.detail).strip()[:5_000],
                depends_on=[
                    reference
                    for reference in step.depends_on
                    if isinstance(reference, int)
                    and 0 <= reference < len(proposal.steps)
                ][:12],
                acceptance=str(step.acceptance).strip()[:2_000],
                deliverable_path=deliverable_path,
                deliverable_format=deliverable_format,
            )
        )
    return PlanCreate(
        assignment_id=assignment_id,
        title=str(proposal.title).strip()[:200] or "Work plan",
        goal=str(proposal.goal).strip()[:20_000],
        constraints=[item.strip()[:500] for item in proposal.constraints[:20]],
        assumptions=[item.strip()[:500] for item in proposal.assumptions[:20]],
        risks=[item.strip()[:500] for item in proposal.risks[:20]],
        deliverables=[item.strip()[:500] for item in proposal.deliverables[:20]],
        steps=steps,
        rubric=[
            RubricCriterionIn(
                text=str(item.text).strip()[:2_000],
                step_position=item.step_position,
            )
            for item in proposal.rubric[:40]
            if isinstance(item.step_position, int)
        ],
    )

PLAN_TRANSITIONS: dict[str, set[str]] = {
    "draft": {"approved", "cancelled"},
    "approved": {"running", "draft", "cancelled"},
    "running": {"completed", "failed", "cancelled"},
    "completed": set(),
    "failed": {"running", "draft"},
    "cancelled": {"draft"},
}

STEP_TRANSITIONS: dict[str, set[str]] = {
    "pending": {"in_progress", "skipped"},
    "in_progress": {"done", "failed", "skipped"},
    "done": set(),
    "failed": {"in_progress"},
    "skipped": {"pending"},
}

EDITABLE_STATUSES = {"draft"}
STARTABLE_STATUSES = {"approved", "failed"}


class PlanNotFoundError(LookupError):
    pass


class PlanValidationError(ValueError):
    pass


def normalize_deliverable(
    path: str | None, fmt: str | None, *, strict: bool = True
) -> tuple[str | None, str | None]:
    """The canonical deliverable declaration for a plan step.

    Planner and user input arrive as "DOCX", ".docx", or a bare file name.
    The Work scope, the artifact engine, and the producer all compare
    lowercase format ids, so every declaration is canonicalized here. A
    missing format is inferred from the file extension. With strict=False
    (planner output) an unusable declaration is dropped rather than failing
    the whole plan.
    """
    from kivora.artifacts import default_registry

    file_name = (path or "").strip() or None
    declared = (fmt or "").strip().lower().lstrip(".") or None
    if declared is None and file_name:
        declared = PurePosixPath(file_name).suffix.lower().lstrip(".") or None
    if file_name is None and declared is None:
        return None, None
    supported = set(default_registry().formats())
    if declared not in supported:
        if strict:
            raise PlanValidationError(
                f"Deliverable format {declared or '(none)'} is not supported; "
                f"use one of: {', '.join(sorted(supported))}"
            )
        return None, None
    return file_name, declared


class PlanConflictError(RuntimeError):
    pass


class PlanService:
    def __init__(self, context: AppContext) -> None:
        self.context = context

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def list_plans(self, assignment_id: str | None = None) -> list[PlanOut]:
        with self.context.db.session() as session:
            query = select(WorkPlan).order_by(WorkPlan.updated_at.desc())
            if assignment_id is not None:
                query = query.where(WorkPlan.assignment_id == assignment_id)
            plans = list(session.scalars(query).all())
            return [self._to_out(plan) for plan in plans]

    def get_plan(self, plan_id: str) -> PlanOut:
        with self.context.db.session() as session:
            plan = self._plan(session, plan_id)
            return self._to_out(plan)

    def _plan(self, session, plan_id: str) -> WorkPlan:  # noqa: ANN001
        plan = session.get(WorkPlan, plan_id)
        if plan is None:
            raise PlanNotFoundError("Plan not found")
        return plan

    # ------------------------------------------------------------------
    # Creation and editing
    # ------------------------------------------------------------------

    def create(self, payload: PlanCreate) -> PlanOut:
        with self.context.db.session() as session:
            if payload.assignment_id is not None:
                assignment = session.get(Assignment, payload.assignment_id)
                if assignment is None or assignment.deleted_at is not None:
                    raise PlanNotFoundError("Assignment not found")
            self._validate_step_list(payload.steps)
            self._validate_rubric(payload.rubric, len(payload.steps))

            plan = WorkPlan(
                id=new_id(),
                assignment_id=payload.assignment_id,
                title=payload.title.strip(),
                goal=payload.goal,
                status="draft",
                constraints=list(payload.constraints),
                assumptions=list(payload.assumptions),
                risks=list(payload.risks),
                deliverables=list(payload.deliverables),
            )
            session.add(plan)
            session.flush()
            for position, step in enumerate(payload.steps):
                session.add(self._step_row(plan.id, position, step))
            for position, criterion in enumerate(payload.rubric):
                session.add(self._criterion_row(plan.id, position, criterion))
            session.commit()
            session.refresh(plan)
            return self._to_out(plan)

    def patch(self, plan_id: str, payload: PlanPatch) -> PlanOut:
        with self.context.db.session() as session:
            plan = self._plan(session, plan_id)
            self._require_editable(plan)
            if payload.title is not None:
                plan.title = payload.title.strip()
            if payload.goal is not None:
                plan.goal = payload.goal
            for field in ("constraints", "assumptions", "risks", "deliverables"):
                value = getattr(payload, field)
                if value is not None:
                    setattr(plan, field, list(value))
            plan.updated_at = utcnow()
            session.commit()
            session.refresh(plan)
            return self._to_out(plan)

    def replace_steps(self, plan_id: str, steps: list[PlanStepIn]) -> PlanOut:
        """Targeted replanning: rewrite the step list (draft or failed plans)."""
        with self.context.db.session() as session:
            plan = self._plan(session, plan_id)
            if plan.status not in EDITABLE_STATUSES | {"failed"}:
                raise PlanConflictError(
                    "Steps can be replaced while the plan is a draft or failed"
                )
            self._validate_step_list(steps)
            for step in list(plan.steps):
                session.delete(step)
            session.flush()
            for position, step in enumerate(steps):
                session.add(self._step_row(plan.id, position, step))
            plan.status = "draft"
            plan.updated_at = utcnow()
            session.commit()
            session.refresh(plan)
            return self._to_out(plan)

    def patch_step(self, plan_id: str, step_id: str, payload: PlanStepPatch) -> PlanOut:
        with self.context.db.session() as session:
            plan = self._plan(session, plan_id)
            self._require_editable(plan)
            step = self._step(session, plan_id, step_id)
            if payload.title is not None:
                step.title = payload.title.strip()
            if payload.detail is not None:
                step.detail = payload.detail
            if payload.acceptance is not None:
                step.acceptance = payload.acceptance
            if (
                payload.deliverable_path is not None
                or payload.deliverable_format is not None
            ):
                step.deliverable_path, step.deliverable_format = normalize_deliverable(
                    (
                        payload.deliverable_path
                        if payload.deliverable_path is not None
                        else step.deliverable_path
                    ),
                    (
                        payload.deliverable_format
                        if payload.deliverable_format is not None
                        else step.deliverable_format
                    ),
                )
            if payload.depends_on is not None:
                self._validate_depends_on(payload.depends_on, step.position, plan)
                # An edit must keep the whole plan executable, not just this step.
                edges = [
                    list(item.depends_on)
                    for item in sorted(plan.steps, key=lambda item: item.position)
                ]
                edges[step.position] = list(payload.depends_on)
                self._assert_acyclic_edges(edges)
                step.depends_on = list(payload.depends_on)
            plan.updated_at = utcnow()
            session.commit()
            session.refresh(plan)
            return self._to_out(plan)

    def delete(self, plan_id: str) -> bool:
        with self.context.db.session() as session:
            plan = session.get(WorkPlan, plan_id)
            if plan is None:
                return False
            session.delete(plan)
            session.commit()
            return True

    # ------------------------------------------------------------------
    # Lifecycle transitions
    # ------------------------------------------------------------------

    def transition(self, plan_id: str, to_status: str) -> PlanOut:
        with self.context.db.session() as session:
            plan = self._plan(session, plan_id)
            if to_status not in PLAN_TRANSITIONS.get(plan.status, set()):
                raise PlanConflictError(
                    f"A {plan.status} plan cannot move to {to_status}"
                )
            if to_status == "approved":
                if not plan.steps:
                    raise PlanValidationError("Approving needs at least one step")
                self._check_rubric_mapping(session, plan)
            if to_status == "running":
                if plan.status not in STARTABLE_STATUSES:
                    raise PlanConflictError("This plan cannot be started")
                self._ensure_no_blocked_dependencies(session, plan)
            if to_status == "completed":
                self._check_completion_ready(session, plan)
            plan.status = to_status
            plan.updated_at = utcnow()
            session.commit()
            session.refresh(plan)
            return self._to_out(plan)

    def update_step_status(
        self, plan_id: str, step_id: str, payload: StepStatusUpdate
    ) -> PlanOut:
        with self.context.db.session() as session:
            plan = self._plan(session, plan_id)
            if plan.status != "running":
                raise PlanConflictError(
                    "Step statuses only change while the plan is running"
                )
            step = self._step(session, plan_id, step_id)
            if payload.status not in STEP_TRANSITIONS.get(step.status, set()):
                raise PlanConflictError(
                    f"A {step.status} step cannot move to {payload.status}"
                )
            if payload.status == "done":
                evidence = (
                    payload.verification
                    if payload.verification is not None
                    else step.verification
                )
                if evidence is None:
                    raise PlanValidationError(
                        "A step cannot be marked done without verification evidence"
                    )
                if evidence.get("ok") is not True:
                    raise PlanValidationError(
                        "A step can only be marked done with passing verification "
                        "(ok: true); a failed check leaves it open"
                    )
            if payload.status == "in_progress" and step.status in {
                "pending",
                "failed",
            }:
                # Every entry into in_progress is an execution attempt
                # (the first run and each retry are bounded together).
                if step.attempts >= MAX_STEP_RETRIES:
                    raise PlanConflictError(
                        f"This step has used its {MAX_STEP_RETRIES} retries"
                    )
                step.attempts += 1
            step.status = payload.status
            step.output = payload.output if payload.output is not None else step.output
            step.verification = (
                payload.verification
                if payload.verification is not None
                else step.verification
            )
            plan.updated_at = utcnow()
            session.commit()
            session.refresh(plan)
            return self._to_out(plan)

    def step_runs(self, plan_id: str, step_id: str) -> list[dict[str, str]]:
        """The most recent Agent runs made for one step, newest first."""
        from kivora.models import ChatRun

        with self.context.db.session() as session:
            self._plan(session, plan_id)
            self._step(session, plan_id, step_id)
            rows = session.scalars(
                select(ChatRun).order_by(ChatRun.started_at.desc()).limit(500)
            ).all()
            return [
                {
                    "id": row.id,
                    "status": row.status,
                    "conversation_id": row.conversation_id,
                }
                for row in rows
                if (row.result_json or {}).get("plan_step_id") == step_id
            ][:5]

    def mark_criterion(
        self, plan_id: str, criterion_id: str, status: RubricStatus, evidence: str = ""
    ) -> PlanOut:
        if status not in {"met", "unmet", "needs_review", "unverified"}:
            raise PlanValidationError(f"Unknown rubric status: {status}")
        with self.context.db.session() as session:
            plan = self._plan(session, plan_id)
            if plan.status != "running":
                raise PlanConflictError(
                    "Rubric results only change while the plan is running"
                )
            criterion = session.scalar(
                select(RubricCriterion).where(
                    RubricCriterion.plan_id == plan_id,
                    RubricCriterion.id == criterion_id,
                )
            )
            if criterion is None:
                raise PlanNotFoundError("Rubric criterion not found")
            criterion.status = status
            criterion.evidence = evidence
            plan.updated_at = utcnow()
            session.commit()
            session.refresh(plan)
            return self._to_out(plan)

    # ------------------------------------------------------------------
    # Validation helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _require_editable(plan: WorkPlan) -> None:
        if plan.status not in EDITABLE_STATUSES:
            raise PlanConflictError(
                "Only draft plans can be edited; move it back to draft first"
            )

    @staticmethod
    def _validate_depends_on(
        depends_on: list[int], position: int, plan: WorkPlan
    ) -> None:
        step_count = len(plan.steps)
        for reference in depends_on:
            if reference == position:
                raise PlanValidationError("A step cannot depend on itself")
            if reference < 0 or reference >= step_count:
                raise PlanValidationError(
                    f"depends_on entry {reference} is not a step in this plan"
                )

    @staticmethod
    def _validate_step_list(steps: list[PlanStepIn]) -> None:
        positions = len(steps)
        for position, step in enumerate(steps):
            for reference in step.depends_on:
                if reference == position:
                    raise PlanValidationError("A step cannot depend on itself")
                if reference < 0 or reference >= positions:
                    raise PlanValidationError(
                        f"depends_on entry {reference} is not a step in this plan"
                    )
        # A plan must be executable in dependency order: no cycles.
        PlanService._assert_acyclic(steps)

    @staticmethod
    def _assert_acyclic(steps: list[PlanStepIn]) -> None:
        PlanService._assert_acyclic_edges([list(step.depends_on) for step in steps])

    @staticmethod
    def _assert_acyclic_edges(edges: list[list[int]]) -> None:
        resolved: set[int] = set()
        remaining = set(range(len(edges)))
        while remaining:
            ready = {
                position
                for position in remaining
                if all(dep in resolved for dep in edges[position])
            }
            if not ready:
                raise PlanValidationError(
                    "Step dependencies form a cycle; order the steps so each "
                    "only depends on earlier ones"
                )
            resolved |= ready
            remaining -= ready

    @staticmethod
    def _validate_rubric(rubric: list[RubricCriterionIn], step_count: int) -> None:
        if not rubric:
            return
        if step_count == 0:
            raise PlanValidationError(
                "Rubric criteria need steps to map to; add steps first"
            )
        for criterion in rubric:
            if criterion.step_position is None:
                raise PlanValidationError(
                    "Map every rubric criterion to a step (step_position)"
                )
            if criterion.step_position < 0 or criterion.step_position >= step_count:
                raise PlanValidationError(
                    "Rubric criteria must reference a step that exists"
                )

    @staticmethod
    def _check_rubric_mapping(session, plan: WorkPlan) -> None:  # noqa: ANN001
        # replace_steps can shrink the step list; re-check the mapping at
        # approval time against the steps that actually exist.
        criteria = session.scalars(
            select(RubricCriterion).where(RubricCriterion.plan_id == plan.id)
        ).all()
        step_count = len(plan.steps)
        for criterion in criteria:
            position = criterion.step_position
            if position is None or position < 0 or position >= step_count:
                raise PlanValidationError(
                    "Map every rubric criterion to a step before approving"
                )

    @staticmethod
    def _ensure_no_blocked_dependencies(session, plan: WorkPlan) -> None:  # noqa: ANN001
        pending = session.scalar(
            select(func.count(PlanStep.id)).where(
                PlanStep.plan_id == plan.id,
                PlanStep.status.in_(["failed"]),
            )
        )
        if pending:
            raise PlanConflictError(
                "Retry or skip failed steps before starting the plan"
            )

    @staticmethod
    def _check_completion_ready(session, plan: WorkPlan) -> None:  # noqa: ANN001
        """A plan is complete only when its steps are done and its rubric
        has real verdicts — no false PASS from untouched criteria."""
        open_steps = session.scalar(
            select(func.count(PlanStep.id)).where(
                PlanStep.plan_id == plan.id,
                PlanStep.status.not_in(["done", "skipped"]),
            )
        )
        if open_steps:
            raise PlanConflictError(
                f"{open_steps} step(s) are still open; finish or skip them "
                "before completing the plan"
            )
        unresolved = session.scalar(
            select(func.count(RubricCriterion.id)).where(
                RubricCriterion.plan_id == plan.id,
                RubricCriterion.status.in_(["unverified", "needs_review"]),
            )
        )
        if unresolved:
            raise PlanConflictError(
                f"{unresolved} rubric criterion item(s) still need a verdict "
                "(met or unmet) before the plan can be completed"
            )

    # ------------------------------------------------------------------
    # Row helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _step(session, plan_id: str, step_id: str) -> PlanStep:  # noqa: ANN001
        step = session.scalar(
            select(PlanStep).where(
                PlanStep.plan_id == plan_id, PlanStep.id == step_id
            )
        )
        if step is None:
            raise PlanNotFoundError("Step not found")
        return step

    @staticmethod
    def _step_row(plan_id: str, position: int, step: PlanStepIn) -> PlanStep:
        deliverable_path, deliverable_format = normalize_deliverable(
            step.deliverable_path, step.deliverable_format
        )
        return PlanStep(
            id=new_id(),
            plan_id=plan_id,
            position=position,
            title=step.title.strip(),
            detail=step.detail,
            depends_on=list(step.depends_on),
            acceptance=step.acceptance,
            deliverable_path=deliverable_path,
            deliverable_format=deliverable_format,
        )

    @staticmethod
    def _criterion_row(
        plan_id: str, position: int, criterion: RubricCriterionIn
    ) -> RubricCriterion:
        return RubricCriterion(
            id=new_id(),
            plan_id=plan_id,
            position=position,
            text=criterion.text.strip(),
            step_position=criterion.step_position,
        )

    def _to_out(self, plan: WorkPlan) -> PlanOut:
        return PlanOut(
            id=plan.id,
            assignment_id=plan.assignment_id,
            title=plan.title,
            goal=plan.goal,
            status=cast(PlanStatus, plan.status),
            constraints=plan.constraints,
            assumptions=plan.assumptions,
            risks=plan.risks,
            deliverables=plan.deliverables,
            steps=[
                PlanStepOut(
                    id=step.id,
                    position=step.position,
                    title=step.title,
                    detail=step.detail,
                    depends_on=step.depends_on,
                    status=step.status,  # type: ignore[arg-type]
                    output=step.output,
                    verification=step.verification,
                    acceptance=step.acceptance,
                    deliverable_path=step.deliverable_path,
                    deliverable_format=step.deliverable_format,
                    attempts=step.attempts,
                )
                for step in plan.steps
            ],
            rubric=[
                RubricCriterionOut(
                    id=criterion.id,
                    position=criterion.position,
                    text=criterion.text,
                    step_position=criterion.step_position,
                    status=criterion.status,  # type: ignore[arg-type]
                    evidence=criterion.evidence,
                )
                for criterion in plan.rubric
            ],
            created_at=plan.created_at,
            updated_at=plan.updated_at,
        )
