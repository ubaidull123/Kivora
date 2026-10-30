"""A scanned (image-only) PDF must say so, not look empty.

The agent used to report "the file appears to be empty" for a PDF whose pages
are pictures, because extraction honestly found no text and nothing explained
why. That reads like a failed upload and sends the student in circles.
"""

from __future__ import annotations

import io

from PIL import Image
from reportlab.pdfgen import canvas

from kivora.services.ingestion import IngestionService


def _image_pdf(path) -> None:
    """A PDF whose only content is a picture, like a scanned handout."""
    image = Image.new("RGB", (240, 160), "white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    buffer.seek(0)

    pdf = canvas.Canvas(str(path), pagesize=(300, 200))
    from reportlab.lib.utils import ImageReader

    pdf.drawImage(ImageReader(buffer), 10, 10, width=280, height=180)
    pdf.showPage()
    pdf.save()


def test_scanned_pdf_reports_no_text_instead_of_empty(app_context, tmp_path) -> None:
    source = tmp_path / "scan.pdf"
    _image_pdf(source)

    result = IngestionService(app_context)._extract(
        source,
        "application/pdf",
        "scan.pdf",
        "attachment",
        "att_scan",
        source.stat().st_size,
        "0" * 64,
    )

    assert result.chunks == []
    assert result.status == "no_text"
    assert "images" in result.detail.lower() or "scan" in result.detail.lower()
    # The message must be actionable, not just a status code.
    assert "OCR" in result.detail or "text" in result.detail.lower()


def test_a_text_pdf_still_extracts_normally(app_context, tmp_path) -> None:
    source = tmp_path / "notes.pdf"
    pdf = canvas.Canvas(str(source), pagesize=(300, 200))
    pdf.drawString(20, 150, "Scaled dot-product attention divides by sqrt(d_k).")
    pdf.showPage()
    pdf.save()

    result = IngestionService(app_context)._extract(
        source,
        "application/pdf",
        "notes.pdf",
        "attachment",
        "att_text",
        source.stat().st_size,
        "0" * 64,
    )

    assert result.status == "ok"
    assert any("sqrt(d_k)" in chunk.text for chunk in result.chunks)
