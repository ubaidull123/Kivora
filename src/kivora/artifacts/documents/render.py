"""Professional Word document renderer using native OpenXML elements."""

from __future__ import annotations

import io
import re
from typing import Any

from docx import Document
from docx.document import Document as DocxDocument
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from kivora.artifacts.documents.models import DocumentSpec
from kivora.artifacts.documents.styles import (
    CALLOUT_CONFIGS,
    CODE_FONT,
    LINK_COLOR,
    MUTED_COLOR,
    PRIMARY_FONT,
    SHADE_CODE,
    TEXT_COLOR,
    TITLE_COLOR,
    add_page_number_field,
    add_table_of_contents_field,
    apply_callout_border,
    apply_shading,
    setup_document_styles,
    style_table,
)
from kivora.artifacts.markdown_blocks import Run, parse_inline, plain_text
from kivora.artifacts.types import Block

PAGE_WIDTH_INCHES = 6.5
INDENT_STEP = 0.25


def _add_hyperlink(paragraph: Any, run: Run) -> None:
    relationship = paragraph.part.relate_to(run.href, RT.HYPERLINK, is_external=True)
    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), relationship)
    node = OxmlElement("w:r")
    properties = OxmlElement("w:rPr")
    if run.bold:
        properties.append(OxmlElement("w:b"))
    if run.italic:
        properties.append(OxmlElement("w:i"))
    color = OxmlElement("w:color")
    color.set(qn("w:val"), LINK_COLOR)
    properties.append(color)
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    properties.append(underline)
    node.append(properties)
    text = OxmlElement("w:t")
    text.text = run.text
    text.set(qn("xml:space"), "preserve")
    node.append(text)
    hyperlink.append(node)
    paragraph._p.append(hyperlink)


def add_formatted_runs(
    paragraph: Any,
    text: str,
    *,
    bold: bool = False,
    italic: bool = False,
    size: float | None = None,
    color: RGBColor | None = None,
) -> None:
    """Render inline Markdown into styled Word runs with hyperlinks and code."""
    for run in parse_inline(text, bold=bold):
        if run.href:
            _add_hyperlink(paragraph, run)
            continue
        word_run = paragraph.add_run(run.text)
        word_run.bold = (run.bold or bold) or None
        word_run.italic = (run.italic or italic) or None
        if size:
            word_run.font.size = Pt(size)
        if color:
            word_run.font.color.rgb = color
        if run.code:
            word_run.font.name = CODE_FONT
            word_run.font.size = Pt(max((size or 11) - 1.5, 8.5))
            apply_shading(word_run._r.get_or_add_rPr(), "F1F5F9")


def _column_widths(rows: list[list[str]], columns: int) -> list[float]:
    weights = []
    for column in range(columns):
        longest = max((len(plain_text(str(row[column]))) for row in rows if column < len(row)), default=8)
        weights.append(min(max(longest, 8), 65))
    total = sum(weights) or 1
    return [PAGE_WIDTH_INCHES * weight / total for weight in weights]


