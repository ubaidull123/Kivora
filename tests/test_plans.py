"""Task 2 tests: plan schemas, lifecycle transitions, and replanning (B-083, B-084)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from kivora.core.context import AppContext


def _steps(*titles: str) -> list[dict]:
    return [
        {"title": title, "detail": f"Do: {title}", "depends_on": [], "acceptance": ""}
        for title in titles
    ]


def _plan_payload(**overrides) -> dict:
    payload = {
        "title": "Ship the regression report",
        "goal": "Produce a verified regression report from the dataset.",
        "constraints": ["At most 1200 words"],
        "assumptions": ["The dataset is complete"],
        "risks": ["Missing values in the training split"],
        "deliverables": ["report.docx", "analysis.ipynb"],
        "steps": _steps(
            "Read the assignment brief",
            "Profile the dataset",
            "Draft the report",
        ),
        "rubric": [
            {"text": "Report states the model metric", "step_position": 2},
            {"text": "Notebook runs top to bottom", "step_position": 1},
        ],
    }
    payload.update(overrides)
    return payload


def _create(client: TestClient, **overrides) -> dict:
    response = client.post("/api/plans", json=_plan_payload(**overrides))
    assert response.status_code == 201, response.text
    return response.json()


# --------------------------------------------------------------------------
# Creation and validation (B-083)
# --------------------------------------------------------------------------


def test_create_and_read_a_plan(client: TestClient, assignment_factory) -> None:
    course = client.post(
        "/api/courses",
        json={"name": "ML 401", "code": "ML 401", "term": "Fall 2026"},
    )
    assignment = assignment_factory(course.json()["id"])
    plan = _create(client, assignment_id=assignment["id"])
    assert plan["status"] == "draft"
    assert [step["position"] for step in plan["steps"]] == [0, 1, 2]
    assert plan["rubric"][0]["step_position"] == 2

    detail = client.get(f"/api/plans/{plan['id']}")
    assert detail.status_code == 200
    assert detail.json()["goal"].startswith("Produce")

    listed = client.get(f"/api/plans?assignment_id={assignment['id']}")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1


def test_create_requires_a_real_assignment(client: TestClient) -> None:
    response = client.post(
        "/api/plans", json=_plan_payload(assignment_id="no-such-assignment")
    )
    assert response.status_code == 404, response.text


def test_create_rejects_bad_dependencies(client: TestClient) -> None:
    steps = _steps("One", "Two")
    steps[1]["depends_on"] = [5]
    response = client.post("/api/plans", json=_plan_payload(steps=steps))
    assert response.status_code == 422, response.text

    self_ref = _steps("One", "Two")
    self_ref[1]["depends_on"] = [1]
    response = client.post("/api/plans", json=_plan_payload(steps=self_ref))
    assert response.status_code == 422, response.text


def test_create_rejects_dependency_cycles(client: TestClient) -> None:
    steps = _steps("One", "Two", "Three")
    steps[0]["depends_on"] = [2]
    steps[2]["depends_on"] = [0]
    response = client.post("/api/plans", json=_plan_payload(steps=steps))
    assert response.status_code == 422, response.text
    assert "cycle" in response.json()["detail"]["message"].lower()


def test_create_requires_rubric_mapping(client: TestClient) -> None:
    response = client.post(
        "/api/plans",
        json=_plan_payload(rubric=[{"text": "Metric stated", "step_position": None}]),
    )
    assert response.status_code == 422, response.text

    response = client.post(
        "/api/plans",
        json=_plan_payload(rubric=[{"text": "Metric stated", "step_position": 9}]),
    )
    assert response.status_code == 422, response.text


# --------------------------------------------------------------------------
# Editing rules (B-085's contract, enforced server-side)
# --------------------------------------------------------------------------


def test_editing_is_locked_after_approval(client: TestClient) -> None:
    plan = _create(client)
    approve = client.post(f"/api/plans/{plan['id']}/transition", json={"status": "approved"})
    assert approve.status_code == 200, approve.text

    locked = client.patch(
        f"/api/plans/{plan['id']}", json={"title": "Renamed after approval"}
    )
    assert locked.status_code == 409, locked.text

    back = client.post(f"/api/plans/{plan['id']}/transition", json={"status": "draft"})
    assert back.status_code == 200, back.text
    unlocked = client.patch(
        f"/api/plans/{plan['id']}", json={"title": "Renamed in draft"}
    )
    assert unlocked.status_code == 200, unlocked.text
    assert unlocked.json()["title"] == "Renamed in draft"


# --------------------------------------------------------------------------
# Lifecycle transitions (B-084)
# --------------------------------------------------------------------------


def test_full_lifecycle_to_completed(client: TestClient) -> None:
    plan = _create(client)
    plan_id = plan["id"]

    running = client.post(f"/api/plans/{plan_id}/transition", json={"status": "running"})
    assert running.status_code == 409  # draft cannot start directly

    client.post(f"/api/plans/{plan_id}/transition", json={"status": "approved"})
    client.post(f"/api/plans/{plan_id}/transition", json={"status": "running"})

    step_id = plan["steps"][0]["id"]
    done = client.post(
        f"/api/plans/{plan_id}/steps/{step_id}/status",
        json={"status": "done", "output": "brief read", "verification": {"ok": True}},
    )
    assert done.status_code == 409  # steps only move pending → in_progress

    started = client.post(
        f"/api/plans/{plan_id}/steps/{step_id}/status",
        json={"status": "in_progress"},
    )
    assert started.status_code == 200, started.text

    finished = client.post(
        f"/api/plans/{plan_id}/steps/{step_id}/status",
        json={"status": "done", "output": "brief read", "verification": {"ok": True}},
    )
    assert finished.status_code == 200, finished.text
    assert finished.json()["steps"][0]["status"] == "done"

    # The gate: open steps and unverified criteria block completion.
    blocked = client.post(
        f"/api/plans/{plan_id}/transition", json={"status": "completed"}
    )
    assert blocked.status_code == 409, blocked.text
    assert "rubric" in blocked.json()["detail"]["message"].lower() or "step" in (
        blocked.json()["detail"]["message"].lower()
    )

    for step in plan["steps"][1:]:
        skipped = client.post(
            f"/api/plans/{plan_id}/steps/{step['id']}/status",
            json={"status": "skipped"},
        )
        assert skipped.status_code == 200, skipped.text
    for criterion in plan["rubric"]:
        marked = client.post(
            f"/api/plans/{plan_id}/rubric/{criterion['id']}",
            json={"status": "met", "evidence": "checked in the delivered files"},
        )
        assert marked.status_code == 200, marked.text

    completed = client.post(
        f"/api/plans/{plan_id}/transition", json={"status": "completed"}
    )
    assert completed.status_code == 200, completed.text
    terminal = client.post(
        f"/api/plans/{plan_id}/transition", json={"status": "running"}
    )
    assert terminal.status_code == 409


def test_done_requires_verification_evidence(client: TestClient) -> None:
    plan = _create(client)
    plan_id = plan["id"]
    client.post(f"/api/plans/{plan_id}/transition", json={"status": "approved"})
    client.post(f"/api/plans/{plan_id}/transition", json={"status": "running"})
    step_id = plan["steps"][0]["id"]
    client.post(
        f"/api/plans/{plan_id}/steps/{step_id}/status",
        json={"status": "in_progress"},
    )
    no_evidence = client.post(
        f"/api/plans/{plan_id}/steps/{step_id}/status",
        json={"status": "done", "output": "looks good"},
    )
    assert no_evidence.status_code == 422, no_evidence.text
    assert "verification" in no_evidence.json()["detail"]["message"].lower()


def test_failed_plan_can_be_started_again(client: TestClient) -> None:
    plan = _create(client)
    plan_id = plan["id"]
    client.post(f"/api/plans/{plan_id}/transition", json={"status": "approved"})
    client.post(f"/api/plans/{plan_id}/transition", json={"status": "running"})
    failed = client.post(f"/api/plans/{plan_id}/transition", json={"status": "failed"})
    assert failed.status_code == 200, failed.text

    restart = client.post(f"/api/plans/{plan_id}/transition", json={"status": "running"})
    assert restart.status_code == 200, restart.text
    assert restart.json()["status"] == "running"


def test_cancelled_plan_can_be_re_drafted(client: TestClient) -> None:
    plan = _create(client)
    plan_id = plan["id"]
    client.post(f"/api/plans/{plan_id}/transition", json={"status": "cancelled"})
    redraft = client.post(f"/api/plans/{plan_id}/transition", json={"status": "draft"})
    assert redraft.status_code == 200, redraft.text


def test_starting_blocks_when_failed_steps_exist(client: TestClient) -> None:
    plan = _create(client)
    plan_id = plan["id"]
    client.post(f"/api/plans/{plan_id}/transition", json={"status": "approved"})
    client.post(f"/api/plans/{plan_id}/transition", json={"status": "running"})
    step_id = plan["steps"][0]["id"]
    client.post(
        f"/api/plans/{plan_id}/steps/{step_id}/status", json={"status": "in_progress"}
    )
    client.post(
        f"/api/plans/{plan_id}/steps/{step_id}/status",
        json={"status": "failed", "output": "kernel died"},
    )
    client.post(f"/api/plans/{plan_id}/transition", json={"status": "failed"})

    blocked = client.post(f"/api/plans/{plan_id}/transition", json={"status": "running"})
    assert blocked.status_code == 409, blocked.text
    assert "failed" in blocked.json()["detail"]["message"].lower()


# --------------------------------------------------------------------------
# Step retries are bounded (B-084)
# --------------------------------------------------------------------------


def test_step_retries_are_bounded(client: TestClient) -> None:
    plan = _create(client)
    plan_id = plan["id"]
    client.post(f"/api/plans/{plan_id}/transition", json={"status": "approved"})
    client.post(f"/api/plans/{plan_id}/transition", json={"status": "running"})
    step_id = plan["steps"][0]["id"]

    for attempt in range(3):
        client.post(
            f"/api/plans/{plan_id}/steps/{step_id}/status",
            json={"status": "in_progress"},
        )
        failure = client.post(
            f"/api/plans/{plan_id}/steps/{step_id}/status",
            json={"status": "failed", "output": f"attempt {attempt} failed"},
        )
        assert failure.status_code == 200, failure.text

    exhausted = client.post(
        f"/api/plans/{plan_id}/steps/{step_id}/status",
        json={"status": "in_progress"},
    )
    assert exhausted.status_code == 409, exhausted.text
    assert "retries" in exhausted.json()["detail"]["message"].lower()


def test_step_status_only_changes_while_running(client: TestClient) -> None:
    plan = _create(client)
    step_id = plan["steps"][0]["id"]
    response = client.post(
        f"/api/plans/{plan['id']}/steps/{step_id}/status",
        json={"status": "in_progress"},
    )
    assert response.status_code == 409, response.text


# --------------------------------------------------------------------------
# Rubric results (B-084, ASSIST-001's evidence loop)
# --------------------------------------------------------------------------


def test_rubric_results_only_while_running(client: TestClient) -> None:
    plan = _create(client)
    criterion_id = plan["rubric"][0]["id"]
    response = client.post(
        f"/api/plans/{plan['id']}/rubric/{criterion_id}",
        json={"status": "met", "evidence": "section 3 states 0.91"},
    )
    assert response.status_code == 409, response.text

    client.post(f"/api/plans/{plan['id']}/transition", json={"status": "approved"})
    client.post(f"/api/plans/{plan['id']}/transition", json={"status": "running"})
    ok = client.post(
        f"/api/plans/{plan['id']}/rubric/{criterion_id}",
        json={"status": "met", "evidence": "report section 3 states 0.91"},
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["rubric"][0]["status"] == "met"
    assert ok.json()["rubric"][0]["evidence"].endswith("0.91")


# --------------------------------------------------------------------------
# Targeted replanning (B-084, AG-010's primitive)
# --------------------------------------------------------------------------


def test_failed_plan_can_be_replanned(client: TestClient) -> None:
    plan = _create(client)
    plan_id = plan["id"]
    client.post(f"/api/plans/{plan_id}/transition", json={"status": "approved"})
    client.post(f"/api/plans/{plan_id}/transition", json={"status": "running"})
    client.post(f"/api/plans/{plan_id}/transition", json={"status": "failed"})

    replanned = client.put(
        f"/api/plans/{plan_id}/steps",
        json=_steps("Re-read the brief", "Rebuild the dataset profile"),
    )
    assert replanned.status_code == 200, replanned.text
    assert replanned.json()["status"] == "draft"
    assert [step["title"] for step in replanned.json()["steps"]] == [
        "Re-read the brief",
        "Rebuild the dataset profile",
    ]

    running_plan = client.get(f"/api/plans/{plan_id}").json()
    assert running_plan["rubric"][0]["status"] == "unverified"


# --------------------------------------------------------------------------
# Deletion and persistence across restart (B-084, K-7's primitive)
# --------------------------------------------------------------------------


def test_delete_plan(client: TestClient) -> None:
    plan = _create(client)
    deleted = client.delete(f"/api/plans/{plan['id']}")
    assert deleted.status_code == 204
    assert client.get(f"/api/plans/{plan['id']}").status_code == 404


def test_plan_state_survives_a_restart(tmp_path: Path) -> None:
    first = AppContext.create(data_dir=tmp_path, debug=False)
    from kivora.api.app import create_app

    app = create_app(first)
    with TestClient(app, raise_server_exceptions=False) as client:
        plan = _create(client)
        client.post(f"/api/plans/{plan['id']}/transition", json={"status": "approved"})
    first.close()

    second = AppContext.create(data_dir=tmp_path, debug=False)
    app = create_app(second)
    with TestClient(app, raise_server_exceptions=False) as client:
        detail = client.get(f"/api/plans/{plan['id']}")
        assert detail.status_code == 200
        assert detail.json()["status"] == "approved"
        assert len(detail.json()["steps"]) == 3
    second.close()


# --------------------------------------------------------------------------
# AI plan extraction (Task 4a: extract instructions and rubric)
# --------------------------------------------------------------------------


from langchain_core.language_models.fake_chat_models import (  # noqa: E402
    FakeMessagesListChatModel,
)
from pydantic import BaseModel as _PydanticBase  # noqa: E402


class _FakeRaw(_PydanticBase):
    content: str = ""


class _FakeAgentModel(FakeMessagesListChatModel):
    def bind_tools(self, tools, **kwargs):  # noqa: ANN001
        return self


def _set_ai(client: TestClient, *, enabled: bool) -> None:
    response = client.put(
        "/api/config",
        json={
            "ai": {
                "enabled": enabled,
                "provider": "ollama",
                "base_url": "http://127.0.0.1:11434/v1",
                "model": "test-model",
                "temperature": 0.2,
                "max_tokens": 2048,
            }
        },
    )
    assert response.status_code == 200, response.text


def _fake_plan_proposal(monkeypatch, proposal, captured=None) -> None:

    def fake(model, schema, messages):  # noqa: ANN001
        if captured is not None:
            captured["messages"] = messages
            captured["schema"] = schema
        return proposal, _FakeRaw()

    monkeypatch.setattr("kivora.services.agents.invoke_structured", fake)


def test_extract_plan_requires_ai(client: TestClient, assignment_factory) -> None:
    course = client.post(
        "/api/courses",
        json={"name": "ML 401", "code": "ML 401", "term": "Fall 2026"},
    )
    assignment = assignment_factory(course.json()["id"])
    response = client.post(
        "/api/agents/plan/extract", json={"assignment_id": assignment["id"]}
    )
    assert response.status_code == 403, response.text
    assert response.json()["detail"]["code"] == "ai_disabled"


def test_extract_plan_proposes_a_draft(
    client: TestClient,
    app_context,
    assignment_factory,
    monkeypatch,
) -> None:
    from kivora.services.plans import PlanProposal

    course = client.post(
        "/api/courses",
        json={"name": "ML 401", "code": "ML 401", "term": "Fall 2026"},
    )
    assignment = assignment_factory(
        course.json()["id"],
        description=(
            "Import the dataset, train a linear model, report the MAE, "
            "and embed the evaluation table in the report."
        ),
    )

    # A real generated PDF targeting the assignment: its extracted text must
    # reach the planner prompt as source material.
    from kivora.artifacts import Block, Plan
    from kivora.artifacts.adapters.pdf import PdfAdapter

    pdf_bytes = PdfAdapter().generate(
        Plan(
            format="pdf",
            title="Regression brief",
            blocks=[
                Block(type="paragraph", text="The dataset has 512 rows."),
            ],
        )
    )
    upload = client.post(
        "/api/attachments",
        files={
            "file": ("assignment.pdf", pdf_bytes, "application/octet-stream")
        },
        data={"target_type": "assignment", "target_id": assignment["id"]},
    )
    assert upload.status_code == 201, upload.text

    _set_ai(client, enabled=True)

    captured: dict = {}
    proposal = PlanProposal(
        title="Regression report",
        goal="Verified regression report.",
        constraints=["Report under 1200 words"],
        assumptions=["No missing values"],
        risks=["Overfitting on the small split"],
        deliverables=["report.docx", "analysis.ipynb"],
        steps=[
            {"title": "Profile the dataset", "acceptance": "Columns listed"},
            {"title": "Train the model", "acceptance": "MAE reported"},
            {"title": "Write the report", "acceptance": "Sections complete"},
        ],
        rubric=[{"text": "Metric stated", "step_position": 1}],
    )
    _fake_plan_structured(monkeypatch, proposal, captured)

    response = client.post(
        "/api/agents/plan/extract", json={"assignment_id": assignment["id"]}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["plan"]["status"] == "draft"
    assert body["agent_run_id"]
    assert len(body["plan"]["steps"]) == 3
    prompt_text = str(captured.get("messages"))
    assert "train a linear model" in prompt_text
    assert "512 rows" in prompt_text
    # The ingested file's text is framed as untrusted source material.
    assert "<sources>" in prompt_text


def _fake_plan_structured(monkeypatch, proposal, captured=None) -> None:
    def fake(model, schema, messages):  # noqa: ANN001
        if captured is not None:
            captured["captured"] = True
            captured["messages"] = messages
        return proposal, _FakeRaw()

    monkeypatch.setattr("kivora.services.agents.invoke_structured", fake)


def _fake_plan_failure(monkeypatch) -> None:
    from kivora.ai.structured import StructuredInvocationError

    def fake(model, schema, messages):  # noqa: ANN001
        raise StructuredInvocationError("provider rejected the schema")

    monkeypatch.setattr("kivora.services.agents.invoke_structured", fake)


def test_extract_plan_fails_honestly(
    client: TestClient, app_context, assignment_factory, monkeypatch
) -> None:
    course = client.post(
        "/api/courses",
        json={"name": "ML 401", "code": "ML 401", "term": "Fall 2026"},
    )
    assignment = assignment_factory(course.json()["id"])
    _set_ai(client, enabled=True)
    _fake_plan_failure(monkeypatch)
    response = client.post(
        "/api/agents/plan/extract", json={"assignment_id": assignment["id"]}
    )
    assert response.status_code == 502, response.text
    assert response.json()["detail"]["code"] == "plan_proposal_failed"
