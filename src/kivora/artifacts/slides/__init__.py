"""Layout-aware presentation engine.

Pipeline: spec (models) -> deterministic layout choice -> native shapes
(layouts) -> render -> geometric inspection -> bounded repair.
"""

from kivora.artifacts.slides.builder import spec_from_legacy_slides, spec_from_markdown
from kivora.artifacts.slides.inspect import InspectionResult, inspect_deck
from kivora.artifacts.slides.models import (
    Card,
    ChartSeries,
    ChartSpec,
    Column,
    PresentationSpec,
    SlideSpec,
    Stat,
)
from kivora.artifacts.slides.pipeline import BuildResult, build
from kivora.artifacts.slides.render import RenderReport, SlideCountError, render
from kivora.artifacts.slides.theme import THEMES, Theme, theme_for

__all__ = [
    "BuildResult",
    "Card",
    "ChartSeries",
    "ChartSpec",
    "Column",
    "InspectionResult",
    "PresentationSpec",
    "RenderReport",
    "SlideCountError",
    "SlideSpec",
    "Stat",
    "THEMES",
    "Theme",
    "build",
    "inspect_deck",
    "render",
    "spec_from_legacy_slides",
    "spec_from_markdown",
    "theme_for",
]