def render_document(spec: DocumentSpec) -> bytes:
    """Render a DocumentSpec into a professional, validated DOCX file."""
    doc = Document()
    doc.core_properties.title = spec.title or "Untitled Document"
    doc.core_properties.author = spec.author or ""
    doc.core_properties.comments = ""

    setup_document_styles(doc)

    has_cover = spec.cover_style in ("academic", "executive")
    if has_cover:
        if spec.cover_style == "academic":
            _render_academic_cover(doc, spec)
        else:
            _render_executive_cover(doc, spec)

        doc.add_page_break()

        section = doc.sections[0]
        section.different_first_page_header_footer = True
        section.first_page_header.paragraphs[0].text = ""
        section.first_page_footer.paragraphs[0].text = ""

        # Set page number to start at 0 so page 2 displays as Page 1
        page_numbering = section._sectPr.find(qn("w:pgNumType"))
        if page_numbering is None:
            page_numbering = OxmlElement("w:pgNumType")
            section._sectPr.append(page_numbering)
        page_numbering.set(qn("w:start"), "0")
    else:
        # Minimal document header on first page
        title_p = doc.add_paragraph()
        title_p.paragraph_format.space_before = Pt(8)
        title_p.paragraph_format.space_after = Pt(4)
        title_p.paragraph_format.keep_with_next = True
        title_run = title_p.add_run(spec.title)
        title_run.bold = True
        title_run.font.size = Pt(22)
        title_run.font.color.rgb = TITLE_COLOR

        if spec.subtitle:
            sub_p = doc.add_paragraph()
            sub_p.paragraph_format.space_after = Pt(14)
            sub_p.paragraph_format.keep_with_next = True
            sub_run = sub_p.add_run(spec.subtitle)
            sub_run.font.size = Pt(12)
            sub_run.font.color.rgb = MUTED_COLOR

    # Table of Contents
    if spec.include_toc:
        toc_heading = doc.add_heading(level=1)
        toc_heading.paragraph_format.keep_with_next = True
        toc_heading.paragraph_format.space_before = Pt(12)
        toc_heading.paragraph_format.space_after = Pt(6)
        r = toc_heading.add_run("Table of Contents")
        r.bold = True
        r.font.size = Pt(15)
        r.font.color.rgb = TITLE_COLOR

        toc_p = doc.add_paragraph()
        toc_p.paragraph_format.space_after = Pt(12)
        add_table_of_contents_field(toc_p)
        doc.add_page_break()

    # Configure Header and Footer for body pages
    body_section = doc.sections[0]
    header = body_section.header.paragraphs[0]
    header.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    header_run = header.add_run(spec.title[:60] + ("..." if len(spec.title) > 60 else ""))
    header_run.font.size = Pt(8.5)
    header_run.font.color.rgb = MUTED_COLOR

    footer = body_section.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
    add_page_number_field(footer, include_total=True)

    # State tracking for sections
    in_references_section = False

    for block in spec.blocks:
        if block.type == "heading":
            level = min(max(block.level, 1), 4)
            heading_text = plain_text(block.text or "Section")

            # Check if this is a references / bibliography section
            if re.search(r"\b(references|bibliography|works cited|sources)\b", heading_text, re.IGNORECASE):
                in_references_section = True
            else:
                in_references_section = False

            heading = doc.add_heading(level=level)
            heading.paragraph_format.keep_with_next = True

            sizes = {1: 15.0, 2: 13.0, 3: 11.5, 4: 11.0}
            befores = {1: 14, 2: 10, 3: 8, 4: 6}
            afters = {1: 5, 2: 4, 3: 3, 4: 2}

            heading.paragraph_format.space_before = Pt(befores.get(level, 8))
            heading.paragraph_format.space_after = Pt(afters.get(level, 3))
            add_formatted_runs(
                heading,
                block.text or "Section",
                bold=True,
                size=sizes.get(level, 12.0),
                color=TITLE_COLOR,
            )

        elif block.type == "paragraph":
            if not block.text.strip():
                continue
            p = doc.add_paragraph()
            p.paragraph_format.widow_control = True
            p.paragraph_format.line_spacing = 1.15
            p.paragraph_format.space_after = Pt(5)

            # Check for figure/table caption
            if re.match(r"^(figure|table)\s+\d+[:.]", block.text.strip(), re.IGNORECASE):
                p.paragraph_format.space_before = Pt(2)
                p.paragraph_format.space_after = Pt(8)
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
                add_formatted_runs(p, block.text, italic=True, size=9.5, color=MUTED_COLOR)
            elif in_references_section or re.match(r"^(\[\d+\]|[A-Z][a-zA-Z\s&]+,\s*\d{4})", block.text.strip()):
                # Hanging indent for citations
                p.paragraph_format.left_indent = Inches(0.4)
                p.paragraph_format.first_line_indent = Inches(-0.4)
                p.paragraph_format.space_after = Pt(4)
                add_formatted_runs(p, block.text, size=10)
            else:
                add_formatted_runs(p, block.text, size=11, color=TEXT_COLOR)

        elif block.type == "list":
            _render_list(doc, block)

        elif block.type == "code" or block.type == "mermaid":
            _render_code_block(doc, block.text or block.source, block.language)

        elif block.type == "table":
            _render_table(doc, block.rows)

        elif block.type == "callout":
            _render_callout(doc, block)

        elif block.type == "page_break":
            doc.add_page_break()

    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def _render_academic_cover(doc: DocxDocument, spec: DocumentSpec) -> None:
    """Render an academic cover page."""
    def p(text: str, *, size: float = 11.0, bold: bool = False, before: int = 0, after: int = 4, color: RGBColor | None = None) -> None:
        if not text.strip():
            return
        para = doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.space_before = Pt(before)
        para.paragraph_format.space_after = Pt(after)
        run = para.add_run(text.strip())
        run.bold = bold
        run.font.name = PRIMARY_FONT
        run.font.size = Pt(size)
        run.font.color.rgb = color or TEXT_COLOR

    # Institution & Department
    p(spec.institution or "Academic Institution", size=15, bold=True, before=40, after=4, color=TITLE_COLOR)
    if spec.department:
        p(spec.department, size=11, after=48, color=MUTED_COLOR)
    else:
        p("", after=48)

    # Document Type banner
    doc_type_label = {
        "research_paper": "RESEARCH PAPER",
        "report": "TECHNICAL REPORT",
        "assignment": "COURSEWORK ASSIGNMENT",
        "technical_doc": "TECHNICAL SPECIFICATION",
        "essay": "ACADEMIC ESSAY",
        "general": "DOCUMENT",
    }.get(spec.doc_type, "REPORT")
    p(doc_type_label, size=11, bold=True, after=12, color=RGBColor(0x25, 0x63, 0xEB))

    # Title & Subtitle
    p(spec.title or "Untitled Document", size=22, bold=True, after=8, color=TITLE_COLOR)
    if spec.subtitle:
        p(spec.subtitle, size=13, after=36, color=MUTED_COLOR)
    else:
        p("", after=36)

    # Author / Student Info
    author_name = spec.author or "Student Researcher"
    p("Submitted by", size=10, bold=True, before=18, after=3, color=MUTED_COLOR)
    p(author_name, size=12, bold=True, after=2, color=TITLE_COLOR)
    if spec.student_id:
        p(f"Student ID: {spec.student_id}", size=10, after=2, color=MUTED_COLOR)

    if spec.group_members:
        p("Group Members:", size=10, bold=True, before=8, after=2, color=MUTED_COLOR)
        for member in spec.group_members:
            p(member, size=10, after=2)

    # Course / Supervisor
    if spec.course or spec.supervisor:
        p("Submitted to", size=10, bold=True, before=14, after=3, color=MUTED_COLOR)
        if spec.supervisor:
            p(spec.supervisor, size=11, after=2, color=TITLE_COLOR)
        if spec.course:
            p(f"Course: {spec.course}", size=10, after=2, color=MUTED_COLOR)

    # Submission Date
    if spec.date:
        p(spec.date, size=10, before=28, after=0, color=MUTED_COLOR)


