from __future__ import annotations

import io
from typing import cast

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.image.image import Image as DocxImage
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Emu, Inches, Pt, RGBColor
from docx.styles.style import ParagraphStyle as _ParagraphStyle

from kivora.artifacts.markdown_blocks import Run, parse_inline, plain_text
from kivora.artifacts.title_page import report_title_page, title_page_image_bytes
from kivora.artifacts.types import Block, Plan, ValidationResult

CODE_FONT = "Courier New"
LINK_COLOR = "4F46E5"
SHADE = "F1F5F9"
CALLOUT_SHADE = "EEF2FF"
PAGE_WIDTH_INCHES = 6.5
INDENT_STEP = 0.25


# Elements that must come after ``w:shd`` in the OOXML schema. Word rejects
# some files when children are out of order, so insert instead of append.
_AFTER_SHD_PPR = (
    "w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap", "w:overflowPunct",
    "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN", "w:bidi", "w:adjustRightInd",
    "w:snapToGrid", "w:spacing", "w:ind", "w:contextualSpacing", "w:mirrorIndents",
    "w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment",
    "w:textboxTightWrap", "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr",
    "w:sectPr", "w:pPrChange",
)
_AFTER_SHD_TCPR = (
    "w:noWrap", "w:tcMar", "w:textDirection", "w:tcFitText", "w:vAlign",
    "w:hideMark", "w:headers", "w:cellIns", "w:cellDel", "w:cellMerge", "w:tcPrChange",
)


def _shade(element, fill: str, *, cell: bool = False) -> None:  # noqa: ANN001
    """Apply a background fill to a paragraph or table cell property element."""
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:color"), "auto")
    shading.set(qn("w:fill"), fill)
    element.insert_element_before(shading, *(_AFTER_SHD_TCPR if cell else _AFTER_SHD_PPR))


def _add_hyperlink(paragraph, run: Run) -> None:  # noqa: ANN001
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
    paragraph._p.append(hyperlink)  # noqa: SLF001


def add_runs(paragraph, text: str, *, bold: bool = False, size: float | None = None) -> None:  # noqa: ANN001
    """Write inline Markdown into a paragraph as real Word formatting."""
    for run in parse_inline(text, bold=bold):
        if run.href:
            _add_hyperlink(paragraph, run)
            continue
        word_run = paragraph.add_run(run.text)
        word_run.bold = run.bold or None
        word_run.italic = run.italic or None
        if size:
            word_run.font.size = Pt(size)
        if run.code:
            word_run.font.name = CODE_FONT
            word_run.font.size = Pt(max((size or 11) - 1.5, 8))


def _add_page_number(paragraph) -> None:  # noqa: ANN001
    run = paragraph.add_run()
    for kind, text in (("begin", None), (None, "PAGE"), ("end", None)):
        if kind:
            marker = OxmlElement("w:fldChar")
            marker.set(qn("w:fldCharType"), kind)
            run._r.append(marker)  # noqa: SLF001
        else:
            instruction = OxmlElement("w:instrText")
            instruction.set(qn("xml:space"), "preserve")
            instruction.text = text
            run._r.append(instruction)  # noqa: SLF001


