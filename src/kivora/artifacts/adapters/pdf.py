from __future__ import annotations

import io
import re
from pathlib import Path
from xml.sax.saxutils import escape

from pypdf import PdfReader
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from kivora.artifacts.markdown_blocks import parse_inline, plain_text
from kivora.artifacts.title_page import report_title_page, title_page_image_bytes
from kivora.artifacts.types import Plan, ValidationResult

ASSET_DIR = Path(__file__).resolve().parents[2] / "assets"
CODE_WRAP_COLUMNS = 92
LINK_COLOR = "#4F46E5"
GENERATOR_COMMENT = re.compile(rb"ReportLab generated PDF document[^\r\n]*", re.IGNORECASE)


def strip_generator_comment(data: bytes) -> bytes:
    """Blank ReportLab's header comment in place, keeping byte offsets stable."""
    return GENERATOR_COMMENT.sub(lambda match: b" " * len(match.group(0)), data)


def markup(text: str, code_font: str = "Courier") -> str:
    """Convert inline Markdown to ReportLab paragraph markup, escaping the rest."""
    parts: list[str] = []
    for run in parse_inline(text):
        piece = escape(run.text)
        if run.code:
            face = code_font if run.text.isascii() else "BodySans"
            piece = f'<font face="{face}" size="9" backColor="#F1F5F9">{piece}</font>'
        if run.bold:
            piece = f"<b>{piece}</b>"
        if run.italic:
            piece = f"<i>{piece}</i>"
        if run.href:
            href = escape(run.href, {'"': "&quot;"})
            piece = f'<a href="{href}" color="{LINK_COLOR}">{piece}</a>'
        parts.append(piece)
    return "".join(parts).replace("\n", "<br/>")


