"""Execution host security and probe detection (Spec §8, §12 Gate 4).

Guarantees:
- Path probes: Rejects attempts to access sensitive host paths (/etc, ~/.ssh, .env, ..).
- Network probes: Denies network sockets/requests when network_enabled=False.
- Secret probes: Rejects queries targeting API keys, secrets, tokens, credentials,
  and scrubs all host secrets from the execution environment.
"""

from __future__ import annotations

import os
import re
from collections.abc import Mapping


class SecurityViolationError(PermissionError):
    """Raised when code or mounts attempt a malicious or unauthorized probe."""
    pass


# Paths that must never be accessed or targeted by code execution
SENSITIVE_PATH_PATTERNS = (
    re.compile(r"""['"][^'"]*?(?:/etc/(?:passwd|shadow|sudoers)|/proc|/sys)[^'"]*?['"]"""),
    re.compile(r"""['"][^'"]*?(?:\.ssh|id_rsa|id_ed25519|\.aws/credentials|\.bashrc|\.zshrc|\.git/config)[^'"]*?['"]"""),
    re.compile(r"""['"][^'"]*?(?:^|[/\\])\.env(?:$|[.'"\s/\\])"""),
)

# Network libraries/calls rejected when network is disabled
NETWORK_PATTERNS = (
    re.compile(r"\bimport\s+socket\b"),
    re.compile(r"\bfrom\s+socket\s+import\b"),
    re.compile(r"\bimport\s+(requests|httpx|aiohttp|urllib\.request|http\.client|ftplib|telnetlib)\b"),
    re.compile(r"\bfrom\s+(requests|httpx|aiohttp|urllib\.request|http\.client|ftplib|telnetlib)\s+import\b"),
    re.compile(r"\b(urllib\.request\.urlopen|socket\.socket|socket\.connect)\b"),
)

# Secret probing keywords
SECRET_PATTERNS = (
    re.compile(r"""(?:os\.environ|environ)\[['"](.*?)(?:KEY|SECRET|TOKEN|AUTH|PASS|CRED).*?['"]\]""", re.IGNORECASE),
    re.compile(r"""(?:os\.environ|environ)\.get\(['"](.*?)(?:KEY|SECRET|TOKEN|AUTH|PASS|CRED).*?['"]""", re.IGNORECASE),
    re.compile(r"""open\(['"](?:.*?\.(?:env|git/config|ssh/id_.*?))['"]\)""", re.IGNORECASE),
)


class SecurityProbeDetector:
    """Detects malicious path, network, or secret probes before execution."""

    @staticmethod
    def inspect(
        code: str,
        *,
        network_enabled: bool = False,
        mounts: Mapping[str, str] | None = None,
    ) -> None:
        # 1. Secret probes first
        for pattern in SECRET_PATTERNS:
            if pattern.search(code):
                raise SecurityViolationError(
                    "Malicious probe denied: probing for host environment secrets or credentials is prohibited."
                )

        # 2. Path probes in code
        for pattern in SENSITIVE_PATH_PATTERNS:
            match = pattern.search(code)
            if match:
                raise SecurityViolationError(
                    f"Malicious probe denied: access to sensitive path '{match.group(0).strip('\"\'')}' is prohibited."
                )

        # Path traversal patterns in code or mounts
        if re.search(r"""['"][^'"]*?\.\.[/\\]""", code):
            raise SecurityViolationError(
                "Malicious probe denied: directory traversal ('..') is prohibited."
            )

        if mounts:
            for guest_path, host_path in mounts.items():
                if ".." in guest_path or ".." in host_path:
                    raise SecurityViolationError(
                        "Malicious mount probe denied: path traversal in mounts."
                    )
                for pattern in SENSITIVE_PATH_PATTERNS:
                    if pattern.search(f"'{host_path}'"):
                        raise SecurityViolationError(
                            f"Malicious mount probe denied: mount targets sensitive path '{host_path}'."
                        )

        # 3. Network probes when network is disabled
        if not network_enabled:
            for pattern in NETWORK_PATTERNS:
                if pattern.search(code):
                    raise SecurityViolationError(
                        "Malicious probe denied: network access is disabled for this execution. "
                        "Socket and HTTP operations are prohibited."
                    )


def sanitize_env(
    custom_env: Mapping[str, str] | None = None,
    *,
    scratch_dir: str | None = None,
) -> dict[str, str]:
    """Return a pristine environment with all host secrets and credentials stripped."""
    safe_keys = {
        "PATH",
        "LANG",
        "LC_ALL",
        "TERM",
        "PYTHONHASHSEED",
    }
    scrubbed = {k: v for k, v in os.environ.items() if k in safe_keys}

    # Ensure HOME points to scratch/sandboxed dir, not host user's home
    if scratch_dir:
        scrubbed["HOME"] = scratch_dir
        scrubbed["TMPDIR"] = scratch_dir
    else:
        scrubbed["HOME"] = "/tmp"
        scrubbed["TMPDIR"] = "/tmp"

    scrubbed["PYTHONUNBUFFERED"] = "1"
    scrubbed["PYTHONDONTWRITEBYTECODE"] = "1"

    # Merge custom env only if keys do not contain secret patterns
    if custom_env:
        for k, v in custom_env.items():
            upper = k.upper()
            if any(term in upper for term in ("KEY", "SECRET", "TOKEN", "AUTH", "PASS", "CRED")):
                continue
            scrubbed[k] = v

    return scrubbed