class DocxAdapter:
    format = "docx"
    extension = ".docx"
    mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    label = "Word document"

    def generate(self, plan: Plan) -> bytes:
        document = Document()
        document.core_properties.title = plan.title or "Untitled"
        document.core_properties.author = ""
        document.core_properties.comments = ""

        normal = cast(_ParagraphStyle, document.styles["Normal"])
        normal.font.name = "Calibri"
        normal.font.size = Pt(11)
        normal.paragraph_format.space_after = Pt(6)
        normal.paragraph_format.line_spacing = 1.15

        title_page = report_title_page(plan)
        if title_page:
            self._add_title_page(document, title_page, plan.title)
            document.add_page_break()
            section = document.sections[0]
            section.different_first_page_header_footer = True
            section.first_page_footer.paragraphs[0].text = ""
            page_numbering = section._sectPr.find(qn("w:pgNumType"))  # noqa: SLF001
            if page_numbering is None:
                page_numbering = OxmlElement("w:pgNumType")
                section._sectPr.append(page_numbering)  # noqa: SLF001
            page_numbering.set(qn("w:start"), "0")
        else:
            document.add_heading(plain_text(plan.title or "Untitled"), level=0)

        for block in plan.blocks:
            if block.type == "heading":
                level = min(max(block.level, 1), 4)
                heading = document.add_heading("", level=level)
                add_runs(heading, block.text or "Section")
            elif block.type == "paragraph":
                if block.text:
                    add_runs(document.add_paragraph(), block.text)
            elif block.type == "list":
                self._add_list(document, block)
            elif block.type == "code":
                self._add_code(document, block.text)
            elif block.type == "table":
                self._add_table(document, block.rows)
            elif block.type == "callout":
                self._add_callout(document, block)
            elif block.type == "mermaid":
                self._add_code(document, block.source)
            elif block.type == "page_break":
                document.add_page_break()

        footer = document.sections[0].footer.paragraphs[0]
        footer.text = "Page "
        footer.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for run in footer.runs:
            run.font.size = Pt(9)
            run.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)
        _add_page_number(footer)

        buffer = io.BytesIO()
        document.save(buffer)
        return buffer.getvalue()

    @staticmethod
    def _add_title_page(document, details: dict, title: str) -> None:  # noqa: ANN001
        """Render an optional academic cover before the document body."""
        image_bytes = title_page_image_bytes(details)
        if image_bytes:
            stream = io.BytesIO(image_bytes)
            picture = DocxImage.from_file(stream)
            section = document.sections[0]
            available_width = section.page_width - section.left_margin - section.right_margin
            available_height = section.page_height - section.top_margin - section.bottom_margin
            scale = min(available_width * 0.94 / picture.width, available_height * 0.94 / picture.height)
            paragraph = document.add_paragraph()
            paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
            paragraph.add_run().add_picture(
                stream,
                width=Emu(int(picture.width * scale)),
                height=Emu(int(picture.height * scale)),
            )
            return

        alignment = (
            WD_ALIGN_PARAGRAPH.CENTER
            if details.get("style", "classic") == "classic"
            else WD_ALIGN_PARAGRAPH.LEFT
        )

        def line(
            text: str,
            *,
            size: int = 11,
            bold: bool = False,
            before: int = 0,
            after: int = 5,
        ) -> None:
            if not text.strip():
                return
            paragraph = document.add_paragraph()
            paragraph.alignment = alignment
            paragraph.paragraph_format.space_before = Pt(before)
            paragraph.paragraph_format.space_after = Pt(after)
            run = paragraph.add_run(text.strip())
            run.bold = bold
            run.font.size = Pt(size)
            run.font.color.rgb = RGBColor(0x23, 0x36, 0x2C)

        line(str(details.get("institution", "")), size=15, bold=True, before=36, after=5)
        line(str(details.get("department", "")), size=11, after=52)
        line(str(details.get("document_type", "")), size=12, bold=True, after=12)
        line(str(title or "Untitled"), size=24, bold=True, after=8)
        line(str(details.get("subtitle", "")), size=14, after=24)

        members = [
            member.strip()
            for member in str(details.get("group_members", "")).splitlines()
            if member.strip()
        ]
        if members:
            line("Group members", size=11, bold=True, before=6, after=5)
            for member in members:
                line(member, size=10, after=2)

        student_name = str(details.get("student_name", "")).strip()
        degree_program = str(details.get("degree_program", "")).strip()
        registration = str(details.get("registration_number", "")).strip()
        if student_name or degree_program or registration:
            line("Submitted by", size=11, bold=True, before=14, after=4)
            line(student_name, size=13, after=3)
            line(degree_program, size=10, after=3)
            line(f"Registration No.: {registration}" if registration else "", size=10, after=12)

        supervisor = str(details.get("supervisor", "")).strip()
        course = str(details.get("course", "")).strip()
        if supervisor or course:
            line("Submitted to", size=11, bold=True, before=6, after=4)
            line(supervisor, size=11, after=3)
            line(f"Course: {course}" if course else "", size=10, after=12)
        line(str(details.get("submission_date", "")), size=10, before=24, after=0)

    @staticmethod
    def _add_list(document, block: Block) -> None:  # noqa: ANN001
        depths = block.depths if len(block.depths) == len(block.items) else [0] * len(block.items)
        counters = [0, 0, 0, 0]
        for item, depth in zip(block.items, depths, strict=True):
            depth = min(max(depth, 0), 3)
            if block.ordered:
                # Manual numbering restarts for every list; Word's built-in
                # "List Number" style keeps counting across separate lists.
                counters[depth] += 1
                for deeper in range(depth + 1, len(counters)):
                    counters[deeper] = 0
                paragraph = document.add_paragraph()
                paragraph.paragraph_format.left_indent = Inches(INDENT_STEP * (depth + 1))
                paragraph.paragraph_format.first_line_indent = Inches(-INDENT_STEP)
                paragraph.paragraph_format.space_after = Pt(3)
                paragraph.add_run(f"{counters[depth]}.\t")
                add_runs(paragraph, str(item))
            else:
                style = "List Bullet" if depth == 0 else f"List Bullet {min(depth + 1, 3)}"
                paragraph = document.add_paragraph(style=style)
                paragraph.paragraph_format.space_after = Pt(3)
                add_runs(paragraph, str(item))

    @staticmethod
    def _add_code(document, text: str) -> None:  # noqa: ANN001
        paragraph = document.add_paragraph()
        run = paragraph.add_run(text)
        run.font.name = CODE_FONT
        run.font.size = Pt(9)
        paragraph.paragraph_format.left_indent = Inches(0.15)
        paragraph.paragraph_format.right_indent = Inches(0.15)
        _shade(paragraph._p.get_or_add_pPr(), SHADE)  # noqa: SLF001

    @staticmethod
    def _add_callout(document, block: Block) -> None:  # noqa: ANN001
        paragraph = document.add_paragraph()
        paragraph.paragraph_format.left_indent = Inches(0.15)
        paragraph.paragraph_format.right_indent = Inches(0.15)
        label = paragraph.add_run(f"{block.tone.title()}: ")
        label.bold = True
        add_runs(paragraph, block.text)
        _shade(paragraph._p.get_or_add_pPr(), CALLOUT_SHADE)  # noqa: SLF001

    @staticmethod
    def _column_widths(rows: list[list[str]], columns: int) -> list[float]:
        weights = []
        for column in range(columns):
            longest = max(len(plain_text(row[column])) for row in rows)
            weights.append(min(max(longest, 8), 60))
        total = sum(weights)
        return [PAGE_WIDTH_INCHES * weight / total for weight in weights]

    @staticmethod
    def _add_table(document, rows: list[list[str]]) -> None:  # noqa: ANN001
        cleaned = [[str(cell) for cell in row] for row in rows if row]
        if not cleaned:
            return
        width = max(len(row) for row in cleaned)
        normalized = [row + [""] * (width - len(row)) for row in cleaned]
        widths = DocxAdapter._column_widths(normalized, width)
        table = document.add_table(rows=len(normalized), cols=width)
        table.style = "Table Grid"
        table.autofit = False
        for row_index, row in enumerate(normalized):
            for col_index, value in enumerate(row):
                cell = table.cell(row_index, col_index)
                cell.width = Inches(widths[col_index])
                paragraph = cell.paragraphs[0]
                paragraph.paragraph_format.space_after = Pt(2)
                add_runs(paragraph, value, bold=row_index == 0, size=10)
                if row_index == 0:
                    _shade(cell._tc.get_or_add_tcPr(), SHADE, cell=True)  # noqa: SLF001
        header_properties = table.rows[0]._tr.get_or_add_trPr()  # noqa: SLF001
        header_properties.append(OxmlElement("w:tblHeader"))
        document.add_paragraph()

    def validate(self, data: bytes) -> ValidationResult:
        errors: list[str] = []
        try:
            document = Document(io.BytesIO(data))
        except Exception as exc:  # noqa: BLE001
            return ValidationResult(ok=False, errors=[f"DOCX did not open: {exc}"])

        paragraphs = [p.text for p in document.paragraphs if p.text.strip()]
        if not paragraphs:
            errors.append("DOCX has no text content")
        if not document.core_properties.title:
            errors.append("DOCX is missing core properties title")

        return ValidationResult(
            ok=not errors,
            details={
                "bytes": len(data),
                "paragraphs": len(paragraphs),
                "tables": len(document.tables),
                "sections": len(document.sections),
            },
            errors=errors,
        )
