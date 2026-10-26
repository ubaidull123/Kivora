"""Gate 2 — Workspace intelligence, knowledge indexing, and scoped filesystem grants.

Spec §12 Gate 2 PASS:
- Agent answers a question from a local PDF with a page reference.
- Reads course context.
- Updates permitted note.
- Denies unauthorized external access.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime
from pathlib import Path

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from test_chat import ToolModel, _enable_ai, _fake_chat_model

from alembic import command
from kivora.agent.backends import ScopedFilesystemBackend
from kivora.agent.memory import DurableMemoryStore, WorkspaceKnowledgeIndex
from kivora.agent.policy import PermissionPolicy, PolicyViolation
from kivora.artifacts import Block, Plan
from kivora.artifacts.adapters.pdf import PdfAdapter
from kivora.core.context import AppContext
from kivora.models import (
    Assignment,
    ChecklistItem,
    Course,
    Note,
    SourceRef,
)
from kivora.schemas import NoteUpdate
from kivora.services.notes import NoteService

# --------------------------------------------------------------------------
# Fixtures & Helpers
# --------------------------------------------------------------------------

def _two_page_pdf_bytes() -> bytes:
    """Create a 2-page PDF where page 2 contains experimental results."""
    blocks = [
        Block(type="heading", text="Physics Lecture Notes", level=1),
        Block(type="paragraph", text="Page 1: Classical mechanics overview and Newton's laws of motion."),
    ]
    # Add paragraphs to flow onto page 2
    for i in range(8):
        blocks.append(Block(type="paragraph", text=f"Observation block {i} recording gravitational measurements and baseline sensor calibrations across repeated trials. " * 5))
    blocks.append(Block(type="heading", text="Experimental Results", level=2))
    blocks.append(Block(type="paragraph", text="The measured gravitational acceleration was g = 9.80665 m/s^2."))
    blocks.append(Block(type="paragraph", text="The terminal velocity observed was exactly 42.5 m/s."))
    plan = Plan(format="pdf", title="Physics Lecture Notes", blocks=blocks)
    return PdfAdapter().generate(plan)


# --------------------------------------------------------------------------
# 1. Local PDF Extraction & Question Answering with Page References
# --------------------------------------------------------------------------

def test_knowledge_index_returns_exact_page_reference(client: TestClient, app_context: AppContext) -> None:
    """PASS requirement: answer question from a local PDF with exact page reference."""
    # Create a note to attach to
    with app_context.db.session() as session:
        note = Note(id="n_pdf_host", title="Physics Reading", body="Lecture 1 reading.")
        session.add(note)
        session.commit()

    # 1. Upload multi-page PDF as an attachment
    pdf_bytes = _two_page_pdf_bytes()
    upload_resp = client.post(
        "/api/attachments",
        files={"file": ("physics_notes.pdf", pdf_bytes, "application/pdf")},
        data={"target_type": "note", "target_id": "n_pdf_host"},
    )
    assert upload_resp.status_code == 201, upload_resp.text
    attachment_id = upload_resp.json()["id"]

    # 2. Search knowledge index for terminal velocity
    index = WorkspaceKnowledgeIndex(app_context)
    results = index.search_knowledge("terminal velocity 42.5", limit=5)

    assert len(results) > 0
    match = next((r for r in results if r["source_id"] == attachment_id), None)
    assert match is not None
    # Crucial PASS assertion: chunk has page reference "page 2"
    assert match["reference"] in ("page 2", "p. 2")
    assert "42.5" in match["excerpt"]

    # 3. Reading via ScopedFilesystemBackend /workspace/attachments/<id>
    backend = ScopedFilesystemBackend(app_context)
    payload = backend.read_file(f"/workspace/attachments/{attachment_id}")
    assert payload["status"] == "ok"
    assert payload["file_name"] == "physics_notes.pdf"
    assert "notice" in payload
    # Assert page 2 chunk is present
    p2_chunks = [c for c in payload["chunks"] if c["reference"] in ("page 2", "p. 2")]
    assert len(p2_chunks) > 0
    assert "9.80665" in p2_chunks[0]["text"]

    # Create a conversation and chat_run for citation linking
    from kivora.models import ChatConversation, ChatRun
    with app_context.db.session() as session:
        conv = ChatConversation(id="c_test_pdf", title="PDF Chat")
        session.add(conv)
        chat_run = ChatRun(id="run-test-pdf", conversation_id="c_test_pdf", mode="work", status="completed")
        session.add(chat_run)
        session.commit()

    # 4. Audit citation record
    ref = index.record_citation(
        run_id="run-test-pdf",
        source_type="attachment",
        source_id=attachment_id,
        reference="page 2",
        excerpt="The terminal velocity observed was exactly 42.5 m/s.",
    )
    assert ref.id is not None
    with app_context.db.session() as session:
        stored_ref = session.get(SourceRef, ref.id)
        assert stored_ref is not None
        assert stored_ref.reference == "page 2"


# --------------------------------------------------------------------------
# 2. Reading Course Context
# --------------------------------------------------------------------------

def test_reads_course_context(client: TestClient, app_context: AppContext) -> None:
    """PASS requirement: reads course context, assignments, and notes."""
    with app_context.db.session() as session:
        course = Course(
            id="c_phys101",
            name="Physics 101",
            code="PHYS-101",
            term="Fall 2026",
            color="#2563eb",
        )
        session.add(course)

        assignment = Assignment(
            id="a_lab1",
            course_id="c_phys101",
            title="Lab 1: Gravity and Drag",
            description="Measure acceleration due to gravity.",
            status="doing",
            priority="high",
            due_at=datetime(2026, 11, 15, 23, 59, tzinfo=UTC),
        )
        session.add(assignment)

        item1 = ChecklistItem(assignment_id="a_lab1", text="Drop spheres", done=True, position=0)
        item2 = ChecklistItem(assignment_id="a_lab1", text="Calculate g", done=False, position=1)
        session.add_all([item1, item2])

        note = Note(
            id="n_phys_intro",
            course_id="c_phys101",
            assignment_id="a_lab1",
            title="Newtonian Mechanics Notes",
            body="Force equals mass times acceleration (F=ma).",
            tags=["physics", "mechanics"],
        )
        session.add(note)
        session.commit()

    index = WorkspaceKnowledgeIndex(app_context)
    overview = index.overview(limit=10)

    # Assert course context is discoverable
    assert any(c["id"] == "c_phys101" and c["name"] == "Physics 101" for c in overview["courses"])
    assert any(a["id"] == "a_lab1" and a["title"] == "Lab 1: Gravity and Drag" for a in overview["assignments"])
    assert any(n["id"] == "n_phys_intro" and "mechanics" in n["tags"] for n in overview["recent_notes"])

    # Test reading via ScopedFilesystemBackend /workspace/notes and /workspace/assignments
    backend = ScopedFilesystemBackend(app_context)
    note_item = backend.read_file("/workspace/notes/n_phys_intro")
    assert note_item["title"] == "Newtonian Mechanics Notes"
    assert note_item["course_name"] == "Physics 101"
    assert "F=ma" in note_item["content"]

    assign_item = backend.read_file("/workspace/assignments/a_lab1")
    assert assign_item["title"] == "Lab 1: Gravity and Drag"
    assert assign_item["course_name"] == "Physics 101"
    assert len(assign_item["checklist"]) == 2


# --------------------------------------------------------------------------
# 3. Updating Permitted Note
# --------------------------------------------------------------------------

def test_updates_permitted_note(app_context: AppContext) -> None:
    """PASS requirement: updates permitted note with version increment and audit."""
    with app_context.db.session() as session:
        note = Note(
            id="n_editable",
            title="Initial Lecture Notes",
            body="First draft of lecture notes.",
            tags=["draft"],
        )
        session.add(note)
        session.commit()

    # Update via NoteService through the agent domain API
    service = NoteService(app_context)
    updated = service.update("n_editable", NoteUpdate(
        version=1,
        title="Final Lecture Notes",
        body="Revised notes with experimental error bounds: g = 9.81 +/- 0.02 m/s^2.",
    ))
    assert updated.title == "Final Lecture Notes"
    assert updated.version == 2
    assert "9.81" in updated.body

    # Check diff generation
    backend = ScopedFilesystemBackend(app_context)
    diff_res = backend.diff_file(
        "/workspace/notes/n_editable",
        proposed_content="Revised notes with experimental error bounds: g = 9.81 +/- 0.02 m/s^2.",
    )
    assert diff_res["identical"] is True

    # Test diff detecting differences
    diff_res2 = backend.diff_file(
        "/workspace/notes/n_editable",
        proposed_content="Different text entirely.",
    )
    assert diff_res2["identical"] is False
    assert "-Revised notes" in diff_res2["diff"]


# --------------------------------------------------------------------------
# 4. Scoped Filesystem & Denying Unauthorized External Access
# --------------------------------------------------------------------------

def test_scratch_namespace_isolation(app_context: AppContext) -> None:
    """Private disposable /scratch namespace allows bounded agent work."""
    backend = ScopedFilesystemBackend(app_context)

    # Write to scratch
    w_res = backend.write_file("/scratch/calc.py", "result = 42 * 2\nprint(result)\n")
    assert w_res["status"] == "ok"
    assert w_res["bytes_written"] > 0

    # Read from scratch
    r_res = backend.read_file("/scratch/calc.py")
    assert r_res["status"] == "ok"
    assert "result = 42 * 2" in r_res["content"]

    # Edit in scratch
    e_res = backend.edit_file("/scratch/calc.py", "42 * 2", "100")
    assert e_res["status"] == "ok"
    assert e_res["replacements"] == 1

    r_edited = backend.read_file("/scratch/calc.py")
    assert "result = 100" in r_edited["content"]

    # Move in scratch
    m_res = backend.move_file("/scratch/calc.py", "/scratch/calc_final.py")
    assert m_res["status"] == "ok"

    # Listing scratch
    listing = backend.list_files("/scratch")
    assert any(item["name"] == "calc_final.py" for item in listing)


def test_external_grant_scopes_and_revocation(app_context: AppContext, tmp_path: Path) -> None:
    """External folder mounts enforce READ vs READ_WRITE scopes and revocability."""
    policy = PermissionPolicy(app_context)
    backend = ScopedFilesystemBackend(app_context, policy)

    # Create an external directory with a data file
    ext_dir = tmp_path / "project_files"
    ext_dir.mkdir()
    (ext_dir / "experiment.csv").write_text("trial,time,velocity\n1,0.5,4.9\n2,1.0,9.8\n")

    # 1. READ-only grant
    read_grant = policy.create_grant(ext_dir, scope="READ", label="Physics Data")
    assert read_grant.id is not None
    assert read_grant.scope == "READ"

    # Reading succeeds
    file_path = f"/external/{read_grant.id}/experiment.csv"
    read_res = backend.read_file(file_path)
    assert read_res["status"] == "ok"
    assert "trial,time,velocity" in read_res["content"]

    # Writing is DENIED
    with pytest.raises(PolicyViolation) as exc_info:
        backend.write_file(f"/external/{read_grant.id}/output.txt", "new trial data")
    assert "READ-only" in str(exc_info.value)

    # 2. Upgrade / create READ_WRITE grant
    rw_grant = policy.create_grant(ext_dir, scope="READ_WRITE", label="Physics Workspace")
    write_res = backend.write_file(f"/external/{rw_grant.id}/output.txt", "trial 3 data")
    assert write_res["status"] == "ok"

    # Verify write reached physical disk
    assert (ext_dir / "output.txt").read_text() == "trial 3 data"

    # 3. Revoke grant
    revoked = policy.revoke_grant(rw_grant.id)
    assert revoked is True

    # Subsequent access is immediately DENIED
    with pytest.raises(PolicyViolation) as exc_info2:
        backend.read_file(f"/external/{rw_grant.id}/output.txt")
    assert "No active permission grant found" in str(exc_info2.value)


def test_denies_unauthorized_external_and_system_access(app_context: AppContext) -> None:
    """PASS requirement: strictly deny ungranted, system, escaping, or sensitive paths."""
    policy = PermissionPolicy(app_context)
    backend = ScopedFilesystemBackend(app_context, policy)

    # 1. Raw writes to /workspace are forbidden (must use domain tools)
    with pytest.raises(PolicyViolation) as exc:
        backend.write_file("/workspace/malicious.py", "import os; os.system('echo')")
    assert "Direct file writes to /workspace are forbidden" in str(exc.value)

    # 2. Directory traversal attempt outside allowed paths
    with pytest.raises(PolicyViolation) as exc2:
        policy.validate_and_resolve("/scratch/../../etc/passwd")
    assert "Directory traversal" in str(exc2.value)

    # 3. Arbitrary host paths not in /workspace, /scratch, or /external
    with pytest.raises(PolicyViolation) as exc3:
        policy.validate_and_resolve("/etc/passwd")
    assert "outside permitted namespaces" in str(exc3.value)

    with pytest.raises(PolicyViolation) as exc4:
        policy.validate_and_resolve("/var/log/system.log")
    assert "outside permitted namespaces" in str(exc4.value)

    # 4. Sensitive files (.env, .git, ssh keys) within scratch are blocked
    with pytest.raises(PolicyViolation) as exc5:
        policy.validate_and_resolve("/scratch/.env")
    assert "sensitive file" in str(exc5.value).lower()

    with pytest.raises(PolicyViolation) as exc6:
        policy.validate_and_resolve("/scratch/id_rsa")
    assert "sensitive file" in str(exc6.value).lower()


# --------------------------------------------------------------------------
# 5. User-Controlled Durable Memories
# --------------------------------------------------------------------------

def test_durable_memory_store_lifecycle(app_context: AppContext) -> None:
    """Spec §5: user-controlled durable memories with inspect/edit/delete actions."""
    store = DurableMemoryStore(app_context)

    # 1. Save memory
    saved = store.save_memory(
        key="exam_format",
        content="Physics 101 exams allow one 8.5x11 inch formula sheet.",
        category="course_fact",
        source_ref="p. 1",
    )
    assert saved["status"] == "saved"
    mem_id = saved["id"]

    # 2. List memories
    mems = store.list_memories(category="course_fact")
    assert len(mems) == 1
    assert mems[0]["key"] == "exam_format"
    assert "formula sheet" in mems[0]["content"]

    # 3. Update memory with same key
    store.save_memory(
        key="exam_format",
        content="Physics 101 exams allow one two-sided formula sheet and non-graphing calculator.",
        category="course_fact",
    )
    updated_mems = store.list_memories(category="course_fact")
    assert len(updated_mems) == 1
    assert "non-graphing calculator" in updated_mems[0]["content"]

    # 4. Delete memory
    deleted = store.delete_memory(mem_id)
    assert deleted is True
    assert len(store.list_memories(category="course_fact")) == 0


# --------------------------------------------------------------------------
# 6. Alembic Migration 0013 Upgrade Test
# --------------------------------------------------------------------------

def test_migration_0013_creates_tables(tmp_path: Path) -> None:
    """Verifies Alembic migration 0013 cleanly creates permission_grants, source_refs, and agent_memories."""
    db = tmp_path / "migrate_test.db"
    config = Config()
    config.set_main_option(
        "script_location", str((Path(__file__).parents[1] / "alembic").resolve())
    )
    config.set_main_option("sqlalchemy.url", f"sqlite:///{db}")

    # Upgrade through 0012 then 0013
    command.upgrade(config, "0012_agent_run_journal")
    command.upgrade(config, "0013_workspace_intelligence_grants")

    with sqlite3.connect(db) as connection:
        version = connection.execute("SELECT version_num FROM alembic_version").fetchone()[0]
        assert version == "0013_workspace_intelligence_grants"

        # Check table schemas exist
        cursor = connection.cursor()
        tables = [
            row[0]
            for row in cursor.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        ]
        assert "permission_grants" in tables
        assert "source_refs" in tables
        assert "agent_memories" in tables


# --------------------------------------------------------------------------
# 7. End-to-End Work Agent Flow (PDF QA with Page Ref & Note Update Approval)
# --------------------------------------------------------------------------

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


def test_agent_work_answers_pdf_with_page_reference(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    """PASS verification: agent in Work mode calls search_knowledge, retrieves page 2 citation, and answers."""
    _enable_ai(client)
    with app_context.db.session() as session:
        note = Note(id="n_phys_qa", title="Physics Document", body="Uploaded reading.")
        session.add(note)
        session.commit()

    pdf_bytes = _two_page_pdf_bytes()
    upload_resp = client.post(
        "/api/attachments",
        files={"file": ("physics_notes.pdf", pdf_bytes, "application/pdf")},
        data={"target_type": "note", "target_id": "n_phys_qa"},
    )
    assert upload_resp.status_code == 201

    fake_model = ToolModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "search_knowledge",
                        "args": {"query": "terminal velocity"},
                        "id": "call_search_1",
                    }
                ],
            ),
            AIMessage(
                content="According to page 2 of the physics lecture notes, the terminal velocity observed was 42.5 m/s."
            ),
        ]
    )
    _fake_chat_model(monkeypatch, fake_model)

    conversation = client.post("/api/agent/conversations", json={}).json()
    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json={"content": "What was the terminal velocity observed in the experiment?", "mode": "work"},
    )
    assert started.status_code == 202
    run_id = started.json()["run"]["id"]

    events = _parse_sse(client.get(f"/api/agent/runs/{run_id}/events").text)
    assert any(e["type"] == "tool_started" and e["tool"] == "search_knowledge" for e in events)
    assert any(e["type"] in ("tool_finished", "tool_completed") and e["tool"] == "search_knowledge" for e in events)

    detail = client.get(f"/api/agent/conversations/{conversation['id']}").json()
    assistant_msgs = [m for m in detail["messages"] if m["role"] == "assistant"]
    assert len(assistant_msgs) == 1
    assert "page 2" in assistant_msgs[0]["content"]
    assert "42.5 m/s" in assistant_msgs[0]["content"]

    receipts = client.get(f"/api/agent/runs/{run_id}/receipts").json()["receipts"]
    assert any(r["tool"] == "search_knowledge" and r["status"] == "completed" for r in receipts)


def test_agent_work_updates_note_with_approval(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    """PASS verification: agent in Work mode proposes note update, pauses for approval, and commits write receipt."""
    _enable_ai(client)
    with app_context.db.session() as session:
        note = Note(id="n_to_update", title="Draft Lecture Note", body="Old draft body.")
        session.add(note)
        session.commit()

    update_model = ToolModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "update_note",
                        "args": {
                            "note_id": "n_to_update",
                            "body": "Updated lecture notes with error bars: g = 9.81 +/- 0.02.",
                            "title": "Final Lecture Note",
                        },
                        "id": "call_update_note_1",
                    }
                ],
            ),
            AIMessage(content="I have updated the note with the final error analysis."),
        ]
    )
    _fake_chat_model(monkeypatch, update_model)

    conversation = client.post("/api/agent/conversations", json={}).json()
    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json={"content": "Update the draft lecture note with the final error analysis.", "mode": "work"},
    )
    assert started.status_code == 202
    run_id = started.json()["run"]["id"]

    events = _parse_sse(client.get(f"/api/agent/runs/{run_id}/events").text)
    assert any(e["type"] == "approval_required" for e in events)

    # Approve update
    approval = client.post(
        f"/api/agent/runs/{run_id}/approve", json={"decisions": [{"type": "approve"}]}
    )
    assert approval.status_code == 200

    # Resume stream
    resumed = _parse_sse(client.get(f"/api/agent/runs/{run_id}/events").text)
    assert any(e["type"] == "message_final" for e in resumed)

    # Verify database was updated
    with app_context.db.session() as session:
        updated_note = session.get(Note, "n_to_update")
        assert updated_note is not None
        assert updated_note.title == "Final Lecture Note"
        assert "g = 9.81" in updated_note.body
        assert updated_note.version == 2

    # Verify write receipt exists
    receipts = client.get(f"/api/agent/runs/{run_id}/receipts").json()["receipts"]
    write_receipts = [r for r in receipts if r["tool"] == "update_note"]
    assert len(write_receipts) == 1
    assert write_receipts[0]["side_effect"] == "write"
    assert write_receipts[0]["status"] == "completed"
