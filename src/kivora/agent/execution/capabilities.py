"""Sandbox capability detection (Spec §8, §12 Gate 4).

Detects whether the host system provides strong execution isolation (Docker,
Podman, or container runtime). When strong isolation is unavailable, execution
is disabled with an actionable reason rather than falling back to unisolated host execution.
"""

from __future__ import annotations

import os
import shutil
import sys
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class SandboxCapabilities:
    supported: bool
    backend: str
    isolation_level: str  # "strong", "degraded", "unavailable"
    features: tuple[str, ...]
    unavailable_reason: str | None = None

    def to_dict(self) -> dict:
        data = asdict(self)
        data["features"] = list(self.features)
        return data


def detect_capabilities(force_backend: str | None = None) -> SandboxCapabilities:
    """Detect available sandbox isolation capabilities on the current host.

    Allows overriding via force_backend or the KIVORA_EXECUTION_BACKEND environment
    variable for testing isolated runner behavior.
    """
    configured = force_backend or os.environ.get("KIVORA_EXECUTION_BACKEND")
    if configured:
        backend_name = configured.lower()
        if backend_name in ("isolated", "process", "test"):
            return SandboxCapabilities(
                supported=True,
                backend=backend_name,
                isolation_level="degraded",
                features=(
                    "file_mount",
                    "cancellation",
                    "hard_limits",
                    "env_scrubbing",
                ),
                unavailable_reason=None,
            )
        if backend_name in ("docker", "podman", "container"):
            return SandboxCapabilities(
                supported=True,
                backend=backend_name,
                isolation_level="strong",
                features=(
                    "file_mount",
                    "cancellation",
                    "hard_limits",
                    "network_isolation",
                    "env_scrubbing",
                ),
                unavailable_reason=None,
            )
        if backend_name in ("unavailable", "disabled", "none"):
            return SandboxCapabilities(
                supported=False,
                backend="unavailable",
                isolation_level="unavailable",
                features=(),
                unavailable_reason="Code execution is explicitly disabled by configuration.",
            )

    # Auto-detect container engines
    docker_bin = shutil.which("docker")
    if docker_bin:
        return SandboxCapabilities(
            supported=True,
            backend="docker",
            isolation_level="strong",
            features=(
                "file_mount",
                "cancellation",
                "hard_limits",
                "network_isolation",
                "env_scrubbing",
            ),
            unavailable_reason=None,
        )

    podman_bin = shutil.which("podman")
    if podman_bin:
        return SandboxCapabilities(
            supported=True,
            backend="podman",
            isolation_level="strong",
            features=(
                "file_mount",
                "cancellation",
                "hard_limits",
                "network_isolation",
                "env_scrubbing",
            ),
            unavailable_reason=None,
        )

    # Neither container runtime is installed on the host
    return SandboxCapabilities(
        supported=False,
        backend="unavailable",
        isolation_level="unavailable",
        features=(),
        unavailable_reason=(
            f"Strong execution sandbox is unavailable on {sys.platform}. "
            "Docker or Podman container runtime is required to execute code safely. "
            "Host subprocess/eval execution is refused to prevent compromise."
        ),
    )
