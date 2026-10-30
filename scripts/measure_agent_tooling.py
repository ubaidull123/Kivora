#!/usr/bin/env python3
"""Measure the Work-mode tool menu with selection on and off.

The prompt cost of tool definitions is paid on every model call, so this
reports the bound tool count and the size of the name + description + JSON
schema block for representative student requests.

Usage:
    uv run python scripts/measure_agent_tooling.py
"""

from __future__ import annotations

import contextlib
import json
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

repo_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo_root / "src"))

from kivora.agent.guard import ToolLoopGuard  # noqa: E402
from kivora.agent.tool_registry import ToolRegistry  # noqa: E402
from kivora.agent.tool_selection import select_tools  # noqa: E402
from kivora.core.context import AppContext  # noqa: E402

SAMPLES = [
    ("question", "What does scaled dot-product attention actually do?"),
    ("report", "Create a DOCX report on my lab results"),
    ("quiz", "Make 10 flashcards and a quiz from lecture 7"),
    ("data", "Analyse this CSV and plot RMSE by epoch"),
    ("plan", "Break my revision into a study plan"),
    ("note edit", "Rewrite my notes on eigenvalues"),
]


def schema_chars(tool: Any) -> int:
    """Roughly what the model is charged for this tool definition."""
    parts = [getattr(tool, "name", ""), getattr(tool, "description", "")]
    args = getattr(tool, "args_schema", None)
    if args is not None:
        with contextlib.suppress(Exception):
            # Measurement must never fail a run because a schema is exotic.
            parts.append(json.dumps(args.model_json_schema(), ensure_ascii=False))
    return len("\n".join(parts))


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="kivora-measure-") as temp_dir:
        context = AppContext.create(data_dir=Path(temp_dir))
        try:
            registry = ToolRegistry(
                context,
                guard=ToolLoopGuard(max_calls=8),
                model_name="gpt-4.1-mini",
                run_id="measure",
                conversation_id="measure",
            )
            tools = registry.build_tools()
        finally:
            context.close()

    available = frozenset(getattr(item, "name", "") for item in tools)
    total = sum(schema_chars(item) for item in tools)

    print(f"Registry tools: {len(tools)} | all schemas ≈ {total:,} chars "
          f"(≈{total // 4:,} tokens)\n")
    print(f"{'Request':<10} | {'Profile':<26} | {'Tools':>5} | {'Chars':>7} | {'Saved':>7}")
    print("-" * 72)

    os.environ["KIVORA_AGENT_TOOL_SELECTION"] = "1"
    saved_total = 0
    for label, text in SAMPLES:
        selection = select_tools(text, available=available)
        chosen = [item for item in tools if getattr(item, "name", "") in selection.names]
        chars = sum(schema_chars(item) for item in chosen)
        saved = total - chars
        saved_total += saved
        print(
            f"{label:<10} | {selection.profile:<26} | {len(chosen):>5} | "
            f"{chars:>7,} | {saved:>6,}"
        )

    print("-" * 72)
    print(f"Average schema reduction: {saved_total // len(SAMPLES):,} chars per request")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
