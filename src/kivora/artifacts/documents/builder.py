"""Document specification builder from Markdown or Plan structures."""

from __future__ import annotations

import re
from typing import Any

from kivora.artifacts.documents.models import (
    CitationStyle,
    CoverPageStyle,
    DocumentSpec,
    DocumentType,
)
from kivora.artifacts.markdown_blocks import (
    document_from_markdown,
    normalize_blocks,
    plain_text,
)
from kivora.artifacts.types import Plan

_CITATION_IEEE = re.compile(r"\[\d+(?:,\s*\d+)*\]")
_CITATION_APA = re.compile(r"\([A-Z][a-zA-Z\s&]+,\s*(?:19|20)\d{2}[a-z]?\)")
_CITATION_HARVARD = re.compile(r"\([A-Z][a-zA-Z\s&]+ (?:19|20)\d{2}(?::\s*\d+)?\)")
_CITATION_MLA = re.compile(r"\([A-Z][a-zA-Z\s&]+\s+\d+\)")


def detect_document_type(text: str, title: str = "") -> DocumentType:
    """Infer the document type from title and content keywords."""
    combined = f"{title} {text[:1500]}".lower()
    if any(k in combined for k in ("abstract", "methodology", "literature review", "hypotheses", "empirical")):
        return "research_paper"
    if any(k in combined for k in ("assignment", "homework", "problem set", "submission", "coursework")):
        return "assignment"
    if any(k in combined for k in ("architecture", "api reference", "technical specification", "deployment guide")):
        return "technical_doc"
    if any(k in combined for k in ("essay", "thesis statement")):
        return "essay"
    if any(k in combined for k in ("report", "executive summary", "findings", "recommendations")):
        return "report"
    return "general"


def detect_citation_style(text: str) -> CitationStyle:
    """Infer citation style from citations in text."""
    if _CITATION_IEEE.search(text):
        return "ieee"
    if _CITATION_APA.search(text):
        return "apa"
    if _CITATION_HARVARD.search(text):
        return "harvard"
    if _CITATION_MLA.search(text):
        return "mla"
    return "none"


def spec_from_markdown(
    text: str,
    *,
    title: str = "",
    doc_type: DocumentType | None = None,
    citation_style: CitationStyle | None = None,
    author: str = "",
    institution: str = "",
    department: str = "",
    course: str = "",
    date: str = "",
    metadata: dict[str, Any] | None = None,
) -> DocumentSpec:
    """Parse Markdown into a validated DocumentSpec."""
    doc_title, blocks = document_from_markdown(text)
    final_title = plain_text(title.strip() or doc_title or "Untitled Document")

    # Clean leading title block if repeated
    if blocks and blocks[0].type == "heading" and plain_text(blocks[0].text).lower() == final_title.lower():
        blocks = blocks[1:]

    blocks = normalize_blocks(blocks)

    # Word count estimation
    total_words = sum(len(plain_text(b.text).split()) for b in blocks if b.text)
    for b in blocks:
        if b.type == "list":
            total_words += sum(len(plain_text(item).split()) for item in b.items)
        elif b.type == "table":
            total_words += sum(len(plain_text(cell).split()) for row in b.rows for cell in row)

    inferred_type = doc_type or detect_document_type(text, final_title)
    inferred_citations = citation_style or detect_citation_style(text)

    # Determine TOC necessity: reports or papers > 600 words with multiple headings
    h1_count = sum(1 for b in blocks if b.type == "heading" and b.level == 1)
    needs_toc = total_words >= 600 and h1_count >= 3 and inferred_type not in ("assignment", "essay")

    # Cover page style
    if inferred_type in ("report", "technical_doc"):
        cover_style: CoverPageStyle = "executive" if total_words >= 500 else "none"
    elif inferred_type in ("research_paper",):
        cover_style = "academic" if total_words >= 600 else "none"
    elif inferred_type == "assignment":
        cover_style = "academic" if (institution or course or total_words >= 1000) else "none"
    else:
        cover_style = "none" if total_words < 500 else "minimal"

    # Extract subtitle if first paragraph is short and italics/bold
    subtitle = ""
    if blocks and blocks[0].type == "paragraph" and len(blocks[0].text) < 160:
        raw_text = blocks[0].text.strip()
        if raw_text.startswith("*") and raw_text.endswith("*"):
            subtitle = plain_text(raw_text)
            blocks = blocks[1:]

    return DocumentSpec(
        title=final_title,
        subtitle=subtitle,
        doc_type=inferred_type,
        citation_style=inferred_citations,
        cover_style=cover_style,
        include_toc=needs_toc,
        author=author,
        institution=institution,
        department=department,
        course=course,
        date=date,
        target_words=total_words,
        metadata=metadata or {},
        blocks=blocks,
    )


def spec_from_plan(plan: Plan) -> DocumentSpec:
    """Convert an existing Plan object into a DocumentSpec."""
    # Check meta for title page details
    meta = plan.meta or {}
    title_details = meta.get("report_title_page") or {}

    author = str(title_details.get("student_name") or meta.get("author") or "")
    institution = str(title_details.get("institution") or meta.get("institution") or "")
    department = str(title_details.get("department") or meta.get("department") or "")
    course = str(title_details.get("course") or meta.get("course") or "")
    date = str(title_details.get("submission_date") or meta.get("date") or "")

    group_members_raw = title_details.get("group_members", "")
    group_members = [
        m.strip()
        for m in str(group_members_raw).splitlines()
        if m.strip()
    ] if group_members_raw else []

    full_text = " ".join(b.text for b in plan.blocks if b.text)
    total_words = sum(len(plain_text(b.text).split()) for b in plan.blocks if b.text)

    inferred_type = detect_document_type(full_text, plan.title)
    inferred_citations = detect_citation_style(full_text)

    h1_count = sum(1 for b in plan.blocks if b.type == "heading" and b.level == 1)
    needs_toc = total_words >= 600 and h1_count >= 3

    cover_style: CoverPageStyle = (
        "academic"
        if (institution or course or title_details.get("enabled"))
        else ("executive" if inferred_type in ("report", "technical_doc") and total_words >= 500 else "none")
    )

    return DocumentSpec(
        title=plan.title or "Untitled Document",
        subtitle=str(title_details.get("subtitle") or ""),
        doc_type=inferred_type,
        citation_style=inferred_citations,
        cover_style=cover_style,
        include_toc=needs_toc,
        author=author,
        institution=institution,
        department=department,
        course=course,
        date=date,
        group_members=group_members,
        target_words=total_words,
        metadata=meta,
        blocks=normalize_blocks(plan.blocks),
    )
