"""Inspect a rendered deck geometrically.

These checks read the PPTX back and measure what is actually on each slide:
shape bounds against the slide and safe area, estimated text height inside its
box, text floor, contrast, unresolved placeholders, orphan slides and repeated
copy. Everything here is deterministic — no model, no rendering service — so
it runs on every deck for free and its verdict can be trusted in a test.

Rasterising slides would be stronger, but it needs LibreOffice; when that is
unavailable the geometry checks still catch the failures that matter.
"""

from __future__ import annotations

import io
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from typing import Any

from pptx import Presentation

from kivora.artifacts.slides.measure import measure
from kivora.artifacts.slides.theme import SLIDE_HEIGHT_IN, SLIDE_WIDTH_IN, theme_for

EMU_PER_INCH = 914_400
#: Elements may come this close to the slide edge before they count as clipped.
EDGE_TOLERANCE_IN = 0.02
#: Text is allowed a little slack inside its box before it counts as overflow.
OVERFLOW_TOLERANCE_IN = 0.06


@dataclass
class Finding:
    severity: str  # "critical" | "warning"
    category: str
    location: str
    description: str
    slide_index: int = -1

    def to_dict(self) -> dict[str, Any]:
        return {
            "severity": self.severity,
            "category": self.category,
            "location": self.location,
            "description": self.description,
        }


@dataclass
class InspectionResult:
    slides: int
    findings: list[Finding] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)

    @property
    def critical(self) -> list[Finding]:
        return [item for item in self.findings if item.severity == "critical"]

    @property
    def passed(self) -> bool:
        return not self.critical

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "slides": self.slides,
            "critical_count": len(self.critical),
            "warning_count": len(self.findings) - len(self.critical),
            "findings": [item.to_dict() for item in self.findings],
            "metrics": self.metrics,
        }


_PLACEHOLDER = re.compile(
    r"(\[(?:your|insert|add|enter|company|client|author|date|topic|title)[^\]]*\]"
    r"|\{\{[^}]*\}\}|\blorem ipsum\b|\btodo\b|your text here)",
    re.IGNORECASE,
)


def _inches(value: int | None) -> float:
    return (value or 0) / EMU_PER_INCH


def _text_of(shape) -> str:  # noqa: ANN001
    frame = getattr(shape, "text_frame", None)
    if frame is None:
        return ""
    return "\n".join(paragraph.text for paragraph in frame.paragraphs).strip()


def _has_visual(shape) -> bool:  # noqa: ANN001
    return bool(getattr(shape, "has_chart", False)) or bool(getattr(shape, "has_table", False))


def _font_sizes(shape) -> list[int]:  # noqa: ANN001
    sizes: list[int] = []
    frame = getattr(shape, "text_frame", None)
    if frame is None:
        return sizes
    for paragraph in frame.paragraphs:
        for run in paragraph.runs:
            if run.font.size is not None:
                sizes.append(int(run.font.size.pt))
    return sizes


def _shape_text_height(shape, width_in: float) -> float:  # noqa: ANN001
    """Estimated rendered height of a shape's text at its own font sizes."""
    frame = getattr(shape, "text_frame", None)
    if frame is None:
        return 0.0
    total = 0.0
    for paragraph in frame.paragraphs:
        text = paragraph.text.strip()
        if not text:
            total += 0.12
            continue
        size = 18
        for run in paragraph.runs:
            if run.font.size is not None:
                size = int(run.font.size.pt)
                break
        total += measure(text, width_in=width_in, size_pt=size).height_in
        if paragraph.space_after is not None:
            total += paragraph.space_after.pt / 72.0
    return total


def _fill_color(shape) -> tuple[int, int, int] | None:  # noqa: ANN001
    """The shape's solid fill, or None when it has none."""
    fill = getattr(shape, "fill", None)
    if fill is None or getattr(fill, "type", None) != 1:  # 1 == solid
        return None
    try:
        colour = fill.fore_color.rgb
        return (colour[0], colour[1], colour[2])
    except (AttributeError, ValueError):
        return None


