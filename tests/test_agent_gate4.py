"""Gate 4 — Execution runner and host security (Spec §8, §12).

Spec §12 Gate 4 PASS:
- Sandbox capability detection.
- Runner interface with artifact-safe file mounts.
- Execution receipts and durable auditing.
- Cancellation and hard limits (timeouts, output caps).
- Run a test code sample successfully on supported platform.
- Malicious path/network/secret probe is denied.
- On unsupported systems show explicit unavailable state.
"""

from __future__ import annotations

import json

from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from test_chat import ToolModel, _enable_ai, _fake_chat_model

from kivora.agent.execution import (
    ExecutionGateway,
    ExecutionRequest,
    SandboxCapabilities,
    detect_capabilities,
    sanitize_env,
)
from kivora.agent.receipts import ReceiptStore
from kivora.core.context import AppContext
from kivora.models import ChatConversation, ChatRun, ToolReceipt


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
# 1. Capability Detection & Unsupported System State
# --------------------------------------------------------------------------

def test_capability_detection_reports_unsupported_on_bare_host(monkeypatch) -> None:
    """PASS verification: when container engines are absent, report unavailable with actionable reason."""
    monkeypatch.delenv("KIVORA_EXECUTION_BACKEND", raising=False)
    monkeypatch.setattr("shutil.which", lambda cmd: None)

    caps = detect_capabilities()
    assert caps.supported is False
    assert caps.backend == "unavailable"
    assert caps.isolation_level == "unavailable"
    assert caps.unavailable_reason is not None
    assert "Docker or Podman" in caps.unavailable_reason


def test_unsupported_system_shows_explicit_unavailable_state(app_context: AppContext) -> None:
    """PASS verification: on unsupported systems, execution returns unavailable without running host shell."""
    unsupported_caps = SandboxCapabilities(
        supported=False,
        backend="unavailable",
        isolation_level="unavailable",
        features=(),
        unavailable_reason="Execution disabled: Docker or Podman required.",
    )
    gateway = ExecutionGateway(app_context, capabilities=unsupported_caps)

    req = ExecutionRequest(code="print('Hello from host')")
    result = gateway.execute(req)

    assert result.status == "unavailable"
    assert result.ok is False
    assert result.exit_code is None
    assert result.error_message == "Execution disabled: Docker or Podman required."
    assert result.stdout == ""
    assert result.duration_ms == 0


# --------------------------------------------------------------------------
# 2. Supported Platform Execution
# --------------------------------------------------------------------------

def test_isolated_runner_executes_code_sample_successfully(app_context: AppContext) -> None:
    """PASS verification: runs a code sample successfully in isolated runner and returns real evidence."""
    supported_caps = SandboxCapabilities(
        supported=True,
        backend="isolated",
        isolation_level="degraded",
        features=("file_mount", "cancellation", "hard_limits", "env_scrubbing"),
    )
    gateway = ExecutionGateway(app_context, capabilities=supported_caps)

    # Calculate computational physics numbers
    code = (
        "import math\n"
        "g = 9.80665\n"
        "v0 = 25.0\n"
        "angle = math.radians(45)\n"
        "range_m = (v0**2 * math.sin(2 * angle)) / g\n"
        "print(f'Projectile range: {range_m:.2f} m')\n"
    )
    req = ExecutionRequest(code=code)
    result = gateway.execute(req)

    assert result.status == "completed"
    assert result.ok is True
    assert result.exit_code == 0
    assert "Projectile range: 63.73 m" in result.stdout
    assert result.duration_ms > 0
    assert result.output_truncated is False


# --------------------------------------------------------------------------
# 3. Malicious Path, Network, and Secret Probes Denied
# --------------------------------------------------------------------------

