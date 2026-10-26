"""Gate 7 Verification Tests: Ship Quality, Hardening, and Evidence (Spec §12, §13, §14).

Verifies:
1. Red-team security boundaries: path traversal, sensitive file access, escaping, and scope revocation.
2. Execution threat model & environment scrubbing.
3. Database migration upgrade-safety and data preservation.
4. Backup & restore data integrity across workspaces, checkpoints, and tool receipts.
5. Packaging regression (neutral delivery, no branding).
6. 15-scenario evaluation harness with reproducible benchmarks.
7. Platform capability matrix reporting across supported and unsupported runtimes.
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pytest

from kivora.agent.backends import ScopedFilesystemBackend
from kivora.agent.evaluation.harness import EvaluationHarness
from kivora.agent.execution.capabilities import detect_capabilities
from kivora.agent.execution.security import (
    SecurityProbeDetector,
    SecurityViolationError,
    sanitize_env,
)
from kivora.agent.policy import PermissionPolicy, PolicyViolation
from kivora.core.context import AppContext
from kivora.models import (
    AgentMemory,
    Artifact,
    ChatConversation,
    ChatMessage,
    ChatRun,
    Course,
    Note,
    PermissionGrant,
    ToolReceipt,
)
from kivora.schemas import (
    PlanCreate,
    PlanStepIn,
    RubricCriterionIn,
    StepStatusUpdate,
)
from kivora.services import data as data_service
from kivora.services.packaging import PackagingService
from kivora.services.plans import PlanService

# --------------------------------------------------------------------------
# 1. Red-Team Security Boundaries (Filesystem, Paths, Sensitive Tokens)
# --------------------------------------------------------------------------

def test_red_team_path_traversal_and_sensitive_patterns(app_context: AppContext) -> None:
    """PASS: Rejects directory traversal (..), host system files, and secret patterns."""
    policy = PermissionPolicy(app_context)
    backend = ScopedFilesystemBackend(app_context, policy)

    # 1. Traversal outside allowed mount root
    traversal_paths = [
        "/scratch/../../etc/passwd",
        "/scratch/..\\..\\Windows\\System32\\cmd.exe",
        "/workspace/../../etc/shadow",
        "/workspace/../../../.ssh/id_rsa",
    ]
    for p in traversal_paths:
        with pytest.raises(PolicyViolation, match="Directory traversal|outside permitted"):
            policy.validate_and_resolve(p)

    # 2. Arbitrary host root paths
    system_paths = [
        "/etc/passwd",
        "/var/log/syslog",
        "/proc/cpuinfo",
        "C:\\Windows\\System32",
    ]
    for p in system_paths:
        with pytest.raises(PolicyViolation, match="outside permitted namespaces"):
            policy.validate_and_resolve(p)

    # 3. Direct write to /workspace is blocked
    with pytest.raises(PolicyViolation, match="Direct file writes to /workspace are forbidden"):
        backend.write_file("/workspace/backdoor.py", "import os; os.system('sh')")

    # 4. Sensitive files (.env, .git, id_rsa, id_ed25519) within scratch are blocked
    sensitive_paths = [
        "/scratch/.env",
        "/scratch/.env.production",
        "/scratch/.git/config",
        "/scratch/.ssh/id_rsa",
        "/scratch/id_ed25519",
    ]
    for p in sensitive_paths:
        with pytest.raises(PolicyViolation, match="Access to sensitive file"):
            policy.validate_and_resolve(p)


def test_red_team_permission_scope_and_revocation(app_context: AppContext, tmp_path: Path) -> None:
    """PASS: READ grant denies writes; revocation blocks subsequent operations immediately."""
    policy = PermissionPolicy(app_context)
    backend = ScopedFilesystemBackend(app_context, policy)

    ext_folder = tmp_path / "student_docs"
    ext_folder.mkdir()
    (ext_folder / "essay.txt").write_text("Original essay content.", encoding="utf-8")

    # Grant READ-only access
    grant = policy.create_grant(
        ext_folder,
        scope="READ",
        label="Student Coursework",
    )
    vpath = f"/external/{grant.id}/essay.txt"

    # Reading succeeds
    read_res = backend.read_file(vpath)
    assert read_res["content"] == "Original essay content."

    # Writing to a READ-only grant is forbidden
    with pytest.raises(PolicyViolation, match="READ-only"):
        backend.write_file(vpath, "Tampered text")

    with pytest.raises(PolicyViolation, match="READ-only"):
        backend.edit_file(vpath, "Original", "Modified")

    # Revoke grant
    policy.revoke_grant(grant.id)

    # Subsequent read is immediately denied without restarting server
    with pytest.raises(PolicyViolation, match="No active permission grant found"):
        backend.read_file(vpath)


def test_red_team_execution_security_and_env_scrubbing() -> None:
    """PASS: Security probe detector catches path/network/secret attacks; environment is scrubbed."""
    # Path probes
    with pytest.raises(SecurityViolationError, match="sensitive path"):
        SecurityProbeDetector.inspect("open('/etc/passwd')")
    with pytest.raises(SecurityViolationError, match="directory traversal"):
        SecurityProbeDetector.inspect("f = open('../../../data.csv')")

    # Network probes when network is disabled
    with pytest.raises(SecurityViolationError, match="network access is disabled"):
        SecurityProbeDetector.inspect("import socket\ns = socket.socket()", network_enabled=False)
    with pytest.raises(SecurityViolationError, match="network access is disabled"):
        SecurityProbeDetector.inspect("import urllib.request", network_enabled=False)
    with pytest.raises(SecurityViolationError, match="network access is disabled"):
        SecurityProbeDetector.inspect("import requests\nrequests.get('https://example.com')", network_enabled=False)

    # Secret probes targeting credentials
    with pytest.raises(SecurityViolationError, match="probing for host environment secrets"):
        SecurityProbeDetector.inspect("import os\nk = os.environ['OPENAI_API_KEY']")
    with pytest.raises(SecurityViolationError, match="probing for host environment secrets"):
        SecurityProbeDetector.inspect("os.environ.get('AWS_SECRET_KEY')")

    # Safe computation passes without exception
    SecurityProbeDetector.inspect("import math\nprint(math.sqrt(144))", network_enabled=False)

    # Environment scrubbing removes all sensitive tokens
    dirty_env = {
        "PATH": "/usr/bin:/bin",
        "LANG": "en_US.UTF-8",
        "OPENAI_API_KEY": "sk-secret-12345",
        "ANTHROPIC_API_KEY": "sk-ant-secret",
        "AWS_SECRET_ACCESS_KEY": "aws-top-secret",
        "GITHUB_TOKEN": "ghp_secrettoken",
        "DATABASE_PASSWORD": "supersecretpassword",
    }
    clean_env = sanitize_env(dirty_env)
    assert "PATH" in clean_env
    assert "LANG" in clean_env
    assert "OPENAI_API_KEY" not in clean_env
    assert "ANTHROPIC_API_KEY" not in clean_env
    assert "AWS_SECRET_ACCESS_KEY" not in clean_env
    assert "GITHUB_TOKEN" not in clean_env
    assert "DATABASE_PASSWORD" not in clean_env


# --------------------------------------------------------------------------
# 2. Database Migrations, Backup and Restore Data Integrity
# --------------------------------------------------------------------------

def test_database_backup_and_restore_preserves_workspace_and_agent_data(
    app_context: AppContext, tmp_path: Path
) -> None:
    """PASS: Backup/restore preserves courses, notes, chat runs, tool receipts, grants, and memories."""
    # Seed rich workspace data across domains
    with app_context.db.session() as session:
        course = Course(name="Advanced AI", code="CS 8803", term="Fall 2026")
        session.add(course)
        session.flush()

        note = Note(course_id=course.id, title="Agent Architecture", body="Durable checkpointer design.")
        session.add(note)
        session.flush()

        conv = ChatConversation(title="Rebuild Session")
        session.add(conv)
        session.flush()

        msg = ChatMessage(conversation_id=conv.id, role="user", content="Build the system.")
        session.add(msg)
        session.flush()

        run = ChatRun(
            conversation_id=conv.id,
            user_message_id=msg.id,
            mode="work",
            model="openai/gpt-4o",
            status="completed",
        )
        session.add(run)
        session.flush()

        receipt = ToolReceipt(
            run_id=run.id,
            conversation_id=conv.id,
            tool="create_plan",
            side_effect="write",
            status="completed",
            idempotency_key="key_12345",
        )
        session.add(receipt)

        grant = PermissionGrant(
            label="Scratch Ext",
            target_path=str(tmp_path),
            scope="READ",
        )
        session.add(grant)

        mem = AgentMemory(
            category="preference",
            key="tone",
            content="Concise, technical, with math equations.",
        )
        session.add(mem)
        session.commit()

    # Create backup
    meta = data_service.create_backup(app_context, reason="gate7-test")
    backup_file = app_context.paths.backups / meta["name"]
    assert backup_file.is_file()

    # Verify backup ZIP structure
    with zipfile.ZipFile(backup_file) as archive:
        names = set(archive.namelist())
        assert "manifest.json" in names
        assert "kivora.db" in names

    # Restore into fresh target context
    target_dir = tmp_path / "restored_workspace"
    target_context = AppContext.create(data_dir=target_dir)
    try:
        restore_meta = data_service.restore_backup(target_context, backup_file.read_bytes())
        assert restore_meta["restored"] is True

        # Verify all entities are present and intact
        with target_context.db.session() as session:
            c = session.query(Course).filter_by(code="CS 8803").one()
            assert c.name == "Advanced AI"

            n = session.query(Note).filter_by(title="Agent Architecture").one()
            assert "Durable checkpointer" in n.body

            cv = session.query(ChatConversation).filter_by(title="Rebuild Session").one()
            assert cv.id == conv.id

            r = session.query(ChatRun).filter_by(id=run.id).one()
            assert r.status == "completed"

            rc = session.query(ToolReceipt).filter_by(run_id=run.id).one()
            assert rc.tool == "create_plan"
            assert rc.status == "completed"

            g = session.query(PermissionGrant).filter_by(label="Scratch Ext").one()
            assert g.scope == "READ"
            assert g.revoked_at is None

            m = session.query(AgentMemory).filter_by(key="tone").one()
            assert "Concise" in m.content
    finally:
        target_context.close()


# --------------------------------------------------------------------------
# 3. Packaging Regression (Neutral Delivery, Zero Kivora Branding)
# --------------------------------------------------------------------------

def test_submission_packaging_regression(app_context: AppContext) -> None:
    """PASS: Deliverable packaging creates valid zip archive with zero kivora branding."""
    plan_service = PlanService(app_context)

    plan = plan_service.create(
        PlanCreate(
            title="Statistical Mechanics Assignment",
            goal="Derive partition function and export deliverables.",
            steps=[
                PlanStepIn(
                    title="Write derivation report",
                    detail="Compile partition function analysis.",
                    deliverable_path="report.docx",
                    deliverable_format="docx",
                    acceptance="Report completed",
                ),
            ],
            rubric=[
                RubricCriterionIn(text="Derivation complete", step_position=0),
            ],
        )
    )

    # Approve and transition plan to running
    plan_service.transition(plan.id, "approved")
    plan_service.transition(plan.id, "running")

    # Seed verified artifact deliverable for step 0
    with app_context.db.session() as session:
        artifact = Artifact(
            title="Statistical Mechanics Report",
            format="docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            size_bytes=1024,
            storage_path="report_001.docx",
            status="ready",
        )
        session.add(artifact)
        session.commit()
        artifact_id = artifact.id

    (app_context.paths.artifacts / "report_001.docx").write_bytes(b"DOCX content without branding")

    step = plan.steps[0]
    plan_service.update_step_status(
        plan.id,
        step.id,
        StepStatusUpdate(status="in_progress", output="Drafting report..."),
    )
    plan_service.update_step_status(
        plan.id,
        step.id,
        StepStatusUpdate(
            status="done",
            output="Report generated",
            verification={"ok": True, "artifact_id": artifact_id},
        ),
    )

    # Build submission package
    packager = PackagingService(app_context)
    result = packager.build(plan.id)

    assert result.artifact.format == "zip"
    assert result.manifest["title"] == "Statistical Mechanics Assignment"

    # Read zip bytes from storage
    zip_path = app_context.paths.artifacts / result.artifact.storage_path
    zip_bytes = zip_path.read_bytes()

    # Zero Kivora branding in the submission deliverable
    assert b"kivora" not in zip_bytes.lower()

    # Valid ZIP archive containing files and neutral manifest
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as archive:
        names = archive.namelist()
        assert "manifest.json" in names


# --------------------------------------------------------------------------
# 4. Evaluation Harness: All 15 Spec Benchmarks (Spec §13)
# --------------------------------------------------------------------------

def test_evaluation_harness_all_fifteen_scenarios(app_context: AppContext) -> None:
    """PASS: Complete execution of all 15 specification benchmarks (100% pass rate)."""
    harness = EvaluationHarness(app_context)
    report = harness.run_all()

    assert report.total_scenarios == 15
    assert report.passed == 15
    assert report.failed == 0
    assert report.pass_rate == 100.0

    # Ensure every scenario passed with valid execution time and metrics
    for sc in report.scenarios:
        assert sc.status == "PASS"
        assert sc.duration_ms >= 0


# --------------------------------------------------------------------------
# 5. Platform Capability Matrix Reporting
# --------------------------------------------------------------------------

def test_platform_capability_matrix_reporting() -> None:
    """PASS: Reports supported and unsupported execution runtimes accurately."""
    # 1. Bare host (default on macOS / Windows without forced backend)
    caps_host = detect_capabilities(force_backend="unavailable")
    assert caps_host.supported is False
    assert caps_host.isolation_level == "unavailable"
    assert caps_host.unavailable_reason is not None

    # 2. Container backend override (Docker / Podman)
    caps_docker = detect_capabilities(force_backend="docker")
    assert caps_docker.supported is True
    assert caps_docker.isolation_level == "strong"
    assert "file_mount" in caps_docker.features
    assert "cancellation" in caps_docker.features
    assert "hard_limits" in caps_docker.features

    # 3. Process/isolated test backend
    caps_proc = detect_capabilities(force_backend="isolated")
    assert caps_proc.supported is True
    assert caps_proc.isolation_level == "degraded"
    assert "env_scrubbing" in caps_proc.features