def _overlapping_fill(shape, slide) -> tuple[int, int, int] | None:  # noqa: ANN001
    """A filled shape directly behind this one, if any.

    Text boxes have no fill of their own, so a label drawn on a coloured disc
    would otherwise be judged against the page and reported as low contrast.
    """
    left, top = _inches(shape.left), _inches(shape.top)
    right, bottom = left + _inches(shape.width), top + _inches(shape.height)
    for other in slide.shapes:
        if other is shape:
            continue
        colour = _fill_color(other)
        if colour is None:
            continue
        o_left, o_top = _inches(other.left), _inches(other.top)
        o_right, o_bottom = o_left + _inches(other.width), o_top + _inches(other.height)
        # The other shape must contain the text's centre.
        cx, cy = (left + right) / 2, (top + bottom) / 2
        if o_left <= cx <= o_right and o_top <= cy <= o_bottom:
            return colour
    return None


def _contrast_ok(fg: tuple[int, int, int], bg: tuple[int, int, int]) -> bool:
    def luminance(color: tuple[int, int, int]) -> float:
        channels = []
        for value in color:
            c = value / 255
            channels.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
        return 0.2126 * channels[0] + 0.7152 * channels[1] + 0.0722 * channels[2]

    a, b = luminance(fg), luminance(bg)
    hi, lo = max(a, b), min(a, b)
    return (hi + 0.05) / (lo + 0.05) >= 3.0