def _render_executive_cover(doc: DocxDocument, spec: DocumentSpec) -> None:
    """Render a modern executive report cover page."""
    # Top spacing
    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_before = Pt(60)

    # Category badge
    badge_p = doc.add_paragraph()
    badge_p.paragraph_format.space_after = Pt(8)
    badge_run = badge_p.add_run("KIVORA COMPREHENSIVE DELIVERABLE")
    badge_run.font.name = PRIMARY_FONT
    badge_run.font.size = Pt(9.5)
    badge_run.bold = True
    badge_run.font.color.rgb = RGBColor(0x25, 0x63, 0xEB)

    # Big Title
    title_p = doc.add_paragraph()
    title_p.paragraph_format.space_after = Pt(12)
    title_run = title_p.add_run(spec.title)
    title_run.font.name = PRIMARY_FONT
    title_run.font.size = Pt(26)
    title_run.bold = True
    title_run.font.color.rgb = TITLE_COLOR

    # Subtitle
    if spec.subtitle:
        sub_p = doc.add_paragraph()
        sub_p.paragraph_format.space_after = Pt(40)
        sub_run = sub_p.add_run(spec.subtitle)
        sub_run.font.name = PRIMARY_FONT
        sub_run.font.size = Pt(13)
        sub_run.font.color.rgb = MUTED_COLOR
    else:
        sub_p = doc.add_paragraph()
        sub_p.paragraph_format.space_after = Pt(40)

    # Divider bar
    divider = doc.add_table(rows=1, cols=1)
    style_table(divider, zebra=False)
    divider.rows[0].cells[0].width = Inches(PAGE_WIDTH_INCHES)
    apply_shading(divider.rows[0].cells[0]._tc.get_or_add_tcPr(), "2563EB", cell=True)
    divider_p = divider.rows[0].cells[0].paragraphs[0]
    divider_p.paragraph_format.space_after = Pt(2)
    divider_p.paragraph_format.space_before = Pt(2)

    # Metadata block
    meta_p = doc.add_paragraph()
    meta_p.paragraph_format.space_before = Pt(50)
    meta_p.paragraph_format.space_after = Pt(2)
    if spec.author:
        r1 = meta_p.add_run(f"Prepared by: {spec.author}\n")
        r1.font.size = Pt(10)
        r1.font.color.rgb = TEXT_COLOR
        r1.bold = True
    if spec.institution:
        r2 = meta_p.add_run(f"Organization: {spec.institution}\n")
        r2.font.size = Pt(10)
        r2.font.color.rgb = MUTED_COLOR
    if spec.date:
        r3 = meta_p.add_run(f"Date: {spec.date}")
        r3.font.size = Pt(10)
        r3.font.color.rgb = MUTED_COLOR


