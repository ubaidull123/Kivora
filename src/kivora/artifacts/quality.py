"""Content-quality checks that go beyond "the file opens".

Adapters already prove a file is structurally valid. These checks look at the
plan for the problems users actually notice: placeholder text, empty sections,
leftover Markdown markers, and ragged tables. They return warnings that are
stored with the artifact; they never block creation.
"""

from __future__ import annotations

import re

from kivora.artifacts.markdown_blocks import DOCUMENT_FORMATS, plain_text
from kivora.artifacts.types import Plan

PLACEHOLDER_PHRASES = (
    "add course-specific details",
    "review the generated content",
    "generated locally by kivora on",
    "lorem ipsum",
    "[insert",
    "todo:",
    "your text here",
)
_LEFTOVER_MARKUP = re.compile(r"(\*\*\S|\S\*\*|^#{1,6}\s|`{3})", re.MULTILINE)
THIN_WORD_COUNT = 80
THIN_BLOCK_COUNT = 3


def document_text(plan: Plan) -> str:
    parts: list[str] = []
    for block in plan.blocks:
        parts.append(block.text)
        parts.extend(block.items)
        for row in block.rows:
            parts.extend(row)
    return "\n".join(part for part in parts if part)


def word_count(plan: Plan) -> int:
    return len(plain_text(document_text(plan)).split())


def is_thin_document(plan: Plan) -> bool:
    """True for a document format whose body is too small to be a real file."""
    if plan.format not in DOCUMENT_FORMATS:
        return False
    return len(plan.blocks) < THIN_BLOCK_COUNT or word_count(plan) < THIN_WORD_COUNT


def plan_warnings(plan: Plan) -> list[str]:
    warnings: list[str] = []
    text = document_text(plan).lower()
    if any(phrase in text for phrase in PLACEHOLDER_PHRASES):
        warnings.append("The content contains placeholder text.")

    if plan.format in DOCUMENT_FORMATS:
        if is_thin_document(plan):
            warnings.append("The document is very short.")
        blocks = plan.blocks
        for index, block in enumerate(blocks):
            if block.type != "heading":
                continue
            following = blocks[index + 1] if index + 1 < len(blocks) else None
            if following is None or following.type == "heading":
                warnings.append(f"The section “{plain_text(block.text)[:60]}” has no content.")
        # Valid inline Markdown is rendered, so only markers that survive
        # inline parsing (unbalanced ones, stray headings, fences) count.
        if any(
            _LEFTOVER_MARKUP.search(plain_text(block.text))
            for block in blocks
            if block.type == "paragraph"
        ):
            warnings.append("Some text still contains Markdown markers.")
        for block in blocks:
            if block.type == "table" and len({len(row) for row in block.rows}) > 1:
                warnings.append("A table has rows with different column counts.")
                break
    return warnings[:10]
