"""Gate 3 — Plans, skills, and app tools (Spec §6, §12).

Spec §12 Gate 3 PASS:
- Create/edit structured plan.
- Execute multi-step changes.
- Show progress.
- Fail/retry steps.
- Preserve history and avoid double writes.
- Verify subagent permission inheritance.
- Progressive first-party skill discovery and loading.
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from test_chat import ToolModel, _enable_ai, _fake_chat_model

from kivora.agent.guard import ToolLoopGuard
from kivora.agent.policy import PermissionPolicy, PolicyViolation
from kivora.agent.receipts import ReceiptStore
from kivora.agent.skills import get_skill_registry
from kivora.agent.subagents import build_subagent
from kivora.agent.tool_registry import ToolRegistry
from kivora.core.context import AppContext
from kivora.models import WorkPlan
from kivora.schemas import PlanCreate, PlanStepIn, StepStatusUpdate
from kivora.services.plans import (
    PlanConflictError,
    PlanService,
    PlanValidationError,
)


def _parse_sse(text: str) -> list[dict]:
    events = []
    for block in text.split("\n\n"):
        fields = {}
        for line in block.splitlines():
            if line.startswith(("id: ", "event: ", "data: ")):
                key, _, value = line.partition(": ")
                fields[key] = value
        if "data" in fields:
            payload = json.loads(fields["data"])
            payload["_event"] = fields.get("event")
            payload["_id"] = fields.get("id")
            events.append(payload)
    return events


# --------------------------------------------------------------------------
# 1. Progressive Skill Discovery & Manifest Loading
# --------------------------------------------------------------------------

def test_skill_registry_contains_eight_first_party_skills() -> None:
    """PASS verification: 8 curated first-party skills are discovered and loaded progressively."""
    registry = get_skill_registry()
    summaries = registry.list_skills()

    expected_skills = {
        "course-tutor",
        "flashcards",
        "quiz-builder",
        "academic-report",
        "data-analysis",
        "presentation",
        "coding-project",
        "research",
    }
    found_ids = {s["id"] for s in summaries}
    assert expected_skills.issubset(found_ids), f"Missing skills: {expected_skills - found_ids}"

    # Verify discovery summary does not dump full instructions (progressive loading)
    report_summary = next(s for s in summaries if s["id"] == "academic-report")
    assert "when_to_use" in report_summary
    assert "instructions" not in report_summary

    # Verify full loading when requested
    full_manifest = registry.load_skill("academic-report")
    assert full_manifest is not None
    assert "instructions" in full_manifest
    assert len(full_manifest["steps"]) > 0
    assert len(full_manifest["validation"]) > 0
    assert "docx" in full_manifest["output_types"]

    # Unknown skill returns None
    assert registry.load_skill("nonexistent-skill") is None


# --------------------------------------------------------------------------
# 2. Subagent Permission Inheritance & Isolation
# --------------------------------------------------------------------------

def test_subagent_inherits_parent_permissions_and_narrower_tools(app_context: AppContext) -> None:
    """PASS verification: subagents inherit parent permissions and receive narrower tool allowlists."""
    policy = PermissionPolicy(app_context)
    guard = ToolLoopGuard(max_calls=8)
    registry = ToolRegistry(
        app_context,
        guard=guard,
        model_name="test-model",
        run_id="run-subagent-test",
        conversation_id="conv-subagent-test",
    )
    parent_tools = registry.build_tools()

    # Subagent with safe read tools
    sub = build_subagent(
        name="research-helper",
        description="Reads course notes and papers.",
        parent_policy=policy,
        parent_tools=parent_tools,
        allowed_tool_names={"search_knowledge", "get_note"},
    )
    assert sub["name"] == "research-helper"
    sub_tool_names = [getattr(t, "name", str(t)) for t in sub["tools"]]
    assert set(sub_tool_names) == {"search_knowledge", "get_note"}

    # Attempting to grant subagent a tool not available to parent raises PolicyViolation
    with pytest.raises(PolicyViolation) as exc:
        build_subagent(
            name="escalated-agent",
            description="Tries to use unapproved tool",
            parent_policy=policy,
            parent_tools=parent_tools,
            allowed_tool_names={"search_knowledge", "unauthorized_admin_tool"},
        )
    assert "unauthorized tools not present in parent runtime" in str(exc.value)


# --------------------------------------------------------------------------
# 3. Structured Plan Lifecycle: Create, Edit, Execute Multi-Step Changes
# --------------------------------------------------------------------------

def test_structured_plan_lifecycle_and_step_execution(app_context: AppContext) -> None:
    """PASS verification: create plan, transition to approved/running, execute steps with progress."""
    service = PlanService(app_context)

    # 1. Create a structured multi-step plan
    plan_in = PlanCreate(
        title="Physics Term Project",
        goal="Produce a complete computational physics report.",
        deliverables=["report.docx", "data.csv"],
        steps=[
            PlanStepIn(
                title="Collect experimental dataset",
                detail="Extract velocity data from CSV.",
                acceptance="CSV exists and parses with 10 rows.",
                deliverable_path="data.csv",
                deliverable_format="csv",
            ),
            PlanStepIn(
                title="Draft report analysis",
                detail="Write sections covering gravity and drag equations.",
                depends_on=[0],
                acceptance="Sections drafted with KaTeX formulas.",
            ),
            PlanStepIn(
                title="Generate final DOCX report",
                detail="Render academic report with styles and charts.",
                depends_on=[1],
                acceptance="Valid DOCX report generated with no clipping.",
                deliverable_path="report.docx",
                deliverable_format="docx",
            ),
        ],
    )
    plan = service.create(plan_in)
    assert plan.status == "draft"
    assert len(plan.steps) == 3
    assert plan.steps[1].depends_on == [0]
    assert plan.steps[2].depends_on == [1]

    # 2. Transition through lifecycle: draft -> approved -> running
    approved = service.transition(plan.id, "approved")
    assert approved.status == "approved"

    running = service.transition(plan.id, "running")
    assert running.status == "running"

    # 3. Execute Step 0: move to in_progress, then done with passing verification
    step0_id = running.steps[0].id
    s0_running = service.update_step_status(
        plan.id,
        step0_id,
        StepStatusUpdate(status="in_progress"),
    )
    assert s0_running.steps[0].status == "in_progress"
    assert s0_running.steps[0].attempts == 1

    # Marking done requires passing verification (ok: True)
    with pytest.raises(PlanValidationError) as exc:
        service.update_step_status(
            plan.id,
            step0_id,
            StepStatusUpdate(status="done", verification={"ok": False}),
        )
    assert "passing verification" in str(exc.value)

    s0_done = service.update_step_status(
        plan.id,
        step0_id,
        StepStatusUpdate(
            status="done",
            output="Extracted 10 rows from data.csv.",
            verification={"ok": True, "summary": "10 rows verified."},
        ),
    )
    assert s0_done.steps[0].status == "done"

    # 4. Execute Step 1
    step1_id = running.steps[1].id
    service.update_step_status(plan.id, step1_id, StepStatusUpdate(status="in_progress"))
    s1_done = service.update_step_status(
        plan.id,
        step1_id,
        StepStatusUpdate(
            status="done",
            output="Formulas drafted.",
            verification={"ok": True, "summary": "KaTeX formulas verified."},
        ),
    )
    assert s1_done.steps[1].status == "done"


# --------------------------------------------------------------------------
# 4. Step Failure, Bounded Retries, and Replanning
# --------------------------------------------------------------------------

def test_plan_step_failure_and_bounded_retries(app_context: AppContext) -> None:
    """PASS verification: fail/retry steps bounded by MAX_STEP_RETRIES = 3, preserve history."""
    service = PlanService(app_context)

    plan = service.create(PlanCreate(
        title="Failure Recovery Test",
        steps=[PlanStepIn(title="Flaky network download", acceptance="Downloaded 100%")],
    ))
    service.transition(plan.id, "approved")
    service.transition(plan.id, "running")

    step_id = plan.steps[0].id

    # Attempt 1: in_progress -> failed
    service.update_step_status(plan.id, step_id, StepStatusUpdate(status="in_progress"))
    f1 = service.update_step_status(
        plan.id,
        step_id,
        StepStatusUpdate(status="failed", output="Connection timed out."),
    )
    assert f1.steps[0].status == "failed"
    assert f1.steps[0].attempts == 1

    # Attempt 2: retry -> in_progress -> failed
    service.update_step_status(plan.id, step_id, StepStatusUpdate(status="in_progress"))
    f2 = service.update_step_status(
        plan.id,
        step_id,
        StepStatusUpdate(status="failed", output="Connection reset by peer."),
    )
    assert f2.steps[0].attempts == 2

    # Attempt 3: retry -> in_progress -> failed
    service.update_step_status(plan.id, step_id, StepStatusUpdate(status="in_progress"))
    f3 = service.update_step_status(
        plan.id,
        step_id,
        StepStatusUpdate(status="failed", output="Remote host unreachable."),
    )
    assert f3.steps[0].attempts == 3

    # Attempt 4: Exceeds MAX_STEP_RETRIES -> PlanConflictError
    with pytest.raises(PlanConflictError) as exc:
        service.update_step_status(plan.id, step_id, StepStatusUpdate(status="in_progress"))
    assert "used its 3 retries" in str(exc.value)

    # Targeted replanning: failed plans can replace steps to recover
    plan_failed = service.transition(plan.id, "failed")
    assert plan_failed.status == "failed"

    replanned = service.replace_steps(plan.id, [
        PlanStepIn(title="Download from local mirror instead", acceptance="Downloaded from mirror"),
    ])
    assert replanned.status == "draft"
    assert len(replanned.steps) == 1
    assert replanned.steps[0].title == "Download from local mirror instead"


# --------------------------------------------------------------------------
# 5. Tool Idempotency & Preventing Double Writes for Plans
# --------------------------------------------------------------------------

def test_plan_tools_enforce_receipts_and_prevent_double_writes(app_context: AppContext) -> None:
    """PASS verification: avoid double writes via ToolLoopGuard and durable ToolReceipt."""
    from kivora.models import ChatConversation, ChatRun

    with app_context.db.session() as session:
        session.add(ChatConversation(id="conv-plan-receipts", title="Plan Test Conv"))
        session.add(ChatRun(id="run-plan-receipts", conversation_id="conv-plan-receipts", mode="work", status="running"))
        session.commit()

    guard = ToolLoopGuard(
        max_calls=8,
        receipts=ReceiptStore(app_context, run_id="run-plan-receipts", conversation_id="conv-plan-receipts"),
    )
    registry = ToolRegistry(
        app_context,
        guard=guard,
        model_name="test-model",
        run_id="run-plan-receipts",
        conversation_id="conv-plan-receipts",
    )
    tools = {getattr(t, "name", str(t)): t for t in registry.build_tools()}

    # Call create_plan
    create_tool = tools["create_plan"]
    res1 = create_tool.invoke({
        "title": "Automated Lab Plan",
        "goal": "Verify data collection.",
        "steps": [{"title": "Step 1", "detail": "Init", "acceptance": "Done"}],
    })
    payload1 = json.loads(res1)
    assert "plan_id" in payload1
    plan_id = payload1["plan_id"]

    # Calling exact same create_plan a second time in same run is refused (prevent double write)
    res2 = create_tool.invoke({
        "title": "Automated Lab Plan",
        "goal": "Verify data collection.",
        "steps": [{"title": "Step 1", "detail": "Init", "acceptance": "Done"}],
    })
    payload2 = json.loads(res2)
    assert "notice" in payload2 or payload2.get("plan_id") == plan_id

    # Verify receipt exists in database
    with app_context.db.session() as session:
        from kivora.models import ToolReceipt
        receipts = list(session.query(ToolReceipt).filter_by(run_id="run-plan-receipts").all())
        assert any(r.tool == "create_plan" and r.side_effect == "write" for r in receipts)


# --------------------------------------------------------------------------
# 6. End-to-End Work Agent Flow: Skills & Structured Plan
# --------------------------------------------------------------------------

def test_agent_work_loads_skill_and_creates_plan(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    """PASS verification: agent lists skills, progressively loads academic-report, and creates a plan."""
    _enable_ai(client)

    skill_model = ToolModel(
        responses=[
            # Step 1: list skills
            AIMessage(
                content="",
                tool_calls=[{"name": "list_skills", "args": {}, "id": "call_list_skills"}],
            ),
            # Step 2: load academic-report skill
            AIMessage(
                content="",
                tool_calls=[
                    {"name": "load_skill", "args": {"skill_id": "academic-report"}, "id": "call_load_skill"}
                ],
            ),
            # Step 3: create a plan based on the skill
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "create_plan",
                        "args": {
                            "title": "Physics Lab Academic Report",
                            "goal": "Write report conforming to lab rubric.",
                            "steps": [
                                {"title": "Extract rubric", "acceptance": "Rubric extracted"},
                                {"title": "Draft sections", "depends_on": [0], "acceptance": "Sections complete"},
                            ],
                        },
                        "id": "call_create_plan",
                    }
                ],
            ),
            # Step 4: final conclusion
            AIMessage(content="I have loaded the academic-report skill and created the project plan."),
        ]
    )
    _fake_chat_model(monkeypatch, skill_model)

    conversation = client.post("/api/agent/conversations", json={}).json()
    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json={"content": "Plan an academic report for my lab assignment.", "mode": "work"},
    )
    assert started.status_code == 202
    run_id = started.json()["run"]["id"]

    events = _parse_sse(client.get(f"/api/agent/runs/{run_id}/events").text)

    # Step 1 & 2 ran before pausing: list_skills and load_skill completed
    assert any(e["type"] in ("tool_finished", "tool_completed") and e.get("tool") == "list_skills" for e in events)
    assert any(e["type"] in ("tool_finished", "tool_completed") and e.get("tool") == "load_skill" for e in events)

    # Needs approval for create_plan
    assert any(e["type"] == "approval_required" for e in events)

    # Approve plan creation
    approval = client.post(
        f"/api/agent/runs/{run_id}/approve", json={"decisions": [{"type": "approve"}]}
    )
    assert approval.status_code == 200

    # Resume to completion: step 3 (create_plan) completes and produces final message
    resumed = _parse_sse(client.get(f"/api/agent/runs/{run_id}/events").text)
    assert any(e["type"] in ("tool_finished", "tool_completed") and e.get("tool") == "create_plan" for e in resumed)
    assert any(e["type"] == "message_final" for e in resumed)

    # Receipts recorded create_plan as write tool
    receipts = client.get(f"/api/agent/runs/{run_id}/receipts").json()["receipts"]
    assert any(r["tool"] == "create_plan" and r["side_effect"] == "write" for r in receipts)

    # Verify plan was created in database
    with app_context.db.session() as session:
        plans = list(session.query(WorkPlan).all())
        assert any(p.title == "Physics Lab Academic Report" for p in plans)
