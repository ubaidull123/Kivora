"""Phase 17 QA probes: adversarial plan, evidence, and package behaviour.

These tests state the behaviour the product promises. Each one that fails
is a confirmed functional bug, not a flaky expectation.
"""

from __future__ import annotations

import io
import zipfile
from datetime import UTC, datetime

from fastapi.testclient import TestClient

from kivora.core.context import AppContext
from kivora.models import WorkPlan


def _course_and_assignment(client: TestClient) -> str:
    course = client.post(
        "/api/courses", json={"name": "QA 101", "code": "QA 101", "term": "Fall 2026"}
    ).json()
    assignment = client.post(
        "/api/assignments",
        json={
            "course_id": course["id"],
            "title": "QA assignment",
            "due_at": "2026-11-20T12:00:00Z",
        },
    )
    assert assignment.status_code == 201, assignment.text
    return assignment.json()["id"]


def _plan(client: TestClient, steps: list[dict], **extra) -> dict:
    response = client.post(
        "/api/plans",
        json={"title": "QA plan", "goal": "Probe", "steps": steps, **extra},
    )
    return response


def _running_plan(client: TestClient, steps: list[dict]) -> dict:
    created = _plan(client, steps)
    assert created.status_code == 201, created.text
    plan = created.json()
    client.post(f"/api/plans/{plan['id']}/transition", json={"status": "approved"})
    running = client.post(
        f"/api/plans/{plan['id']}/transition", json={"status": "running"}
    )
    assert running.status_code == 200, running.text
    return running.json()


