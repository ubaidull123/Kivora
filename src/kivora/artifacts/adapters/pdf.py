from __future__ import annotations

import io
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
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from kivora.artifacts.types import Plan, ValidationResult

ASSET_DIR = Path(__file__).resolve().parents[2] / "assets"


def _register_fonts() -> tuple[str, str, str]:
    """Register the bundled Noto Sans family, falling back to Helvetica."""
    family = "KivoraSans"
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
            author="Kivora",
            subject="Generated locally by Kivora",
        )

        body_font, bold_font, italic_font = _register_fonts()
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "KivoraTitle",
            parent=styles["Title"],
            fontName=bold_font,
            fontSize=22,
            leading=26,
            spaceAfter=14,
            textColor=colors.HexColor("#0F172A"),
        )
        heading_style = ParagraphStyle(
            "KivoraHeading",
            parent=styles["Heading2"],
            fontName=bold_font,
            fontSize=15,
            leading=19,
            spaceBefore=14,
            spaceAfter=6,
            textColor=colors.HexColor("#0F172A"),
        )
        body_style = ParagraphStyle(
            "KivoraBody",
            parent=styles["BodyText"],
            fontName=body_font,
            fontSize=10.5,
            leading=15,
            spaceAfter=8,
            textColor=colors.HexColor("#1E293B"),
        )
        bullet_style = ParagraphStyle(
            "KivoraBullet",
            parent=body_style,
            leftIndent=14,
            bulletIndent=4,
            spaceAfter=3,
        )
        code_style = ParagraphStyle(
            "KivoraCode",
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
            "KivoraCallout",
            parent=body_style,
            fontName=italic_font,
            textColor=colors.HexColor("#334155"),
            backColor=colors.HexColor("#EEF2FF"),
            borderPadding=8,
            spaceBefore=8,
            spaceAfter=10,
        )
        cell_style = ParagraphStyle(
            "KivoraCell",
            parent=body_style,
            fontSize=8.5,
            leading=11,
            spaceAfter=0,
        )
        header_cell_style = ParagraphStyle(
            "KivoraHeaderCell",
            parent=cell_style,
            fontName=bold_font,
        )

        story: list = [Paragraph(escape(plan.title or "Untitled"), title_style)]
        for block in plan.blocks:
            if block.type == "heading":
                story.append(Paragraph(escape(block.text or "Section"), heading_style))
            elif block.type == "paragraph":
                story.append(
                    Paragraph(escape(block.text).replace("\n", "<br/>"), body_style)
                )
            elif block.type == "list":
                for index, item in enumerate(block.items, start=1):
                    prefix = f"{index}." if block.ordered else "•"
                    story.append(Paragraph(f"{prefix} {escape(str(item))}", bullet_style))
                story.append(Spacer(1, 4))
            elif block.type == "code":
                story.append(Preformatted(block.text, code_style))
            elif block.type == "table":
                story.append(self._build_table(block.rows, document.width, cell_style, header_cell_style))
                story.append(Spacer(1, 8))
            elif block.type == "callout":
                story.append(
                    Paragraph(
                        f"<b>{escape(block.tone.title())}:</b> {escape(block.text)}",
                        callout_style,
                    )
                )
            elif block.type == "mermaid":
                story.append(Preformatted(block.source, code_style))

        document.build(story)
        return buffer.getvalue()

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
            data.append([Paragraph(escape(cell), style) for cell in row])

        table = Table(data, colWidths=[width / columns] * columns, repeatRows=1)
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

        if pages < 1:
            errors.append("PDF has no pages")
        if not first_text.strip():
            errors.append("PDF first page has no extractable text")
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
