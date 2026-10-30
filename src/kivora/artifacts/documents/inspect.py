"""Deterministic quality inspection for Word documents."""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from typing import Any

from docx import Document

_PLACEHOLDER_PATTERN = re.compile(
    r"\[(?:Your Name|Insert|Author|Date|Company|Topic|Title|Student Name|TODO|TBD|X)\]|"
    r"<(?:insert|your|placeholder)[^>]*>|\bTODO\b|\bTBD\b",
    re.IGNORECASE,
)

_PRESENTATION_ARTEFACTS = re.compile(
    r"\b(questions?\s*(?:&|and)\s*answers?|q\s*&\s*a|thank\s*you(?:\s*for\s*listening)?|"
    r"questions?\s*(?:&|and)\s*discussion)\b",
    re.IGNORECASE,
)


@dataclass
class DocumentFinding:
    severity: str  # "error", "warning", "info"
    code: str
    message: str
    location: str = ""


@dataclass
class DocumentInspectionResult:
    ok: bool
    word_count: int
    paragraph_count: int
    heading_count: int
    table_count: int
    section_titles: list[str] = field(default_factory=list)
    findings: list[DocumentFinding] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)

    @property
    def errors(self) -> list[str]:
        return [f.message for f in self.findings if f.severity == "error"]

    @property
    def warnings(self) -> list[str]:
        return [f.message for f in self.findings if f.severity == "warning"]


def inspect_document(data: bytes, *, target_words: int | None = None, doc_type: str = "general") -> DocumentInspectionResult:
    """Perform deterministic geometric and content QA on a DOCX byte buffer."""
    findings: list[DocumentFinding] = []

    try:
        doc = Document(io.BytesIO(data))
    except Exception as exc:
        return DocumentInspectionResult(
            ok=False,
            word_count=0,
            paragraph_count=0,
            heading_count=0,
            table_count=0,
            findings=[
                DocumentFinding(severity="error", code="unreadable_docx", message=f"DOCX failed to parse: {exc}")
            ],
        )

    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    headings: list[str] = []
    body_texts: list[str] = []

    for p in doc.paragraphs:
        txt = p.text.strip()
        if not txt:
            continue
        style = p.style
        style_name = style.name if style is not None and style.name else ""
        if style_name.startswith("Heading"):
            headings.append(txt)
        else:
            body_texts.append(txt)

    # Word count across paragraphs and tables
    words_in_paras = sum(len(txt.split()) for txt in paragraphs)
    words_in_tables = 0
    for tbl in doc.tables:
        for row in tbl.rows:
            for cell in row.cells:
                words_in_tables += len(cell.text.strip().split())

    total_words = words_in_paras + words_in_tables

    if not paragraphs and not doc.tables:
        findings.append(
            DocumentFinding(severity="error", code="empty_document", message="The document has no text or table content.")
        )

    # Check for presentation artefacts
    for idx, h in enumerate(headings):
        if _PRESENTATION_ARTEFACTS.search(h):
            findings.append(
                DocumentFinding(
                    severity="error",
                    code="presentation_artefact",
                    message=f"Presentation slide artifact found in document heading: '{h}'",
                    location=f"Heading {idx + 1}",
                )
            )

    # Check for placeholders
    placeholder_hits: list[str] = []
    for txt in paragraphs:
        matches = _PLACEHOLDER_PATTERN.findall(txt)
        if matches:
            placeholder_hits.extend(matches)

    if placeholder_hits:
        unique_hits = list(set(placeholder_hits))[:5]
        findings.append(
            DocumentFinding(
                severity="error",
                code="unresolved_placeholder",
                message=f"Found unresolved placeholders in document: {', '.join(unique_hits)}",
            )
        )

    # Check for duplicate paragraphs (>= 15 words)
    seen_paras: set[str] = set()
    duplicates: list[str] = []
    for txt in body_texts:
        if len(txt.split()) >= 15:
            norm = " ".join(txt.lower().split())
            if norm in seen_paras:
                duplicates.append(txt[:60] + "...")
            else:
                seen_paras.add(norm)

    if duplicates:
        findings.append(
            DocumentFinding(
                severity="warning",
                code="duplicate_paragraphs",
                message=f"Found {len(duplicates)} repeated paragraph(s): {duplicates[0]}",
            )
        )

    # Check target words compliance
    if target_words and target_words > 0 and total_words < target_words * 0.70:
        findings.append(
            DocumentFinding(
                severity="warning",
                code="word_count_shortage",
                message=f"Document length ({total_words} words) is below 70% of requested target ({target_words} words).",
            )
        )

    # Check table integrity
    for tbl_idx, tbl in enumerate(doc.tables):
        if len(tbl.rows) == 0 or len(tbl.columns) == 0:
            findings.append(
                DocumentFinding(
                    severity="error",
                    code="broken_table",
                    message=f"Table {tbl_idx + 1} has zero rows or columns.",
                )
            )

    # Section-specific checks for research papers and academic reports
    if doc_type in ("research_paper", "report"):
        headings_lower = [h.lower() for h in headings]
        has_intro = any("introduction" in h or "background" in h or "abstract" in h for h in headings_lower)
        has_conclusion = any("conclusion" in h or "summary" in h or "recommendations" in h for h in headings_lower)
        if not has_intro and len(headings) >= 3:
            findings.append(
                DocumentFinding(
                    severity="warning",
                    code="missing_introduction",
                    message="Formal report is missing an Introduction or Background section.",
                )
            )
        if not has_conclusion and len(headings) >= 3:
            findings.append(
                DocumentFinding(
                    severity="warning",
                    code="missing_conclusion",
                    message="Formal report is missing a Conclusion section.",
                )
            )

    errors = [f for f in findings if f.severity == "error"]

    return DocumentInspectionResult(
        ok=len(errors) == 0,
        word_count=total_words,
        paragraph_count=len(paragraphs),
        heading_count=len(headings),
        table_count=len(doc.tables),
        section_titles=headings,
        findings=findings,
        metrics={
            "word_count": total_words,
            "paragraphs": len(paragraphs),
            "headings": len(headings),
            "tables": len(doc.tables),
        },
    )