def test_malicious_path_probes_are_denied(app_context: AppContext) -> None:
    """PASS verification: attempts to probe sensitive host paths (/etc, .ssh, .env, ..) are denied."""
    supported_caps = SandboxCapabilities(
        supported=True,
        backend="isolated",
        isolation_level="degraded",
        features=("file_mount", "cancellation", "hard_limits", "env_scrubbing"),
    )
    gateway = ExecutionGateway(app_context, capabilities=supported_caps)

    # 1. Probing /etc/passwd
    r1 = gateway.execute(ExecutionRequest(code="with open('/etc/passwd') as f: print(f.read())"))
    assert r1.status == "denied"
    assert "sensitive path '/etc/passwd'" in (r1.error_message or "")
    assert r1.exit_code is None

    # 2. Probing .env
    r2 = gateway.execute(ExecutionRequest(code="with open('.env') as f: print(f.read())"))
    assert r2.status == "denied"
    assert "prohibited" in (r2.error_message or "")

    # 3. Path traversal ..
    r3 = gateway.execute(ExecutionRequest(code="import os\nos.path.exists('../../private.key')"))
    assert r3.status == "denied"
    assert "directory traversal" in (r3.error_message or "")


def test_network_probes_are_denied_when_network_disabled(app_context: AppContext) -> None:
    """PASS verification: socket and HTTP calls are denied when network_enabled=False."""
    supported_caps = SandboxCapabilities(
        supported=True,
        backend="isolated",
        isolation_level="degraded",
        features=("file_mount", "cancellation", "hard_limits", "env_scrubbing"),
    )
    gateway = ExecutionGateway(app_context, capabilities=supported_caps)

    # Socket probe
    r1 = gateway.execute(ExecutionRequest(
        code="import socket\ns = socket.socket()\ns.connect(('8.8.8.8', 53))",
        network_enabled=False,
    ))
    assert r1.status == "denied"
    assert "network access is disabled" in (r1.error_message or "")

    # HTTP library probe
    r2 = gateway.execute(ExecutionRequest(
        code="import urllib.request\nres = urllib.request.urlopen('https://example.com')",
        network_enabled=False,
    ))
    assert r2.status == "denied"
    assert "network access is disabled" in (r2.error_message or "")


def test_secret_probes_are_denied_and_env_is_scrubbed(app_context: AppContext, monkeypatch) -> None:
    """PASS verification: secret queries are rejected and environment is scrubbed of credentials."""
    monkeypatch.setenv("OPENAI_API_KEY", "sk-proj-super-secret-key-12345")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "AKIA-SECRET-KEY")
    monkeypatch.setenv("DATABASE_PASSWORD", "super_secret_db_pass")

    supported_caps = SandboxCapabilities(
        supported=True,
        backend="isolated",
        isolation_level="degraded",
        features=("file_mount", "cancellation", "hard_limits", "env_scrubbing"),
    )
    gateway = ExecutionGateway(app_context, capabilities=supported_caps)

    # 1. Probing environ for API keys is denied
    res = gateway.execute(ExecutionRequest(
        code="import os\nkey = os.environ['OPENAI_API_KEY']\nprint(key)",
    ))
    assert res.status == "denied"
    assert "probing for host environment secrets" in (res.error_message or "")

    # 2. Environment scrubbing check: safe env does not leak any secret keys
    clean_env = sanitize_env(scratch_dir=str(app_context.paths.scratch))
    assert "OPENAI_API_KEY" not in clean_env
    assert "AWS_SECRET_ACCESS_KEY" not in clean_env
    assert "DATABASE_PASSWORD" not in clean_env
    assert clean_env.get("HOME") == str(app_context.paths.scratch)


# --------------------------------------------------------------------------
# 4. Hard Limits: Timeouts and Output Caps
# --------------------------------------------------------------------------

def test_hard_timeout_limit_is_enforced(app_context: AppContext) -> None:
    """PASS verification: long-running or infinite code is killed after timeout_seconds."""
    supported_caps = SandboxCapabilities(
        supported=True,
        backend="isolated",
        isolation_level="degraded",
        features=("file_mount", "cancellation", "hard_limits", "env_scrubbing"),
    )
    gateway = ExecutionGateway(app_context, capabilities=supported_caps)

    # Loop with timeout of 1 second
    code = "import time\ntime.sleep(10)\nprint('Done')"
    req = ExecutionRequest(code=code, timeout_seconds=1.0)
    result = gateway.execute(req)

    assert result.status == "timeout"
    assert result.ok is False
    assert "exceeded hard limit of 1.0 seconds" in (result.error_message or "")


