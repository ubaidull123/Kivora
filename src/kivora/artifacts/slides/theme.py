"""Deck theme: one place that defines every colour, size and margin.

The renderer reads only from here, so a theme change is a data change rather
than a hunt through layout functions. Sizes are in points and inches because
that is what python-pptx speaks.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Theme:
    name: str
    background: str
    surface: str
    surface_alt: str
    ink: str
    ink_soft: str
    ink_muted: str
    accent: str
    accent_soft: str
    line: str
    danger: str

    # Type scale (points).
    title_size: int = 40
    section_size: int = 46
    heading_size: int = 30
    body_size: int = 18
    small_size: int = 14
    caption_size: int = 12
    stat_size: int = 72
    #: Nothing may be smaller than this; the inspector enforces it.
    font_floor: int = 12

    # Geometry (inches, on a 13.333 x 7.5 widescreen slide).
    margin_x: float = 0.7
    margin_top: float = 0.55
    margin_bottom: float = 0.45
    title_height: float = 0.95
    gutter: float = 0.35


#: A calm, high-contrast light deck. Dark is available for a different mood.
LIGHT = Theme(
    name="light",
    background="FFFFFF",
    surface="F5F6F8",
    surface_alt="EBEDF1",
    ink="111318",
    ink_soft="3D4452",
    ink_muted="6B7280",
    accent="4F46E5",
    accent_soft="EEF0FF",
    line="D7DBE3",
    danger="B42318",
)

DARK = Theme(
    name="dark",
    background="0B0D11",
    surface="151922",
    surface_alt="1F2430",
    ink="F2F3F6",
    ink_soft="C3C8D2",
    ink_muted="8B93A1",
    accent="8985F5",
    accent_soft="24213F",
    line="2A2F3A",
    danger="FF7A70",
)

THEMES: dict[str, Theme] = {"light": LIGHT, "dark": DARK}

#: Widescreen 16:9, the default for every modern deck.
SLIDE_WIDTH_IN = 13.333
SLIDE_HEIGHT_IN = 7.5


def theme_for(name: str | None) -> Theme:
    return THEMES.get((name or "light").strip().lower(), LIGHT)
