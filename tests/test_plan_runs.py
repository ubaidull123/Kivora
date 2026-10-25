"""Phase 17: plan-scoped Work runs.

An approved plan pre-authorizes its declared deliverables, and a run that
produces one records the evidence on the step without a second approval.
Anything outside the plan still stops for a person.
"""

from __future__ import annotations

from fastapi.testclient import TestClient
from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
from langchain_core.messages import AIMessage

from kivora.core.context import AppContext


class ToolModel(FakeMessagesListChatModel):
    """A fake Deep Agents model that supports tool binding."""

    def bind_tools(self, tools, **kwargs):  # noqa: ANN001
        return self


def _enable_ai(client: TestClient) -> None:
    response = client.put(
        "/api/config",
        json={
            "ai": {
                "enabled": True,
                "provider": "ollama",
                "base_url": "http://127.0.0.1:11434/v1",
                "model": "test-model",
                "chat_models": [],
            }
        },
    )
    assert response.status_code == 200, response.text


def _fake_model(monkeypatch, responses: list[AIMessage]) -> None:
    monkeypatch.setattr(
        "kivora.services.agents.build_model", lambda *args, **kwargs: object()
    )
    monkeypatch.setattr(
        "kivora.services.chat.build_model",
        lambda *args, **kwargs: ToolModel(responses=responses),
    )


def _plan_with_step(
    client: TestClient,
    *,
    deliverable_format: str = "docx",
    deliverable_path: str = "brief.docx",
) -> tuple[dict, dict]:
    course_response = client.post(
        "/api/courses", json={"name": "ML 401", "code": "ML 401", "term": "Fall 2026"}
    )
    assert course_response.status_code == 201, course_response.text
    course = course_response.json()
    assignment_response = client.post(
        "/api/assignments",
        json={
            "course_id": course["id"],
            "title": "Regression assignment",
            "due_at": "2026-11-20T12:00:00Z",
        },
    )
    assert assignment_response.status_code == 201, assignment_response.text
    assignment = assignment_response.json()
    response = client.post(
        "/api/plans",
        json={
            "title": "Assignment package",
            "goal": "Produce the deliverables.",
            "assignment_id": assignment["id"],
            "steps": [
                {
                    "title": "Write the brief",
                    "acceptance": "The brief is complete",
                    "deliverable_path": deliverable_path,
                    "deliverable_format": deliverable_format,
                }
            ],
        },
    )
    assert response.status_code == 201, response.text
    plan = response.json()
    client.post(f"/api/plans/{plan['id']}/transition", json={"status": "approved"})
    client.post(f"/api/plans/{plan['id']}/transition", json={"status": "running"})
    step = plan["steps"][0]
    started = client.post(
        f"/api/plans/{plan['id']}/steps/{step['id']}/status",
        json={"status": "in_progress"},
    )
    assert started.status_code == 200, started.text
    return plan, step


def _start_run(client: TestClient, plan: dict, step: dict) -> str:
    conversation = client.post("/api/agent/conversations", json={}).json()
    payload: dict = {
        "content": "Create the declared deliverable for this step.",
        "mode": "work",
        "plan_step_id": step["id"],
    }
    if plan.get("assignment_id"):
        payload["context_type"] = "assignment"
        payload["context_id"] = plan["assignment_id"]
    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json=payload,
    )
    assert started.status_code == 202, started.text
    return started.json()["run"]["id"]


def _run_status(client: TestClient, run_id: str) -> str:
    return client.get(f"/api/agent/runs/{run_id}").json()["run"]["status"]


def test_plan_deliverable_is_pre_approved_and_records_evidence(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    plan, step = _plan_with_step(client)
    _enable_ai(client)
    _fake_model(
        monkeypatch,
        [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "create_artifact",
                        "args": {
                            "request": "Write the brief",
                            "format": "docx",
                            "title": "Regression brief",
                            "content": (
                                "# Regression brief\n\n"
                                "The model reaches a mean absolute error of 0.42."
                            ),
                        },
                        "id": "call_brief",
                    }
                ],
            ),
            AIMessage(content="The brief is ready."),
        ],
    )

    run_id = _start_run(client, plan, step)
    events = client.get(f"/api/agent/runs/{run_id}/events")
    assert "event: message_completed" in events.text
    # No approval pause: the plan already authorized the docx.
    assert "event: approval_required" not in events.text
    assert _run_status(client, run_id) == "completed"

    detail = client.get(f"/api/plans/{plan['id']}").json()
    completed = detail["steps"][0]
    assert completed["status"] == "done"
    verification = completed["verification"]
    assert verification["ok"] is True
    assert verification["artifact_id"]

    with app_context.db.session() as session:
        from kivora.models import Artifact, ChatRun

        run = session.get(ChatRun, run_id)
        assert run is not None
        assert (run.result_json or {}).get("plan_step_id") == step["id"]
        artifact = session.get(Artifact, verification["artifact_id"])
        assert artifact is not None and artifact.format == "docx"
        # The conversation's assignment context is stamped on the file.
        assert artifact.assignment_id == plan["assignment_id"]


def test_unplanned_format_still_requires_approval(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    plan, step = _plan_with_step(client, deliverable_format="docx")
    _enable_ai(client)
    _fake_model(
        monkeypatch,
        [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "create_artifact",
                        "args": {
                            "request": "Something else",
                            "format": "pdf",
                            "title": "Unauthorized pdf",
                            "content": (
                                "# Unauthorized pdf\n\n"
                                "This file was not part of the plan."
                            ),
                        },
                        "id": "call_pdf",
                    }
                ],
            ),
            AIMessage(content="Finished."),
        ],
    )

    run_id = _start_run(client, plan, step)
    events = client.get(f"/api/agent/runs/{run_id}/events")
    assert "event: approval_required" in events.text
    assert _run_status(client, run_id) == "awaiting_approval"

    plan_after = client.get(f"/api/plans/{plan['id']}").json()
    # The pdf was never declared, so no step evidence claims it.
    assert plan_after["steps"][0]["verification"] is None


def test_run_without_plan_scope_still_asks(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    _enable_ai(client)
    _fake_model(
        monkeypatch,
        [
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "create_artifact",
                        "args": {
                            "request": "Write a note",
                            "format": "md",
                            "title": "Unplanned note",
                            "content": "# Unplanned",
                        },
                        "id": "call_md",
                    }
                ],
            ),
            AIMessage(content="Done."),
        ],
    )
    conversation = client.post("/api/agent/conversations", json={}).json()
    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json={"content": "Create a note.", "mode": "work"},
    )
    run_id = started.json()["run"]["id"]
    events = client.get(f"/api/agent/runs/{run_id}/events")
    assert "event: approval_required" in events.text
    assert _run_status(client, run_id) == "awaiting_approval"
