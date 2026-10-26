#!/usr/bin/env python3
"""Automated benchmark runner for Kivora (Spec §13, §14).

Executes the 15 specification benchmarks and produces a verifiable summary report.
Usage:
    python scripts/run_benchmarks.py
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

# Add src to pythonpath
repo_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo_root / "src"))

from kivora.agent.evaluation.harness import EvaluationHarness  # noqa: E402
from kivora.core.context import AppContext  # noqa: E402


def main() -> int:
    print("=" * 80)
    print(" KIVORA REBUILD EVALUATION HARNESS — 15 BENCHMARKS (SPEC §13)")
    print("=" * 80)

    # Use a temporary clean context for isolation
    with tempfile.TemporaryDirectory(prefix="kivora-bench-") as temp_dir:
        context = AppContext.create(data_dir=Path(temp_dir))
        try:
            harness = EvaluationHarness(context)
            report = harness.run_all()
        finally:
            context.close()

    # Print summary table
    print(f"\nTimestamp: {report.timestamp}")
    print(f"Total Scenarios: {report.total_scenarios} | Passed: {report.passed} | Failed: {report.failed}")
    print(f"Pass Rate: {report.pass_rate}% | Total Duration: {report.total_duration_ms} ms\n")

    print(f"{'#':<3} | {'Scenario':<38} | {'Status':<6} | {'Duration (ms)':<13} | {'Tool Calls'}")
    print("-" * 80)

    for i, sc in enumerate(report.scenarios, 1):
        tools_str = ", ".join(sc.tool_calls) if sc.tool_calls else "-"
        status_colored = f"\033[92m{sc.status}\033[0m" if sc.status == "PASS" else f"\033[91m{sc.status}\033[0m"
        print(f"{i:<3} | {sc.name:<38} | {status_colored:<15} | {sc.duration_ms:<13} | {tools_str}")

    print("-" * 80)

    # Platform matrix
    pm = report.platform_matrix
    print("\nPlatform Capability Matrix:")
    print(f"  Backend: {pm.get('backend')}")
    print(f"  Isolation: {pm.get('isolation_level')}")
    print(f"  Supported: {pm.get('supported')}")
    print(f"  Features: {', '.join(pm.get('features', []))}")
    if pm.get("unavailable_reason"):
        print(f"  Notice: {pm.get('unavailable_reason')}")

    # Write output to docs/agent/benchmark-results.json
    out_path = repo_root / "docs" / "agent" / "benchmark-results.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report.to_dict(), indent=2), encoding="utf-8")
    print(f"\nWrote full benchmark results to: {out_path.relative_to(repo_root)}")

    return 0 if report.failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
