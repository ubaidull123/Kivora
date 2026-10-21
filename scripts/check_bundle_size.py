#!/usr/bin/env python3
"""Enforce the main JavaScript bundle budget (250 kB gzipped)."""

from __future__ import annotations

import gzip
import sys
from pathlib import Path

BUDGET_BYTES = 250 * 1024


def main() -> int:
    dist = Path(__file__).resolve().parents[1] / "web" / "dist" / "assets"
    if not dist.is_dir():
        print("Bundle check skipped: web/dist/assets is missing.")
        return 0
    entries = sorted(dist.glob("index-*.js"))
    if not entries:
        print("Bundle check failed: no main index-*.js bundle found.")
        return 1
    main = max(entries, key=lambda path: path.stat().st_size)
    gzipped = len(gzip.compress(main.read_bytes(), compresslevel=9))
    status = "ok" if gzipped <= BUDGET_BYTES else "OVER BUDGET"
    print(
        f"Main bundle: {main.name} "
        f"({gzipped / 1024:.1f} kB gzipped, budget "
        f"{BUDGET_BYTES / 1024:.0f} kB) — {status}"
    )
    return 0 if gzipped <= BUDGET_BYTES else 1


if __name__ == "__main__":
    sys.exit(main())
