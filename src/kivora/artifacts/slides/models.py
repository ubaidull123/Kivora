"""The presentation specification: what a deck *is*, before it is drawn.

The model produces this; the renderer consumes it. Nothing here knows about
coordinates, fonts or PowerPoint — which is what lets the same spec be
validated, measured, re-laid-out and repaired without another model call.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

SlideLayoutName = Literal[
    "title",
    "section",
    "bullets",
    "bullets_image",
    "two_column",
    "architecture",
    "process",
    "timeline",
    "stats",
    "cards",
    "chart",
    "case_study",
    "quote",
    "closing",
]

#: Layouts that place a list of short strings on a rail or arrow.
FLOW_LAYOUTS: frozenset[str] = frozenset({"architecture", "process", "timeline"})
#: Layouts whose main content is bullets.
TEXT_LAYOUTS: frozenset[str] = frozenset({"bullets", "bullets_image", "case_study"})


class Column(BaseModel):
    """One side of a comparison."""

    heading: str = ""
    bullets: list[str] = Field(default_factory=list)


class Stat(BaseModel):
    value: str
    label: str = ""


class Card(BaseModel):
    heading: str
    body: str = ""


class ChartSeries(BaseModel):
    label: str
    values: list[float] = Field(default_factory=list)


class ChartSpec(BaseModel):
    """A chart backed by numbers the caller supplied. Never invented."""

    kind: Literal["bar", "line", "column"] = "column"
    categories: list[str] = Field(default_factory=list)
    series: list[ChartSeries] = Field(default_factory=list)
    unit: str = ""
    source: str = ""


class SlideSpec(BaseModel):
    layout: SlideLayoutName = "bullets"
    title: str = ""
    subtitle: str = ""
    bullets: list[str] = Field(default_factory=list)
    columns: list[Column] = Field(default_factory=list)
    nodes: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    stats: list[Stat] = Field(default_factory=list)
    cards: list[Card] = Field(default_factory=list)
    chart: ChartSpec | None = None
    image_hint: str = ""
    notes: str = ""

    def is_empty(self) -> bool:
        return not any(
            [
                self.title.strip(),
                self.subtitle.strip(),
                self.bullets,
                self.columns,
                self.nodes,
                self.steps,
                self.stats,
                self.cards,
                self.chart,
            ]
        )


class PresentationSpec(BaseModel):
    """Everything the deck needs, decided before a single shape is drawn."""

    title: str = "Presentation"
    subtitle: str = ""
    audience: str = ""
    purpose: str = ""
    tone: str = ""
    theme: str = "light"
    #: What the deck should contain. The renderer honours it or fails loudly.
    target_slides: int | None = Field(default=None, ge=1, le=60)
    slides: list[SlideSpec] = Field(default_factory=list)

    def content_slides(self) -> list[SlideSpec]:
        return [item for item in self.slides if not item.is_empty()]
