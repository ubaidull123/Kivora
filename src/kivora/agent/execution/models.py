"""Execution runner models (Spec §8, §12 Gate 4)."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ExecutionRequest:
    code: str
    language: str = "python"
    timeout_seconds: float = 30.0
    max_output_chars: int = 40_000
    network_enabled: bool = False
    mounts: dict[str, str] = field(default_factory=dict)  # guest_path -> host_path
    working_dir: str = "/scratch"
    env: dict[str, str] = field(default_factory=dict)


@dataclass
class ExecutionResult:
    execution_id: str
    status: str  # "completed", "failed", "timeout", "cancelled", "unavailable", "denied"
    exit_code: int | None
    stdout: str
    stderr: str
    duration_ms: int
    output_truncated: bool
    backend: str
    error_message: str | None = None
    evidence: dict[str, Any] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return self.status == "completed" and (self.exit_code == 0 or self.exit_code is None)
