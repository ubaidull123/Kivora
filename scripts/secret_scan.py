#!/usr/bin/env python3
"""Fail when a likely real secret is tracked in the repository.

The scan is intentionally conservative: it looks for provider key shapes and
private-key headers in tracked source files, and ignores the test/docs fixtures
that intentionally contain dummy values.
"""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

PATTERNS = [
    re.compile(r"\bsk-(?:or-v1-|proj-)?[A-Za-z0-9_-]{20,}"),
    re.compile(r"\bgsk_[A-Za-z0-9]{20,}"),
    re.compile(r"\bghp_[A-Za-z0-9]{20,}"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"(?:OPENAI|OPENROUTER|ANTHROPIC|GROQ|TOGETHER)_API_KEY\s*=\s*[^\s\"']{12,}"),
]
SKIP_PREFIXES = (
    "tests/",
    "docs/",
    "cogstone-planning-pack/",
    "web/node_modules/",
    "node_modules/",
    ".git/",
    "dist/",
    "build/",
    ".venv/",
)
SKIP_SUFFIXES = {
    ".png",
    ".jpg",
    ".jpeg",
    ".gif",
    ".webp",
    ".ico",
    ".pdf",
    ".docx",
    ".pptx",
    ".xlsx",
    ".zip",
    ".ttf",
    ".woff",
    ".woff2",
    ".db",
    ".sqlite",
}
ALLOW = (
    "[REDACTED",
    "example",
    "dummy",
    "redacted",
    "sk-…",
    "sk-...",
    "test-key",
    "not-needed",
)


def tracked_files() -> list[Path]:
    try:
        output = subprocess.check_output(
            ["git", "ls-files"], text=True, stderr=subprocess.DEVNULL
        )
        return [Path(line) for line in output.splitlines() if line]
    except (OSError, subprocess.CalledProcessError):
        return [
            path
            for path in Path(".").rglob("*")
            if path.is_file() and ".git" not in path.parts
        ]


def scan() -> list[str]:
    findings: list[str] = []
    for path in tracked_files():
        posix = path.as_posix()
        if posix.startswith(SKIP_PREFIXES) or path.suffix.lower() in SKIP_SUFFIXES:
            continue
        try:
            text = path.read_text("utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        for line_number, line in enumerate(text.splitlines(), start=1):
            if any(marker in line for marker in ALLOW):
                continue
            for pattern in PATTERNS:
                match = pattern.search(line)
                if match:
                    findings.append(f"{path}:{line_number}: possible secret")
                    break
    return findings


def main() -> int:
    findings = scan()
    if findings:
        print("Secret scan failed:")
        for finding in findings:
            print(f"  {finding}")
        return 1
    print("Secret scan passed: no tracked provider keys or private keys found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
