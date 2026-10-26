from __future__ import annotations

from typing import Any

from kivora.artifacts.types import Block, Plan


def blocks_to_markdown(plan: Plan) -> str:
    lines: list[str] = [f"# {plan.title}", ""]
    for block in plan.blocks:
        lines.extend(_block_to_markdown(block))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _block_to_markdown(block: Block) -> list[str]:
    if block.type == "heading":
        level = max(2, min(block.level + 1, 6))
        return [f"{'#' * level} {block.text}"]
    if block.type == "paragraph":
        return [block.text]
    if block.type == "list":
        marker = "1." if block.ordered else "-"
        depths = block.depths if len(block.depths) == len(block.items) else []
        return [
            f"{'    ' * (depths[index] if depths else 0)}{marker} {item}"
            for index, item in enumerate(block.items)
        ]
    if block.type == "code":
        language = block.language or ""
        return [f"```{language}", block.text, "```"]
    if block.type == "table":
        return _table_to_markdown(block.rows)
    if block.type == "callout":
        return [f"> **{block.tone.title()}:** {block.text}"]
    if block.type == "mermaid":
        return ["```mermaid", block.source, "```"]
    if block.type == "page_break":
        return ["---"]
    return []


def _table_to_markdown(rows: list[list[str]]) -> list[str]:
    if not rows:
        return []
    width = max(len(row) for row in rows)
    normalized = [list(row) + [""] * (width - len(row)) for row in rows]
    header = normalized[0]
    body = normalized[1:]
    lines = [
        "| " + " | ".join(_escape_cell(cell) for cell in header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    lines.extend(
        "| " + " | ".join(_escape_cell(cell) for cell in row) + " |" for row in body
    )
    return lines


def _escape_cell(value: str) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def table_data(plan: Plan) -> tuple[list[str], list[list[str]]]:
    """Return the first table in the plan, or the meta fallback."""
    for block in plan.blocks:
        if block.type == "table" and block.rows:
            header = [str(cell) for cell in block.rows[0]]
            rows = [[str(cell) for cell in row] for row in block.rows[1:]]
            return header, rows

    headers = plan.meta.get("headers")
    rows = plan.meta.get("rows")
    if isinstance(headers, list) and isinstance(rows, list):
        clean_headers = [str(cell) for cell in headers]
        clean_rows = [[str(cell) for cell in row] for row in rows]
        return clean_headers, clean_rows

    return ["Item", "Value"], [["Sample", ""]]


def plan_to_json_payload(plan: Plan) -> dict[str, Any]:
    if plan.meta:
        payload = dict(plan.meta)
        payload.setdefault("title", plan.title)
        payload.setdefault("format", plan.format)
        if plan.blocks:
            payload.setdefault(
                "blocks", [block.model_dump(exclude_defaults=True) for block in plan.blocks]
            )
        return payload

    return {
        "title": plan.title,
        "format": plan.format,
        "blocks": [block.model_dump(exclude_defaults=True) for block in plan.blocks],
    }