def wrap_code(text: str, columns: int = CODE_WRAP_COLUMNS) -> str:
    """Hard-wrap long code lines so they stay inside the page."""
    lines: list[str] = []
    for line in text.expandtabs(4).split("\n"):
        if len(line) <= columns:
            lines.append(line)
            continue
        indent = len(line) - len(line.lstrip(" "))
        continuation = " " * min(indent + 2, columns // 2)
        lines.append(line[:columns])
        rest = line[columns:]
        width = columns - len(continuation)
        lines.extend(continuation + rest[i : i + width] for i in range(0, len(rest), width))
    return "\n".join(lines)


def _register_fonts() -> tuple[str, str, str]:
    """Register the bundled Noto Sans family, falling back to Helvetica."""
    family = "BodySans"
    if family in pdfmetrics.getRegisteredFontNames():
        return family, f"{family}-Bold", f"{family}-Italic"
    try:
        pdfmetrics.registerFont(
            TTFont(family, str(ASSET_DIR / "NotoSans-Regular.ttf"))
        )
        pdfmetrics.registerFont(
            TTFont(f"{family}-Bold", str(ASSET_DIR / "NotoSans-Bold.ttf"))
        )
        pdfmetrics.registerFont(
            TTFont(f"{family}-Italic", str(ASSET_DIR / "NotoSans-Italic.ttf"))
        )
        pdfmetrics.registerFontFamily(
            family,
            normal=family,
            bold=f"{family}-Bold",
            italic=f"{family}-Italic",
            boldItalic=f"{family}-Bold",
        )
        return family, f"{family}-Bold", f"{family}-Italic"
    except Exception:  # noqa: BLE001 - fall back if the asset is missing
        return "Helvetica", "Helvetica-Bold", "Helvetica-Oblique"


class PdfAdapter:
    format = "pdf"
    extension = ".pdf"
    mime = "application/pdf"
    label = "PDF"

    def generate(self, plan: Plan) -> bytes:
        buffer = io.BytesIO()
        document = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=18 * mm,
            rightMargin=18 * mm,
            topMargin=18 * mm,
            bottomMargin=18 * mm,
            title=plan.title or "Untitled",
            author="",
            subject="",
            creator="",
            producer="",
            keywords=[],
        )

        body_font, bold_font, italic_font = _register_fonts()
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "Title",
            parent=styles["Title"],
            fontName=bold_font,
            fontSize=22,
            leading=26,
            spaceAfter=14,
            textColor=colors.HexColor("#0F172A"),
        )
        heading_styles = {
            level: ParagraphStyle(
                f"Heading{level}",
                parent=styles["Heading2"],
                fontName=bold_font,
                fontSize=size,
                leading=size + 4,
                spaceBefore=14 if level == 1 else 10,
                spaceAfter=6,
                keepWithNext=1,
                textColor=colors.HexColor("#0F172A" if level < 3 else "#334155"),
            )
            for level, size in {1: 16, 2: 13.5, 3: 11.5}.items()
        }
        body_style = ParagraphStyle(
            "Body",
            parent=styles["BodyText"],
            fontName=body_font,
            fontSize=10.5,
            leading=15,
            spaceAfter=8,
            textColor=colors.HexColor("#1E293B"),
        )
        bullet_style = ParagraphStyle(
            "Bullet",
            parent=body_style,
            leftIndent=14,
            bulletIndent=4,
            spaceAfter=3,
        )
        code_style = ParagraphStyle(
            "Code",
            parent=body_style,
            fontName="Courier",
            fontSize=8.5,
            leading=11,
            backColor=colors.HexColor("#F1F5F9"),
            borderPadding=6,
            leftIndent=6,
            rightIndent=6,
            spaceBefore=4,
            spaceAfter=10,
        )
        callout_style = ParagraphStyle(
            "Callout",
            parent=body_style,
            fontName=italic_font,
            textColor=colors.HexColor("#334155"),
            backColor=colors.HexColor("#EEF2FF"),
            borderPadding=8,
            spaceBefore=8,
            spaceAfter=10,
        )
        cell_style = ParagraphStyle(
            "Cell",
            parent=body_style,
            fontSize=8.5,
            leading=11,
            spaceAfter=0,
        )
        header_cell_style = ParagraphStyle(
            "HeaderCell",
            parent=cell_style,
            fontName=bold_font,
        )

        def code_flowable(text: str) -> Preformatted:
            wrapped = wrap_code(text)
            style = code_style
            if not wrapped.isascii():
                # Courier cannot draw non-Latin text; use the Unicode body font.
                style = ParagraphStyle("CodeUnicode", parent=code_style, fontName=body_font)
            return Preformatted(wrapped, style)

        title_page = report_title_page(plan)
        story: list = []
        if title_page:
            story.extend(self._title_page_flowables(title_page, plan.title, document.width, document.height, body_font, bold_font))
            story.append(PageBreak())
        else:
            story.append(Paragraph(markup(plain_text(plan.title or "Untitled")), title_style))
        for block in plan.blocks:
            if block.type == "heading":
                level = min(max(block.level, 1), 3)
                story.append(Paragraph(markup(block.text or "Section"), heading_styles[level]))
            elif block.type == "paragraph":
                story.append(Paragraph(markup(block.text), body_style))
            elif block.type == "list":
                depths = (
                    block.depths
                    if len(block.depths) == len(block.items)
                    else [0] * len(block.items)
                )
                counters = [0, 0, 0, 0]
                for item, depth in zip(block.items, depths, strict=True):
                    depth = min(max(depth, 0), 3)
                    counters[depth] += 1
                    for deeper in range(depth + 1, len(counters)):
                        counters[deeper] = 0
                    prefix = f"{counters[depth]}." if block.ordered else ("•" if depth == 0 else "–")
                    item_style = ParagraphStyle(
                        f"Bullet{depth}",
                        parent=bullet_style,
                        leftIndent=14 + 14 * depth,
                        bulletIndent=4 + 14 * depth,
                    )
                    story.append(
                        Paragraph(markup(str(item)), item_style, bulletText=prefix)
                    )
                story.append(Spacer(1, 4))
            elif block.type == "code":
                story.append(code_flowable(block.text))
            elif block.type == "table":
                story.append(self._build_table(block.rows, document.width, cell_style, header_cell_style))
                story.append(Spacer(1, 8))
            elif block.type == "callout":
                story.append(
                    Paragraph(
                        f"<b>{escape(block.tone.title())}:</b> {markup(block.text)}",
                        callout_style,
                    )
                )
            elif block.type == "mermaid":
                story.append(code_flowable(block.source))
            elif block.type == "page_break":
                story.append(PageBreak())

        def footer(canvas, doc) -> None:  # noqa: ANN001
            if title_page and doc.page == 1:
                return
            canvas.saveState()
            canvas.setFont(body_font, 8)
            canvas.setFillColor(colors.HexColor("#64748B"))
            canvas.drawCentredString(
                A4[0] / 2, 10 * mm, f"Page {doc.page - 1 if title_page else doc.page}"
            )
            canvas.restoreState()

        document.build(story, onFirstPage=footer, onLaterPages=footer)
        return strip_generator_comment(buffer.getvalue())

    @staticmethod
    def _title_page_flowables(
        details: dict,
        title: str,
        width: float,
        height: float,
        body_font: str,
        bold_font: str,
    ) -> list:
        image_bytes = title_page_image_bytes(details)
        if image_bytes:
            image = Image(io.BytesIO(image_bytes), width=width * 0.94, height=height * 0.94, kind="proportional")
            image.hAlign = "CENTER"
            return [image]

        centered = details.get("style", "classic") == "classic"
        alignment = 1 if centered else 0
        color = colors.HexColor("#24372D")

        def line(text: str, *, size: float = 11, bold: bool = False, before: float = 0, after: float = 5) -> list:
            if not text.strip():
                return []
            style = ParagraphStyle(
                f"Cover{size}{'Bold' if bold else 'Regular'}",
                fontName=bold_font if bold else body_font,
                fontSize=size,
                leading=size * 1.35,
                alignment=alignment,
                textColor=color,
                spaceBefore=before,
                spaceAfter=after,
            )
            return [Paragraph(markup(text.strip()), style)]

        flowables = [Spacer(1, 30 * mm)]
        flowables += line(str(details.get("institution", "")), size=16, bold=True, after=5)
        flowables += line(str(details.get("department", "")), size=11, after=44)
        flowables += line(str(details.get("document_type", "")), size=12, bold=True, after=12)
        flowables += line(str(title or "Untitled"), size=25, bold=True, after=8)
        flowables += line(str(details.get("subtitle", "")), size=14, after=20)

        members = [
            member.strip()
            for member in str(details.get("group_members", "")).splitlines()
            if member.strip()
        ]
        if members:
            flowables += line("Group members", size=11, bold=True, before=5, after=4)
            for member in members:
                flowables += line(member, size=10, after=2)

        student_name = str(details.get("student_name", "")).strip()
        degree_program = str(details.get("degree_program", "")).strip()
        registration = str(details.get("registration_number", "")).strip()
        if student_name or degree_program or registration:
            flowables += line("Submitted by", size=11, bold=True, before=12, after=4)
            flowables += line(student_name, size=13, after=3)
            flowables += line(degree_program, size=10, after=3)
            flowables += line(f"Registration No.: {registration}" if registration else "", size=10, after=10)
        supervisor = str(details.get("supervisor", "")).strip()
        course = str(details.get("course", "")).strip()
        if supervisor or course:
            flowables += line("Submitted to", size=11, bold=True, before=5, after=4)
            flowables += line(supervisor, size=11, after=3)
            flowables += line(f"Course: {course}" if course else "", size=10, after=10)
        flowables += line(str(details.get("submission_date", "")), size=10, before=18)
        return flowables

    @staticmethod
    def _build_table(rows, width: float, cell_style, header_style) -> Table:  # noqa: ANN001
        cleaned = [[str(cell) for cell in row] for row in rows if row]
        if not cleaned:
            return Table([[""]], colWidths=[width])
        columns = max(len(row) for row in cleaned)
        normalized = [row + [""] * (columns - len(row)) for row in cleaned]
        data = []
        for row_index, row in enumerate(normalized):
            style = header_style if row_index == 0 else cell_style
            data.append([Paragraph(markup(cell), style) for cell in row])

        # Give wider columns more room, within sensible bounds.
        weights = [
            min(max(max(len(plain_text(row[col])) for row in normalized), 8), 60)
            for col in range(columns)
        ]
        total = sum(weights)
        col_widths = [width * weight / total for weight in weights]
        table = Table(data, colWidths=col_widths, repeatRows=1)
        table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F1F5F9")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E2E8F0")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 6),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        return table

    def validate(self, data: bytes) -> ValidationResult:
        errors: list[str] = []
        try:
            reader = PdfReader(io.BytesIO(data))
        except Exception as exc:  # noqa: BLE001
            return ValidationResult(ok=False, errors=[f"PDF did not parse: {exc}"])

        pages = len(reader.pages)
        first_text = ""
        if pages:
            first_text = reader.pages[0].extract_text() or ""
        later_text = any(
            (reader.pages[index].extract_text() or "").strip()
            for index in range(1, pages)
        )

        if pages < 1:
            errors.append("PDF has no pages")
        if not first_text.strip() and not later_text:
            errors.append("PDF has no extractable text")
        if not data.startswith(b"%PDF-"):
            errors.append("PDF is missing the %PDF header")

        metadata_title = getattr(reader.metadata, "title", None) if reader.metadata else None
        return ValidationResult(
            ok=not errors,
            details={
                "bytes": len(data),
                "pages": pages,
                "first_page_chars": len(first_text),
                "title": metadata_title or "",
            },
            errors=errors,
        )