def _render_list(doc: DocxDocument, block: Block) -> None:
    depths = block.depths if len(block.depths) == len(block.items) else [0] * len(block.items)
    counters = [0, 0, 0, 0]
    for item, depth in zip(block.items, depths, strict=True):
        depth = min(max(depth, 0), 3)
        if block.ordered:
            counters[depth] += 1
            for deeper in range(depth + 1, len(counters)):
                counters[deeper] = 0
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(INDENT_STEP * (depth + 1))
            p.paragraph_format.first_line_indent = Inches(-INDENT_STEP)
            p.paragraph_format.space_after = Pt(2.5)
            p.paragraph_format.widow_control = True
            p.add_run(f"{counters[depth]}.\t")
            add_formatted_runs(p, str(item))
        else:
            style = "List Bullet" if depth == 0 else f"List Bullet {min(depth + 1, 3)}"
            p = doc.add_paragraph(style=style)
            p.paragraph_format.space_after = Pt(2.5)
            p.paragraph_format.widow_control = True
            add_formatted_runs(p, str(item))


def _render_code_block(doc: DocxDocument, text: str, language: str = "") -> None:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.2)
    p.paragraph_format.right_indent = Inches(0.2)
    p.paragraph_format.space_before = Pt(4)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_together = True

    # Shading and subtle left border
    apply_shading(p._p.get_or_add_pPr(), SHADE_CODE)
    apply_callout_border(p, "CBD5E1")

    run = p.add_run(text)
    run.font.name = CODE_FONT
    run.font.size = Pt(9.0)
    run.font.color.rgb = RGBColor(0x33, 0x41, 0x55)


def _render_callout(doc: DocxDocument, block: Block) -> None:
    cfg = CALLOUT_CONFIGS.get(block.tone.lower(), CALLOUT_CONFIGS["info"])
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.2)
    p.paragraph_format.right_indent = Inches(0.2)
    p.paragraph_format.space_before = Pt(5)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_together = True

    apply_shading(p._p.get_or_add_pPr(), cfg["fill"])
    apply_callout_border(p, cfg["border"])

    lbl_run = p.add_run(f"{cfg['label']}: ")
    lbl_run.bold = True
    lbl_run.font.size = Pt(10.0)
    lbl_run.font.color.rgb = TITLE_COLOR

    add_formatted_runs(p, block.text, size=10.0)


def _render_table(doc: DocxDocument, rows: list[list[str]]) -> None:
    cleaned = [[str(cell) for cell in row] for row in rows if row]
    if not cleaned:
        return
    width = max(len(row) for row in cleaned)
    normalized = [row + [""] * (width - len(row)) for row in cleaned]
    widths = _column_widths(normalized, width)

    table = doc.add_table(rows=len(normalized), cols=width)
    style_table(table, zebra=True)

    for row_idx, row in enumerate(normalized):
        for col_idx, value in enumerate(row):
            cell = table.cell(row_idx, col_idx)
            cell.width = Inches(widths[col_idx])
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(2)
            p.paragraph_format.space_before = Pt(2)
            add_formatted_runs(
                p,
                value,
                bold=row_idx == 0,
                size=9.5 if row_idx > 0 else 10.0,
                color=TITLE_COLOR if row_idx == 0 else TEXT_COLOR,
            )
    doc.add_paragraph()