def _artifact(client: TestClient, fmt: str, title: str) -> str:
    response = client.post(
        "/api/artifacts",
        json={
            "format": fmt,
            "title": title,
            "prompt": f"# {title}\n\nA finished paragraph with real content.",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()["id"]


# --- 1. Step evidence must prove success --------------------------------------


def test_done_requires_passing_evidence(client: TestClient) -> None:
    plan = _running_plan(
        client, [{"title": "Write", "acceptance": "Written"}]
    )
    step = plan["steps"][0]
    client.post(
        f"/api/plans/{plan['id']}/steps/{step['id']}/status",
        json={"status": "in_progress"},
    )
    response = client.post(
        f"/api/plans/{plan['id']}/steps/{step['id']}/status",
        json={"status": "done", "verification": {"ok": False, "detail": "broken"}},
    )
    # A step with failing evidence must not be recorded as done.
    assert response.status_code in {409, 422}, response.text


# --- 2. Deliverable declarations must be usable -------------------------------


def test_unknown_deliverable_format_is_rejected(client: TestClient) -> None:
    response = _plan(
        client,
        [
            {
                "title": "Ship",
                "deliverable_path": "bundle.exe",
                "deliverable_format": "exe",
            }
        ],
    )
    assert response.status_code == 422, response.text


def test_deliverable_format_is_case_normalized(client: TestClient) -> None:
    # Planner output often arrives as "DOCX" or ".docx". The Work scope and the
    # artifact engine both compare lowercase format ids, so a mismatch would
    # quietly stop auto-approval and step completion.
    response = _plan(
        client,
        [
            {
                "title": "Report",
                "deliverable_path": "report.docx",
                "deliverable_format": "DOCX",
            }
        ],
    )
    assert response.status_code == 201, response.text
    assert response.json()["steps"][0]["deliverable_format"] == "docx"


def test_path_only_infers_format_from_extension(client: TestClient) -> None:
    # A bare file name is enough: the format follows from its extension, so
    # the Work scope and the artifact engine agree without a second field.
    response = _plan(
        client,
        [{"title": "Report", "deliverable_path": "Report.DOCX"}],
    )
    assert response.status_code == 201, response.text
    step = response.json()["steps"][0]
    assert step["deliverable_format"] == "docx"
    assert step["deliverable_path"] == "Report.DOCX"


# --- 3. The package only carries evidence from finished steps -----------------


def test_failed_step_evidence_is_not_packaged(client: TestClient) -> None:
    assignment_id = _course_and_assignment(client)
    created = client.post(
        "/api/plans",
        json={
            "assignment_id": assignment_id,
            "title": "Failure plan",
            "goal": "Probe",
            "steps": [{"title": "Draft", "acceptance": "Drafted"}],
        },
    ).json()
    client.post(f"/api/plans/{created['id']}/transition", json={"status": "approved"})
    client.post(f"/api/plans/{created['id']}/transition", json={"status": "running"})
    step = created["steps"][0]
    artifact_id = _artifact(client, "docx", "Abandoned draft")
    client.post(
        f"/api/plans/{created['id']}/steps/{step['id']}/status",
        json={"status": "in_progress"},
    )
    failed = client.post(
        f"/api/plans/{created['id']}/steps/{step['id']}/status",
        json={
            "status": "failed",
            "output": "The run was cancelled",
            "verification": {"ok": False, "artifact_id": artifact_id},
        },
    )
    assert failed.status_code == 200, failed.text
    packaged = client.post(f"/api/plans/{created['id']}/package")
    # Nothing verified exists, so packaging must refuse rather than ship a
    # draft from a step that never finished.
    assert packaged.status_code == 422, packaged.text


# --- 4. The manifest records when the package was built -----------------------


def test_manifest_timestamp_is_package_build_time(
    client: TestClient, app_context: AppContext
) -> None:
    assignment_id = _course_and_assignment(client)
    created = client.post(
        "/api/plans",
        json={
            "assignment_id": assignment_id,
            "title": "Timestamp plan",
            "goal": "Probe",
            "steps": [
                {
                    "title": "Write",
                    "acceptance": "Written",
                    "deliverable_path": "draft.docx",
                    "deliverable_format": "docx",
                }
            ],
        },
    ).json()
    client.post(f"/api/plans/{created['id']}/transition", json={"status": "approved"})
    client.post(f"/api/plans/{created['id']}/transition", json={"status": "running"})
    step = created["steps"][0]
    artifact_id = _artifact(client, "docx", "Draft")
    client.post(
        f"/api/plans/{created['id']}/steps/{step['id']}/status",
        json={"status": "in_progress"},
    )
    client.post(
        f"/api/plans/{created['id']}/steps/{step['id']}/status",
        json={
            "status": "done",
            "output": "Draft",
            "verification": {"ok": True, "artifact_id": artifact_id},
        },
    )
    # Pretend the plan was last edited long ago.
    with app_context.db.session() as session:
        plan = session.get(WorkPlan, created["id"])
        assert plan is not None
        plan.updated_at = datetime(2020, 1, 1, tzinfo=UTC)
        session.commit()

    packaged = client.post(f"/api/plans/{created['id']}/package")
    assert packaged.status_code == 200, packaged.text
    created_at = datetime.fromisoformat(packaged.json()["manifest"]["created_at"])
    assert (datetime.now(UTC) - created_at).total_seconds() < 300


# --- 5. Package file names must stay unique on every filesystem ---------------


def _package_names(client: TestClient, plan_id: str) -> list[str]:
    packaged = client.post(f"/api/plans/{plan_id}/package")
    assert packaged.status_code == 200, packaged.text
    data = client.get(packaged.json()["artifact"]["download_url"]).content
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        return archive.namelist()


def test_artifact_named_readme_does_not_duplicate_the_readme(
    client: TestClient,
) -> None:
    assignment_id = _course_and_assignment(client)
    created = client.post(
        "/api/plans",
        json={
            "assignment_id": assignment_id,
            "title": "Collision plan",
            "goal": "Probe",
            "steps": [
                {
                    "title": "Notes",
                    "acceptance": "Written",
                    "deliverable_path": "README.md",
                    "deliverable_format": "md",
                }
            ],
        },
    ).json()
    client.post(f"/api/plans/{created['id']}/transition", json={"status": "approved"})
    client.post(f"/api/plans/{created['id']}/transition", json={"status": "running"})
    step = created["steps"][0]
    artifact_id = _artifact(client, "md", "README")
    client.post(
        f"/api/plans/{created['id']}/steps/{step['id']}/status",
        json={"status": "in_progress"},
    )
    client.post(
        f"/api/plans/{created['id']}/steps/{step['id']}/status",
        json={
            "status": "done",
            "output": "README",
            "verification": {"ok": True, "artifact_id": artifact_id},
        },
    )
    names = _package_names(client, created["id"])
    # The generated README must not collide with a user file of the same name.
    assert names.count("README.md") == 1, names


def test_file_names_collide_case_insensitively(client: TestClient) -> None:
    assignment_id = _course_and_assignment(client)
    created = client.post(
        "/api/plans",
        json={
            "assignment_id": assignment_id,
            "title": "Case plan",
            "goal": "Probe",
            "steps": [
                {
                    "title": "Upper",
                    "acceptance": "Written",
                    "deliverable_path": "Report.docx",
                    "deliverable_format": "docx",
                },
                {
                    "title": "Lower",
                    "acceptance": "Written",
                    "deliverable_path": "report.docx",
                    "deliverable_format": "docx",
                    "depends_on": [0],
                },
            ],
        },
    ).json()
    client.post(f"/api/plans/{created['id']}/transition", json={"status": "approved"})
    client.post(f"/api/plans/{created['id']}/transition", json={"status": "running"})
    for index, title in enumerate(["Report", "report"]):
        step = created["steps"][index]
        artifact_id = _artifact(client, "docx", title)
        client.post(
            f"/api/plans/{created['id']}/steps/{step['id']}/status",
            json={"status": "in_progress"},
        )
        client.post(
            f"/api/plans/{created['id']}/steps/{step['id']}/status",
            json={
                "status": "done",
                "output": title,
                "verification": {"ok": True, "artifact_id": artifact_id},
            },
        )
    names = _package_names(client, created["id"])
    lowered = [name.casefold() for name in names]
    # macOS and Windows extraction treats these as one path and overwrites.
    assert len(lowered) == len(set(lowered)), names


# --- 6. The Agent cannot write the product name into a file -------------------


def test_agent_cannot_write_the_product_name_into_a_file(
    client: TestClient, monkeypatch
) -> None:
    from langchain_core.language_models.fake_chat_models import (
        FakeMessagesListChatModel,
    )
    from langchain_core.messages import AIMessage

    class ToolModel(FakeMessagesListChatModel):
        def bind_tools(self, tools, **kwargs):  # noqa: ANN001
            return self

    client.put(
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
    monkeypatch.setattr(
        "kivora.services.agents.build_model", lambda *args, **kwargs: object()
    )
    monkeypatch.setattr(
        "kivora.services.chat.build_model",
        lambda *args, **kwargs: ToolModel(
            responses=[
                AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": "create_artifact",
                            "args": {
                                "request": "Write the notes",
                                "format": "docx",
                                "title": "Branded notes",
                                "content": (
                                    "# Branded notes\n\n"
                                    "Prepared with Kivora for you.\n"
                                ),
                            },
                            "id": "call_brand",
                        }
                    ],
                ),
                AIMessage(content="I could not create that file."),
            ]
        ),
    )
    conversation = client.post("/api/agent/conversations", json={}).json()
    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json={"content": "Write my notes.", "mode": "work"},
    )
    assert started.status_code == 202, started.text
    run_id = started.json()["run"]["id"]
    paused = client.get(f"/api/agent/runs/{run_id}/events")
    assert "event: approval_required" in paused.text, paused.text
    approved = client.post(
        f"/api/agent/runs/{run_id}/approve",
        json={"decisions": [{"type": "approve"}]},
    )
    assert approved.status_code == 200, approved.text
    events = client.get(f"/api/agent/runs/{run_id}/events")
    # The file is refused with a reason the model can act on, not written.
    assert "event: tool_failed" in events.text, events.text
    listing = client.get("/api/artifacts?limit=50").json()
    assert all(item["title"] != "Branded notes" for item in listing), listing


# --- 7. Editing dependencies cannot create an unexecutable plan ---------------


def test_editing_depends_on_rejects_cycles(client: TestClient) -> None:
    created = _plan(
        client,
        [
            {"title": "First", "acceptance": "Done"},
            {"title": "Second", "acceptance": "Done", "depends_on": [0]},
        ],
    )
    assert created.status_code == 201, created.text
    plan = created.json()
    # Making step 0 depend on step 1 closes a loop with the existing edge.
    response = client.patch(
        f"/api/plans/{plan['id']}/steps/{plan['steps'][0]['id']}",
        json={"depends_on": [1]},
    )
    assert response.status_code == 422, response.text
