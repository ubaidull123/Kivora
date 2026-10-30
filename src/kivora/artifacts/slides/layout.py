"""Choose the layout that fits the content — deterministically.

The model proposes a layout, but a cheap model's proposal is often wrong: a
five-line paragraph aimed at a two-column comparison, a list of process steps
aimed at bullets. This module decides in code, using the content's shape, and
it is the single authority the renderer trusts.

Ranking, not exclusion: the model's proposal wins when the content fits it,
otherwise the best-fitting alternative is used. A layout that cannot hold the
content is never chosen, which is what stops the renderer from silently
overflowing into a continuation slide.
"""

from __future__ import annotations

from dataclasses import dataclass

from kivora.artifacts.slides.measure import measure_bullets
from kivora.artifacts.slides.models import SlideSpec
from kivora.artifacts.slides.theme import Theme

#: How many bullets a single text slide can hold at the readable minimum.
MAX_BULLET_LINES = 12


def _bullet_lines(spec: SlideSpec, width_in: float, size_pt: int) -> int:
    return measure_bullets(spec.bullets, width_in=width_in, size_pt=size_pt).lines


@dataclass(frozen=True)
class LayoutDecision:
    layout: str
    reason: str


def _fits_bullets(spec: SlideSpec, content_width: float, theme: Theme) -> bool:
    if not spec.bullets:
        return False
    return _bullet_lines(spec, content_width, theme.body_size) <= MAX_BULLET_LINES


def choose_layout(spec: SlideSpec, theme: Theme, content_width: float) -> LayoutDecision:
    """The best layout for this content, given what it actually contains."""
    proposed = spec.layout

    # Structural content dictates its own layout regardless of the proposal.
    if spec.chart and spec.chart.categories and spec.chart.series:
        return LayoutDecision("chart", "supplied data with categories")
    if spec.columns and len(spec.columns) >= 2:
        return LayoutDecision("two_column", "two comparable groups")
    if spec.stats:
        if len(spec.stats) >= 2:
            return LayoutDecision("stats", "multiple verified figures")
        return LayoutDecision("stats", "one headline figure")
    if spec.cards:
        return LayoutDecision("cards", "grouped short items")
    if spec.nodes and len(spec.nodes) >= 2:
        return LayoutDecision("architecture", "components with labels")
    if spec.steps and len(spec.steps) >= 2:
        return LayoutDecision("timeline", "ordered stages")
    if spec.layout in {"title", "section", "closing", "quote"}:
        return LayoutDecision(proposed, "structural slide")

    if _fits_bullets(spec, content_width, theme):
        if spec.image_hint and proposed == "bullets_image":
            return LayoutDecision("bullets_image", "text with a figure")
        return LayoutDecision("bullets", "short bullet list")

    # Bullets that do not fit a text slide: fall back to the layout that gives
    # the most room rather than spawning a continuation slide.
    if len(spec.bullets) >= 7:
        pairs = spec.bullets[::2]
        rest = spec.bullets[1::2]
        if len(pairs) >= 2 and len(rest) >= 2:
            return LayoutDecision("two_column", "long list split into balanced columns")
    if spec.bullets:
        return LayoutDecision("cards", "dense bullets as cards")
    if proposed == "chart":
        # A chart asked for without data would draw an empty frame.
        return LayoutDecision("bullets", "no data supplied for a chart")
    return LayoutDecision(proposed, "nothing to reflow")


def paginate(
    spec: SlideSpec,
    theme: Theme,
    content_width: float,
    *,
    allow_split: bool = False,
) -> list[SlideSpec]:
    """Keep one slide unless the content genuinely cannot fit.

    The old pipeline split at a fixed six bullets, which produced orphan
    "(cont.)" slides holding a single line. Here a slide is only ever split
    when the content exceeds the readable capacity *and* the caller allows it.
    """
    decision = choose_layout(spec, theme, content_width)
    if decision.layout not in {"bullets", "bullets_image"}:
        return [spec]
    lines = _bullet_lines(spec, content_width, theme.body_size)
    if lines <= MAX_BULLET_LINES or not allow_split or len(spec.bullets) < 8:
        return [spec]

    # Balanced halves; never a one- or two-line tail.
    half = (len(spec.bullets) + 1) // 2
    head = spec.model_copy(update={"bullets": spec.bullets[:half], "title": spec.title})
    tail = spec.model_copy(
        update={
            "bullets": spec.bullets[half:],
            "title": f"{spec.title} (continued)",
            "notes": "",
        }
    )
    return [head, tail]
