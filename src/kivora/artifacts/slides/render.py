"""Turn a PresentationSpec into a PPTX.

The renderer is the only place that touches python-pptx. It decides nothing
about content: it sanitises copy, asks the layout chooser what to draw, then
hands each slide to a layout function. Slide count is enforced here, so a
request for exactly N slides either produces N or raises.
"""

from __future__ import annotations

import io
import logging
from dataclasses import dataclass, field
from typing import Any

import pptx
from pptx import Presentation
from pptx.util import Inches

from kivora.artifacts.slides.layout import choose_layout, paginate
from kivora.artifacts.slides.layouts import LAYOUTS
from kivora.artifacts.slides.models import PresentationSpec, SlideSpec
from kivora.artifacts.slides.text import bulletise, clean_slide_text
from kivora.artifacts.slides.theme import (
    SLIDE_HEIGHT_IN,
    SLIDE_WIDTH_IN,
    Theme,
    theme_for,
)

logger = logging.getLogger(__name__)


class SlideCountError(RuntimeError):
    """The deck could not be built at the requested length."""


@dataclass
class RenderReport:
    slides: int = 0
    layouts: list[str] = field(default_factory=list)
    target: int | None = None
    adjustments: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, object]:
        return {
            "slides": self.slides,
            "layouts": self.layouts,
            "target": self.target,
            "adjustments": self.adjustments,
        }


def _sanitise(spec: SlideSpec) -> SlideSpec:
    """Clean every string the model produced before it reaches a shape."""
    columns = [
        column.model_copy(
            update={
                "heading": clean_slide_text(column.heading, limit=60),
                "bullets": bulletise(column.bullets, max_items=5, max_chars=110),
            }
        )
        for column in spec.columns[:2]
    ]
    cards = [
        card.model_copy(
            update={
                "heading": clean_slide_text(card.heading, limit=48),
                "body": clean_slide_text(card.body, limit=160),
            }
        )
        for card in spec.cards[:4]
    ]
    stats = [
        stat.model_copy(
            update={
                "value": clean_slide_text(stat.value, limit=16),
                "label": clean_slide_text(stat.label, limit=90),
            }
        )
        for stat in spec.stats[:3]
    ]
    return spec.model_copy(
        update={
            "title": clean_slide_text(spec.title, limit=110),
            "subtitle": clean_slide_text(spec.subtitle, limit=140),
            "bullets": bulletise(spec.bullets, max_items=6),
            "columns": columns,
            "cards": cards,
            "stats": stats,
            "nodes": [clean_slide_text(node, limit=42) for node in spec.nodes[:5] if node.strip()],
            "steps": [clean_slide_text(step, limit=90) for step in spec.steps[:6] if step.strip()],
            "image_hint": clean_slide_text(spec.image_hint, limit=80),
        }
    )


def _drop_empty(slides: list[SlideSpec]) -> list[SlideSpec]:
    return [slide for slide in slides if not slide.is_empty()]


def _fit_to_target(
    slides: list[SlideSpec], target: int | None
) -> tuple[list[SlideSpec], list[str]]:
    """Trim filler slides when the deck came out long.

    Priority for removal: a slide with the least content first, never the
    first or last slide. A slide holding a single bullet — the old pipeline's
    "(cont.)" artefact — goes before anything substantial.
    """
    adjustments: list[str] = []
    if target is None:
        return slides, adjustments

    working = list(slides)
    while len(working) > target and len(working) > 2:
        candidates = [
            (index, slide)
            for index, slide in enumerate(working[1:-1], start=1)
            if slide.layout not in {"chart"}
        ]
        if not candidates:
            break
        index, _slide = min(
            candidates,
            key=lambda pair: (
                len(pair[1].bullets) + len(pair[1].cards) + len(pair[1].stats)
                + len(pair[1].nodes) + len(pair[1].steps) + (len(pair[1].columns) * 3),
                pair[0],
            ),
        )
        adjustments.append(f"trimmed slide {index + 1} to honour the {target}-slide target")
        del working[index]
    return working, adjustments


def render(
    spec: PresentationSpec,
    *,
    theme_name: str | None = None,
    footer_text: str = "",
    allow_split: bool = False,
) -> tuple[bytes, RenderReport]:
    """Draw the deck. Raises SlideCountError when the target cannot be met."""
    theme: Theme = theme_for(theme_name or spec.theme)
    report = RenderReport(target=spec.target_slides)

    supplied = _drop_empty([_sanitise(slide) for slide in spec.slides])
    if not supplied:
        raise SlideCountError("The presentation has no slides with content.")

    _, _, width, _ = (theme.margin_x, theme.margin_top, SLIDE_WIDTH_IN - theme.margin_x * 2, 0)
    laid_out: list[SlideSpec] = []
    for slide in supplied:
        laid_out.extend(paginate(slide, theme, width, allow_split=allow_split))

    if report.target and len(laid_out) > report.target:
        laid_out, report.adjustments = _fit_to_target(laid_out, report.target)
    if report.target and len(laid_out) != report.target:
        raise SlideCountError(
            f"The deck needs {len(laid_out)} slides but {report.target} were requested. "
            "Reduce the content, or ask for a longer deck."
        )

    presentation = Presentation()
    presentation.slide_width = Inches(SLIDE_WIDTH_IN)
    presentation.slide_height = Inches(SLIDE_HEIGHT_IN)
    # A blank layout is the only one whose placeholders we replace entirely.
    blank = presentation.slide_layouts[6]

    properties = presentation.core_properties
    properties.title = spec.title or "Presentation"
    # python-pptx stamps its own author and generator into core.xml otherwise.
    properties.author = ""
    properties.last_modified_by = ""
    properties.comments = ""
    properties.subject = ""
    properties.keywords = ""
    properties.category = ""

    deck_subtitle = spec.subtitle or spec.purpose
    for index, slide_spec in enumerate(laid_out):
        slide = presentation.slides.add_slide(blank)
        decision = choose_layout(slide_spec, theme, width)
        layout_name = decision.layout
        report.layouts.append(layout_name)

        layout = LAYOUTS.get(layout_name)
        if layout is None:  # pragma: no cover - guarded by choose_layout
            layout = LAYOUTS["bullets"]
            layout_name = "bullets"

        if layout_name == "title":
            layout(slide, slide_spec, theme, deck_title=spec.title, deck_sub=deck_subtitle)
        elif layout_name == "section":
            layout(slide, slide_spec, theme, index=index)
        elif layout_name == "quote" or layout_name == "closing":
            layout(slide, slide_spec, theme, footer_text=footer_text)
        elif layout_name == "bullets_image":
            layout(
                slide,
                slide_spec,
                theme,
                footer_text=footer_text,
                with_image=True,
            )
        else:
            layout(slide, slide_spec, theme, footer_text=footer_text)

        if slide_spec.notes:
            notes_frame = slide.notes_slide.notes_text_frame
            if notes_frame is not None:
                notes_frame.text = clean_slide_text(slide_spec.notes, limit=1_200)

    buffer = io.BytesIO()
    presentation.save(buffer)
    data = buffer.getvalue()
    report.slides = len(laid_out)
    if report.slides < 1:
        raise SlideCountError("The presentation has no slides.")
    return data, report


def inspect(data: bytes) -> Any:
    """Reopen a rendered deck; used by the inspector and repair passes."""
    return pptx.Presentation(io.BytesIO(data))