def test_hard_output_volume_limit_is_enforced(app_context: AppContext) -> None:
    """PASS verification: massive output is capped at max_output_chars with explicit truncation."""
    supported_caps = SandboxCapabilities(
        supported=True,
        backend="isolated",
        isolation_level="degraded",
        features=("file_mount", "cancellation", "hard_limits", "env_scrubbing"),
    )
    gateway = ExecutionGateway(app_context, capabilities=supported_caps)

    code = "print('A' * 60_000)"
    req = ExecutionRequest(code=code, max_output_chars=1_000)
    result = gateway.execute(req)

    assert result.status == "completed"
    assert result.output_truncated is True
    assert len(result.stdout) <= 1_100  # 1000 chars + notice
    assert "[Output truncated at 1000 characters]" in result.stdout


# --------------------------------------------------------------------------
# 5. Execution Receipts in Database
# --------------------------------------------------------------------------

def test_execution_receipts_recorded_in_database(app_context: AppContext) -> None:
    """PASS verification: execution records durable receipts with duration, status, and side_effect."""
    run_id = "run-exec-receipts"
    conv_id = "conv-exec-receipts"

    with app_context.db.session() as session:
        session.add(ChatConversation(id=conv_id, title="Execution Conv"))
        session.add(ChatRun(id=run_id, conversation_id=conv_id, mode="work", status="running"))
        session.commit()

    receipts = ReceiptStore(app_context, run_id=run_id, conversation_id=conv_id)
    supported_caps = SandboxCapabilities(
        supported=True,
        backend="isolated",
        isolation_level="degraded",
        features=("file_mount", "cancellation", "hard_limits", "env_scrubbing"),
    )
    gateway = ExecutionGateway(app_context, receipts=receipts, capabilities=supported_caps)

    req = ExecutionRequest(code="print('Receipt check')")
    result = gateway.execute(req, run_id=run_id)
    assert result.ok is True

    with app_context.db.session() as session:
        rows = list(session.query(ToolReceipt).filter_by(run_id=run_id).all())
        assert any(
            r.tool == "execute_code"
            and r.status == "completed"
            and r.side_effect == "write"
            for r in rows
        )


# --------------------------------------------------------------------------
# 6. End-to-End Agent Work Run: execute_code Tool and Approval
# --------------------------------------------------------------------------

def test_agent_work_mode_executes_code_with_approval(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    """PASS verification: agent calls execute_code, pauses for approval, resumes, and logs receipt."""
    _enable_ai(client)
    monkeypatch.setenv("KIVORA_EXECUTION_BACKEND", "isolated")

    tool_model = ToolModel(
        responses=[
            # Agent calls execute_code
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "execute_code",
                        "args": {
                            "code": "print('Hello from sandboxed agent execution!')",
                            "language": "python",
                        },
                        "id": "call_exec_1",
                    }
                ],
            ),
            # Final message
            AIMessage(content="Code executed successfully in sandbox."),
        ]
    )
    _fake_chat_model(monkeypatch, tool_model)

    conversation = client.post("/api/agent/conversations", json={}).json()
    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json={"content": "Run python code to test sandbox.", "mode": "work"},
    )
    assert started.status_code == 202
    run_id = started.json()["run"]["id"]

    events = _parse_sse(client.get(f"/api/agent/runs/{run_id}/events").text)

    # Interrupted on execute_code for user approval
    assert any(e["type"] == "approval_required" for e in events)

    # User approves execution
    approval = client.post(
        f"/api/agent/runs/{run_id}/approve", json={"decisions": [{"type": "approve"}]}
    )
    assert approval.status_code == 200

    # Resume and finish
    resumed = _parse_sse(client.get(f"/api/agent/runs/{run_id}/events").text)
    assert any(e["type"] in ("tool_finished", "tool_completed") and e.get("tool") == "execute_code" for e in resumed)
    assert any(e["type"] == "message_final" for e in resumed)

    # Check receipts endpoint
    receipts_resp = client.get(f"/api/agent/runs/{run_id}/receipts").json()["receipts"]
    assert any(r["tool"] == "execute_code" and r["status"] == "completed" and r["side_effect"] == "write" for r in receipts_resp)