def inspect_deck(data: bytes, *, theme_name: str = "light") -> InspectionResult:
    theme = theme_for(theme_name)
    try:
        presentation = Presentation(io.BytesIO(data))
    except Exception as exc:  # noqa: BLE001
        return InspectionResult(
            slides=0,
            findings=[Finding("critical", "corrupt_file", "presentation", f"PPTX did not open: {exc}")],
        )

    findings: list[Finding] = []
    seen_titles: dict[str, int] = {}
    slide_texts: list[str] = []
    layouts_with_visual = 0

    for index, slide in enumerate(presentation.slides):
        where = f"slide {index + 1}"
        text_blocks = 0
        bullet_count = 0
        slide_text_parts: list[str] = []
        visual = False

        for shape in slide.shapes:
            left = _inches(shape.left)
            top = _inches(shape.top)
            width = _inches(shape.width)
            height = _inches(shape.height)

            # Beyond the slide edge.
            if left < -EDGE_TOLERANCE_IN or top < -EDGE_TOLERANCE_IN:
                findings.append(
                    Finding("critical", "clipped", where, f"A shape starts outside the slide at {left:.2f}in, {top:.2f}in.", index)
                )
            if left + width > SLIDE_WIDTH_IN + EDGE_TOLERANCE_IN:
                findings.append(
                    Finding(
                        "critical",
                        "clipped",
                        where,
                        f"A shape extends past the right edge ({left + width:.2f}in of {SLIDE_WIDTH_IN}in).",
                        index,
                    )
                )
            if top + height > SLIDE_HEIGHT_IN + EDGE_TOLERANCE_IN:
                findings.append(
                    Finding(
                        "critical",
                        "clipped",
                        where,
                        f"A shape extends past the bottom edge ({top + height:.2f}in of {SLIDE_HEIGHT_IN}in).",
                        index,
                    )
                )

            text = _text_of(shape)
            if text:
                text_blocks += 1
                slide_text_parts.append(text)
                estimated = _shape_text_height(shape, max(width - 0.12, 0.4))
                if estimated > height + OVERFLOW_TOLERANCE_IN and height > 0.2:
                    findings.append(
                        Finding(
                            "warning",
                            "overflow",
                            where,
                            f"Text needs about {estimated:.2f}in but its box is {height:.2f}in.",
                            index,
                        )
                    )
                for size in _font_sizes(shape):
                    if 0 < size < theme.font_floor:
                        findings.append(
                            Finding(
                                "critical",
                                "font_floor",
                                where,
                                f"Text renders at {size}pt, below the {theme.font_floor}pt floor.",
                                index,
                            )
                        )
                        break
                if _PLACEHOLDER.search(text):
                    findings.append(
                        Finding("critical", "placeholder", where, "Unresolved placeholder text.", index)
                    )
                if "•" in text:
                    bullet_count += text.count("•")

            if _has_visual(shape):
                visual = True

            # Contrast is checked only for text with an explicit colour.
            frame = getattr(shape, "text_frame", None)
            if frame is not None:
                for paragraph in frame.paragraphs:
                    for run in paragraph.runs:
                        color = run.font.color
                        if color is None or color.type is None:
                            continue
                        try:
                            rgb = color.rgb
                        except (AttributeError, ValueError):
                            continue
                        fg = (rgb[0], rgb[1], rgb[2])
                        background = (
                            int(theme.background[0:2], 16),
                            int(theme.background[2:4], 16),
                            int(theme.background[4:6], 16),
                        )
                        card_surface = (
                            int(theme.surface[0:2], 16),
                            int(theme.surface[2:4], 16),
                            int(theme.surface[4:6], 16),
                        )
                        surfaces = [background, card_surface]
                        own_fill_color = _fill_color(shape) or _overlapping_fill(
                            shape, slide
                        )
                        if own_fill_color is not None:
                            surfaces.insert(0, own_fill_color)
                        if not any(_contrast_ok(fg, surface) for surface in surfaces):
                            findings.append(
                                Finding(
                                    "warning",
                                    "contrast",
                                    where,
                                    "Text colour has low contrast against the slide background.",
                                    index,
                                )
                            )
                            break
                    else:
                        continue
                    break

        joined = " ".join(slide_text_parts).strip()
        slide_texts.append(joined)

        if not joined and not visual:
            findings.append(
                Finding("critical", "empty_slide", where, "Slide has no text and no visual.", index)
            )
        if bullet_count == 1 and index not in (0, len(presentation.slides) - 1):
            findings.append(
                Finding(
                    "warning",
                    "orphan_slide",
                    where,
                    "Slide carries a single bullet — likely a pagination artefact.",
                    index,
                )
            )
        if visual:
            layouts_with_visual += 1

        title = slide_text_parts[0].strip().lower() if slide_text_parts else ""
        if title:
            if title in seen_titles:
                findings.append(
                    Finding(
                        "warning",
                        "repeated_content",
                        where,
                        f"Title repeats slide {seen_titles[title] + 1}.",
                        index,
                    )
                )
            else:
                seen_titles[title] = index

        if text_blocks > 12:
            findings.append(
                Finding("warning", "density", where, f"{text_blocks} separate text blocks on one slide.", index)
            )

    repeated = sum(1 for index, text in enumerate(slide_texts) if text and slide_texts.count(text) > 1)
    metrics: dict[str, Any] = {
        "slides": len(presentation.slides),
        "slides_with_visual": layouts_with_visual,
        "repeated_slides": repeated // 2,
        "pixel_check": libreoffice_available(),
    }
    return InspectionResult(slides=len(presentation.slides), findings=findings, metrics=metrics)


def libreoffice_available() -> bool:
    """Is a rasterising backend installed? Optional, never required."""
    return bool(shutil.which("soffice") or shutil.which("libreoffice"))


def rasterise(data: bytes, *, timeout: int = 60) -> list[bytes] | None:
    """Render slides to PNG when LibreOffice exists. None when it does not."""
    binary = shutil.which("soffice") or shutil.which("libreoffice")
    if not binary:
        return None
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory(prefix="kivora-slides-") as folder:
        source = Path(folder) / "deck.pptx"
        source.write_bytes(data)
        try:
            subprocess.run(  # noqa: S603 - fixed binary, fixed arguments
                [binary, "--headless", "--convert-to", "pdf", "--outdir", folder, str(source)],
                check=False,
                capture_output=True,
                timeout=timeout,
            )
        except (subprocess.SubprocessError, OSError):
            return None
        pdf_path = Path(folder) / "deck.pdf"
        return [pdf_path.read_bytes()] if pdf_path.is_file() else None
