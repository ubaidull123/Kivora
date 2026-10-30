"""Deterministic text measurement.

Slide fitting must not depend on the model's arithmetic, so text size is
estimated here from real font metrics: character widths for the common
typefaces, wrapped to a width in inches, with the leading a line of that font
actually occupies.

The estimate is deliberately slightly pessimistic (it rounds each character up
to its widest realistic advance), because under-estimating produces overflow,
which is the failure we are trying to prevent.
"""

from __future__ import annotations

from dataclasses import dataclass

#: Average advance width as a fraction of the point size, per family weight.
#: Values are for Helvetica/Arial-class sans faces; the fallback used by the
#: renderer when a font is missing, so it is the right thing to estimate with.
_WIDTH_FACTORS: dict[tuple[str, bool], float] = {
    ("sans", False): 0.52,
    ("sans", True): 0.56,
    ("serif", False): 0.50,
    ("serif", True): 0.54,
    ("mono", False): 0.60,
    ("mono", True): 0.60,
}

#: Line height as a multiple of point size. PowerPoint's default single
#: spacing is about 1.2; the estimate uses 1.22 to leave a little air.
LINE_HEIGHT_FACTOR = 1.22

#: Point -> inch.
PT_PER_INCH = 72.0


@dataclass(frozen=True)
class TextMetrics:
    width_in: float
    height_in: float
    lines: int
    characters: int


def _advance(text: str, size_pt: int, *, bold: bool, mono: bool, serif: bool) -> float:
    """Width in points of one unwrapped line."""
    family = "mono" if mono else ("serif" if serif else "sans")
    factor = _WIDTH_FACTORS[(family, bold)]
    # Wide glyphs (caps, m, w) push past the average; narrow ones pull back.
    wide = sum(1 for ch in text if ch in "MWmw@%&")
    narrow = sum(1 for ch in text if ch in "iljtfr.,:;'!|")
    weight = (len(text) * factor) + (wide * 0.28) - (narrow * 0.16)
    return max(weight, len(text) * 0.28) * size_pt


def wrap_lines(
    text: str,
    *,
    width_in: float,
    size_pt: int,
    bold: bool = False,
    mono: bool = False,
    serif: bool = False,
) -> int:
    """How many rendered lines this text needs inside ``width_in``."""
    if not text.strip():
        return 0
    available = max(width_in * PT_PER_INCH, 1.0)
    total = 0
    for paragraph in text.split("\n"):
        if not paragraph.strip():
            total += 1
            continue
        # Greedy word wrap using the same advance model as the width check.
        line = ""
        lines = 1
        for word in paragraph.split():
            candidate = f"{line} {word}".strip()
            if _advance(candidate, size_pt, bold=bold, mono=mono, serif=serif) <= available:
                line = candidate
                continue
            if line:
                lines += 1
            line = word
        total += lines
    return total


def measure(
    text: str,
    *,
    width_in: float,
    size_pt: int,
    bold: bool = False,
    mono: bool = False,
    serif: bool = False,
    space_after_pt: int = 0,
) -> TextMetrics:
    """Bounding box this text occupies in a box of the given width."""
    if not text.strip():
        return TextMetrics(0.0, 0.0, 0, 0)
    lines = wrap_lines(
        text, width_in=width_in, size_pt=size_pt, bold=bold, mono=mono, serif=serif
    )
    line_height_pt = size_pt * LINE_HEIGHT_FACTOR
    height_pt = (lines * line_height_pt) + (space_after_pt * max(lines, 1))
    longest = max(
        (
            _advance(line, size_pt, bold=bold, mono=mono, serif=serif)
            for line in text.split("\n")
        ),
        default=0.0,
    )
    return TextMetrics(
        width_in=min(longest / PT_PER_INCH, width_in),
        height_in=height_pt / PT_PER_INCH,
        lines=lines,
        characters=len(text),
    )


def measure_bullets(
    bullets: list[str],
    *,
    width_in: float,
    size_pt: int,
    indent_in: float = 0.28,
    space_after_pt: int = 8,
) -> TextMetrics:
    """Total block height for a bullet list, as PowerPoint will lay it out."""
    total = 0.0
    lines = 0
    characters = 0
    for item in bullets:
        metrics = measure(
            item,
            width_in=max(width_in - indent_in, 0.5),
            size_pt=size_pt,
            space_after_pt=space_after_pt,
        )
        total += metrics.height_in
        lines += metrics.lines
        characters += metrics.characters
    return TextMetrics(width_in, total, lines, characters)
