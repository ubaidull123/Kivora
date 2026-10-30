"""End-to-end document build and inspection pipeline with bounded repair."""

from __future__ import annotations

import re
from dataclasses import dataclass

from kivora.artifacts.documents.inspect import DocumentInspectionResult, inspect_document
from kivora.artifacts.documents.models import DocumentSpec
from kivora.artifacts.documents.render import render_document
from kivora.artifacts.types import Block

_PLACEHOLDER_REPAIR = re.compile(
    r"\[(?:Your Name|Author|Student Name)\]", re.IGNORECASE
)
_GENERIC_PLACEHOLDER_REPAIR = re.compile(
    r"\[(?:Insert|Company|Topic|Title|TODO|TBD|X)\]|<(?:insert|your|placeholder)[^>]*>",
    re.IGNORECASE,
)
_PRESENTATION_HEADINGS = re.compile(
    r"\b(questions?\s*(?:&|and)\s*answers?|q\s*&\s*a|thank\s*you(?:\s*for\s*listening)?|"
    r"questions?\s*(?:&|and)\s*discussion)\b",
    re.IGNORECASE,
)


@dataclass
class DocumentBuildResult:
    data: bytes
    inspection: DocumentInspectionResult
    spec: DocumentSpec
    repaired: bool = False


def sanitize_block_text(text: str, author_fallback: str = "") -> str:
    """Strip template placeholders from text."""
    if not text:
        return ""
    # Replace author placeholders with author name or generic student
    t = _PLACEHOLDER_REPAIR.sub(author_fallback or "Student", text)
    # Remove generic TODO / TBD markers cleanly
    t = _GENERIC_PLACEHOLDER_REPAIR.sub("", t)
    return t.strip()


def repair_spec(spec: DocumentSpec) -> tuple[DocumentSpec, bool]:
    """Perform deterministic bounded repair on DocumentSpec before or after inspection."""
    repaired = False
    new_blocks: list[Block] = []

    for block in spec.blocks:
        # Strip presentation artefacts from headings in academic / report documents
        if (
            block.type == "heading"
            and spec.doc_type in ("report", "research_paper", "assignment", "technical_doc")
            and _PRESENTATION_HEADINGS.search(block.text)
        ):
            repaired = True
            continue  # drop presentation ending slide heading

        cleaned_text = sanitize_block_text(block.text, spec.author)
        if cleaned_text != block.text:
            repaired = True
            block = block.model_copy(update={"text": cleaned_text})

        if block.type == "list" and block.items:
            new_items = []
            for it in block.items:
                cl_it = sanitize_block_text(it, spec.author)
                if cl_it != it:
                    repaired = True
                if cl_it:
                    new_items.append(cl_it)
            block = block.model_copy(update={"items": new_items})

        new_blocks.append(block)

    if repaired:
        return spec.model_copy(update={"blocks": new_blocks}), True
    return spec, False


def build_document(spec: DocumentSpec) -> DocumentBuildResult:
    """Build, inspect, and deterministically repair a Word document."""
    # Pass 1: Pre-repair spec
    active_spec, repaired_initial = repair_spec(spec)

    # Initial Render
    data = render_document(active_spec)
    inspection = inspect_document(data, target_words=active_spec.target_words, doc_type=active_spec.doc_type)

    if inspection.ok:
        return DocumentBuildResult(data=data, inspection=inspection, spec=active_spec, repaired=repaired_initial)

    # If errors remain, attempt one second-stage bounded repair pass
    fixed_spec, was_repaired = repair_spec(active_spec)
    if was_repaired:
        new_data = render_document(fixed_spec)
        new_inspection = inspect_document(new_data, target_words=fixed_spec.target_words, doc_type=fixed_spec.doc_type)
        return DocumentBuildResult(data=new_data, inspection=new_inspection, spec=fixed_spec, repaired=True)

    return DocumentBuildResult(data=data, inspection=inspection, spec=active_spec, repaired=repaired_initial)
