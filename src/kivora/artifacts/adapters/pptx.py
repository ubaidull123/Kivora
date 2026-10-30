from __future__ import annotations

import io
from typing import Any

from pptx import Presentation

from kivora.artifacts.slides import (
    PresentationSpec,
    SlideSpec,
    build,
    inspect_deck,
    spec_from_legacy_slides,
)
from kivora.artifacts.types import Plan, Slide, ValidationResult

#: Below this many slides a deck is treated as too thin to present.
MIN_SLIDES = 1


class PptxAdapter:
    """Render a Plan into a layout-aware PPTX.

    The adapter keeps the registry contract (``generate`` / ``validate``); the
    composition itself is delegated to ``kivora.artifacts.slides``, which
    chooses layouts from content, measures text before drawing, and repairs
    overflowing slides deterministically.
    """

    format = "pptx"
    extension = ".pptx"
    mime = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
    label = "PowerPoint"

    def generate(self, plan: Plan) -> bytes:
        spec = self.spec_for(plan)
        result = build(
            spec,
            theme_name=spec.theme,
            footer_text="",
            # A deck is allowed to grow only past 8 slides, where a split is
            # genuinely necessary; short decks must not sprout continuations.
            allow_split=len(spec.slides) >= 8,
        )
        return result.data

    @staticmethod
    def spec_for(plan: Plan) -> PresentationSpec:
        """Translate a Plan into the engine's specification."""
        if plan.slides:
            legacy = [
                {
                    "title": item.title,
                    "subtitle": item.subtitle,
                    "bullets": item.bullets,
                    "notes": item.notes,
                    "layout": item.layout,
                    "columns": item.columns,
                    "stat": item.stat,
                    "stat_label": item.stat_label,
                }
                for item in plan.slides
            ]
        else:
            legacy = [
                {
                    "title": slide.title,
                    "subtitle": slide.subtitle,
                    "bullets": slide.bullets,
                    "notes": slide.notes,
                    "layout": slide.layout,
                }
                for slide in PptxAdapter._fallback_slides(plan)
            ]
        target = plan.meta.get("target_slides")
        return spec_from_legacy_slides(
            legacy,
            title=plan.title or "Untitled",
            target_slides=target if isinstance(target, int) and target > 0 else None,
        )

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
        return [Slide(title=plan.title, bullets=bullets)]

    def validate(self, data: bytes) -> ValidationResult:
        errors: list[str] = []
        try:
            presentation = Presentation(io.BytesIO(data))
        except Exception as exc:  # noqa: BLE001
            return ValidationResult(ok=False, errors=[f"PPTX did not open: {exc}"])

        slides = len(presentation.slides)
        if slides < MIN_SLIDES:
            errors.append("PPTX has no slides")

        text_present = False
        visual_present = False
        for slide in presentation.slides:
            for shape in slide.shapes:
                text_frame = getattr(shape, "text_frame", None)
                if text_frame is not None and text_frame.text.strip():
                    text_present = True
                if getattr(shape, "has_chart", False) or getattr(shape, "has_table", False):
                    visual_present = True
        if not text_present and not visual_present:
            errors.append("PPTX has no text content")

        # The inspector measures geometry; a critical finding is a real defect,
        # not a stylistic preference.
        inspection = inspect_deck(data)
        for finding in inspection.critical:
            errors.append(f"{finding.location}: {finding.description}")

        return ValidationResult(
            ok=not errors,
            details={
                "bytes": len(data),
                "slides": slides,
                "layouts": inspection.metrics.get("slides_with_visual", 0),
                "findings": inspection.to_dict()["findings"],
            },
            errors=errors,
        )

    def describe(self) -> dict[str, Any]:
        return {"format": self.format, "label": self.label, "extension": self.extension}


__all__ = ["PptxAdapter", "SlideSpec"]
