from __future__ import annotations

import io

from pptx import Presentation
from pptx.util import Inches

from kivora.artifacts.markdown_blocks import parse_inline, plain_text
from kivora.artifacts.types import Plan, Slide, ValidationResult


class PptxAdapter:
    format = "pptx"
    extension = ".pptx"
    mime = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
    label = "PowerPoint"

    def generate(self, plan: Plan) -> bytes:
        presentation = Presentation()
        presentation.slide_width = Inches(13.333)
        presentation.slide_height = Inches(7.5)
        properties = presentation.core_properties
        properties.title = plan.title or "Untitled"
        # Blank every descriptive field: python-pptx's template otherwise
        # stamps "generated using python-pptx" and its author into core.xml.
        properties.author = ""
        properties.last_modified_by = ""
        properties.comments = ""
        properties.subject = ""
        properties.keywords = ""
        properties.category = ""

        slides = plan.slides or self._fallback_slides(plan)
        for slide_data in slides:
            slide = presentation.slides.add_slide(presentation.slide_layouts[1])
            title = slide.shapes.title
            if title is not None:
                title.text = plain_text(slide_data.title or plan.title)

            if slide_data.bullets:
                text_frame = slide.shapes.add_textbox(
                    Inches(0.8), Inches(1.8), Inches(11.6), Inches(4.8)
                ).text_frame
                text_frame.clear()
                for index, bullet in enumerate(slide_data.bullets):
                    paragraph = (
                        text_frame.paragraphs[0]
                        if index == 0
                        else text_frame.add_paragraph()
                    )
                    for run in parse_inline(bullet):
                        piece = paragraph.add_run()
                        piece.text = run.text
                        piece.font.bold = run.bold or None
                        piece.font.italic = run.italic or None
                        if run.code:
                            piece.font.name = "Courier New"
                    paragraph.level = 0

            if slide_data.notes:
                notes_frame = slide.notes_slide.notes_text_frame
                if notes_frame is not None:
                    notes_frame.text = slide_data.notes

        buffer = io.BytesIO()
        presentation.save(buffer)
        return buffer.getvalue()

    @staticmethod
    def _fallback_slides(plan: Plan) -> list[Slide]:
        bullets = [
            block.text
            for block in plan.blocks
            if block.text and block.type in {"heading", "paragraph"}
        ][:5]
        for block in plan.blocks:
            if block.type == "list":
                bullets.extend(block.items[:3])
        return [
            Slide(
                title=plan.title,
                bullets=bullets,
            )
        ]

    def validate(self, data: bytes) -> ValidationResult:
        errors: list[str] = []
        try:
            presentation = Presentation(io.BytesIO(data))
        except Exception as exc:  # noqa: BLE001
            return ValidationResult(ok=False, errors=[f"PPTX did not open: {exc}"])

        slides = len(presentation.slides)
        if slides < 1:
            errors.append("PPTX has no slides")
        text_present = False
        for slide in presentation.slides:
            for shape in slide.shapes:
                text_frame = getattr(shape, "text_frame", None)
                if text_frame is not None and text_frame.text.strip():
                    text_present = True
                    break
            if text_present:
                break
        if not text_present:
            errors.append("PPTX has no text content")

        return ValidationResult(
            ok=not errors,
            details={"bytes": len(data), "slides": slides},
            errors=errors,
        )
