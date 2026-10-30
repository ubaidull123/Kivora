"""Render, inspect, repair — bounded and deterministic.

Inspection reports a finding with the slide it belongs to. Repair uses that
location: it re-simplifies only the offending slide (drop a bullet, tighten
copy, fall back to a layout with more room) and re-renders. No model is
involved, so repair costs nothing and cannot invent new content.

The loop is bounded so a pathological deck cannot spin: at most
``MAX_REPAIR_PASSES`` attempts, and a slide is only touched once per pass.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from kivora.artifacts.slides.inspect import InspectionResult, inspect_deck
from kivora.artifacts.slides.models import PresentationSpec, SlideSpec
from kivora.artifacts.slides.render import RenderReport, render
from kivora.artifacts.slides.text import bulletise

logger = logging.getLogger(__name__)

MAX_REPAIR_PASSES = 2

#: Categories that a deterministic repair can actually fix.
REPAIRABLE = {
    "overflow",
    "orphan_slide",
    "font_floor",
    "clipped",
    "placeholder",
    "empty_slide",
    "density",
}


@dataclass
class BuildResult:
    data: bytes
    report: RenderReport
    inspection: InspectionResult
    repairs: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.inspection.passed

    def to_dict(self) -> dict[str, object]:
        return {
            "render": self.report.to_dict(),
            "inspection": self.inspection.to_dict(),
            "repairs": self.repairs,
            "ok": self.ok,
        }


class _Unchanged:
    """Sentinel: the slide is fine as it is.

    ``None`` means "delete this slide", so the two outcomes must never share a
    value — doing so silently removed healthy slides.
    """


UNCHANGED = _Unchanged()


def _repair_slide(
    spec: SlideSpec, categories: set[str]
) -> tuple[SlideSpec | None | _Unchanged, str]:
    """Simplify one slide.

    Returns the replacement spec, ``None`` when the slide should be removed,
    or ``UNCHANGED`` when nothing deterministic applies.
    """
    changes: list[str] = []

    if "empty_slide" in categories or "placeholder" in categories:
        # Sanitising already ran; an empty slide after that has nothing to say.
        return None, "removed a slide with no usable content"

    bullets = list(spec.bullets)
    if bullets and ("overflow" in categories or "font_floor" in categories or "density" in categories):
        trimmed = bulletise(bullets, max_items=max(len(bullets) - 1, 2), max_chars=110)
        if len(trimmed) < len(bullets):
            changes.append("removed the least essential bullet")
        bullets = trimmed

    columns = spec.columns
    if columns and ("overflow" in categories or "density" in categories):
        columns = [
            column.model_copy(update={"bullets": bulletise(column.bullets, max_items=3, max_chars=90)})
            for column in columns
        ]
        changes.append("shortened both columns")

    cards = [
        card.model_copy(update={"body": card.body[:120]})
        for card in spec.cards
    ] if spec.cards else []

    # Overflow that survives a trim is a layout problem: give it more room.
    layout = spec.layout
    if "overflow" in categories or "clipped" in categories:
        if layout in {"bullets", "bullets_image"} and len(bullets) > 3:
            layout = "cards"
            changes.append("switched to a roomier card layout")
        elif layout == "process" and len(spec.steps) > 4:
            changes.append("shortened the process rail")

    updated = spec.model_copy(
        update={"bullets": bullets, "columns": columns, "cards": cards, "layout": layout}
    )
    if updated == spec:
        return UNCHANGED, "nothing deterministic to change"
    return updated, "; ".join(changes) or "simplified"


def build(
    spec: PresentationSpec,
    *,
    theme_name: str | None = None,
    footer_text: str = "",
    allow_split: bool = False,
    repair: bool = True,
) -> BuildResult:
    """Render a deck, inspect it, and repair what can be repaired."""
    data, report = render(
        spec, theme_name=theme_name, footer_text=footer_text, allow_split=allow_split
    )
    inspection = inspect_deck(data, theme_name=theme_name or spec.theme)
    repairs: list[str] = []
    if not repair or inspection.passed:
        return BuildResult(data=data, report=report, inspection=inspection, repairs=repairs)

    working = spec
    for _pass in range(MAX_REPAIR_PASSES):
        by_slide: dict[int, set[str]] = {}
        for finding in inspection.findings:
            if finding.severity != "critical" and finding.category not in REPAIRABLE:
                continue
            if finding.category not in REPAIRABLE or finding.slide_index < 0:
                continue
            by_slide.setdefault(finding.slide_index, set()).add(finding.category)
        if not by_slide:
            break

        slides = list(working.slides)
        touched = False
        for index, categories in by_slide.items():
            if index >= len(slides):
                continue
            replacement, note = _repair_slide(slides[index], categories)
            if isinstance(replacement, _Unchanged):
                # Leave a healthy slide alone: no change is not a deletion.
                continue
            if replacement is None:
                del slides[index]
                touched = True
                repairs.append(f"slide {index + 1}: {note}")
                break  # indices shift after a removal; re-inspect
            slides[index] = replacement
            touched = True
            repairs.append(f"slide {index + 1}: {note}")
        if not touched:
            break
        working = working.model_copy(update={"slides": slides})
        try:
            data, report = render(
                working,
                theme_name=theme_name,
                footer_text=footer_text,
                allow_split=allow_split,
            )
        except Exception:  # noqa: BLE001 - a failed repair keeps the previous deck
            logger.warning("Repair render failed; keeping the previous deck", exc_info=True)
            break
        inspection = inspect_deck(data, theme_name=theme_name or working.theme)

    return BuildResult(data=data, report=report, inspection=inspection, repairs=repairs)
