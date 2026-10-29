#!/usr/bin/env python3
"""Estimate what a user's own API key actually pays for.

Counts the bytes that leave the app on a typical Ask question and on a Work
run with a few tool rounds. Tokens are estimated at 4 characters per token,
which is close for English text and conservative for code.

Usage:
    uv run python scripts/estimate_agent_cost.py
"""

from __future__ import annotations

import contextlib
import sys
import tempfile
from pathlib import Path

repo_root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(repo_root / "src"))

from kivora.agent.guard import ToolLoopGuard  # noqa: E402
from kivora.agent.prompts import work_system_prompt  # noqa: E402
from kivora.agent.tool_registry import ToolRegistry  # noqa: E402
from kivora.agent.tool_selection import select_tools  # noqa: E402
from kivora.core.context import AppContext  # noqa: E402
from kivora.services.chat import (  # noqa: E402
    MAX_CONTEXT_CHARS,
    MAX_HISTORY_CHARS,
    MAX_HISTORY_MESSAGES,
)

CHARS_PER_TOKEN = 4


def tokens(chars: int) -> int:
    return round(chars / CHARS_PER_TOKEN)


def schema_chars(tools: list[object]) -> int:
    import json

    total = 0
    for item in tools:
        parts = [getattr(item, "name", ""), getattr(item, "description", "")]
        args = getattr(item, "args_schema", None)
        if args is not None:
            with contextlib.suppress(Exception):
                parts.append(json.dumps(args.model_json_schema(), ensure_ascii=False))
        total += len("\n".join(parts))
    return total


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="kivora-cost-") as temp_dir:
        context = AppContext.create(data_dir=Path(temp_dir))
        try:
            registry = ToolRegistry(
                context,
                guard=ToolLoopGuard(max_calls=8),
                model_name="gpt-4.1-mini",
                run_id="cost",
                conversation_id="cost",
            )
            tools = registry.build_tools()
        finally:
            context.close()

    ask_prompt = 1_100  # Ask system prompt with an empty context
    work_prompt = len(
        work_system_prompt(
            context_type=None,
            context_id=None,
            context_label=None,
            context_text="",
            history_text="",
        )
    )
    all_tools = schema_chars(tools)

    def selected_for(text: str) -> int:
        names = select_tools(text, available=frozenset(t.name for t in tools)).names
        return schema_chars([t for t in tools if t.name in names])

    print("Prompt budgets in the current code")
    print("-" * 58)
    print(f"Ask system prompt          ≈ {ask_prompt:>6,} chars")
    print(f"Work system prompt         ≈ {work_prompt:>6,} chars")
    print(f"Tools (all 34)             ≈ {all_tools:>6,} chars")
    print(f"Tools (question, scoped)   ≈ {selected_for('What is attention?'):>6,} chars")
    print(f"Tools (report, scoped)     ≈ {selected_for('Create a DOCX report'):>6,} chars")
    print(f"Context ceiling            = {MAX_CONTEXT_CHARS:>6,} chars")
    print(f"History ceiling            = {MAX_HISTORY_CHARS:>6,} chars "
          f"(last {MAX_HISTORY_MESSAGES} messages)")
    print()

    # A Work run re-sends the whole transcript on every model turn.
    scoped = selected_for("Create a DOCX report")
    context_chars = 4_000  # a typical selected note or assignment
    history_chars = 2_000
    question_chars = 150
    fixed = work_prompt + context_chars + history_chars + question_chars

    print("Work run: what each tool round costs (input tokens, per call)")
    print("-" * 58)
    print(f"{'round':>5} | {'all tools':>10} | {'scoped':>10} | {'saved':>8}")
    total_all = total_scoped = 0
    for round_index in range(1, 9):
        # Each completed tool round appends a call and its result.
        growth = (round_index - 1) * 900
        all_tokens = tokens(fixed + all_tools + growth)
        scoped_tokens = tokens(fixed + scoped + growth)
        total_all += all_tokens
        total_scoped += scoped_tokens
        print(f"{round_index:>5} | {all_tokens:>10,} | {scoped_tokens:>10,} | "
              f"{all_tokens - scoped_tokens:>8,}")
    print("-" * 58)
    print(f"8-round total: {total_all:,} vs {total_scoped:,} input tokens "
          f"({round(100 * (total_all - total_scoped) / total_all)}% less)")
    print()
    print("One Ask question")
    print("-" * 58)
    ask_tokens = tokens(ask_prompt + context_chars + history_chars + question_chars)
    print(f"input ≈ {ask_tokens:,} tokens, output ≈ 250-600 tokens")
    print()
    print("Cost = tokens / 1,000,000 × the provider's per-million price.")
    print("Example at $0.15 per million input tokens: an 8-round Work run")
    print(f"is ${total_scoped / 1_000_000 * 0.15:.5f} scoped vs "
          f"${total_all / 1_000_000 * 0.15:.5f} before.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
