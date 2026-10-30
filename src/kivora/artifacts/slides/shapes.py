"""Shape primitives shared by every layout.

All geometry goes through these helpers so margins, type sizes and colour
usage stay consistent across the deck, and so a layout cannot accidentally
place something outside the safe area.
"""

from __future__ import annotations

from collections.abc import Iterable

from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Inches, Pt

from kivora.artifacts.slides.theme import SLIDE_HEIGHT_IN, SLIDE_WIDTH_IN, Theme

FONT_SANS = "Arial"
FONT_SERIF = "Georgia"
FONT_MONO = "Consolas"


def rgb(hex_value: str) -> RGBColor:
    value = hex_value.strip().lstrip("#")
    return RGBColor.from_string(value.upper())


def add_font(run, *, size: int, color: str, bold: bool = False, font: str = FONT_SANS) -> None:  # noqa: ANN001
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = rgb(color)
    run.font.name = font


def textbox(
    slide,  # noqa: ANN001
    *,
    left: float,
    top: float,
    width: float,
    height: float,
    anchor: MSO_ANCHOR = MSO_ANCHOR.TOP,
    wrap: bool = True,
):
    box = slide.shapes.add_textbox(Inches(left), Inches(top), Inches(width), Inches(height))
    frame = box.text_frame
    frame.word_wrap = wrap
    frame.vertical_anchor = anchor
    frame.margin_left = Emu(0)
    frame.margin_right = Emu(0)
    frame.margin_top = Emu(0)
    frame.margin_bottom = Emu(0)
    return box, frame


def write_lines(
    frame,  # noqa: ANN001
    lines: Iterable[tuple[str, int, str, bool]],
    *,
    align: PP_ALIGN = PP_ALIGN.LEFT,
    space_after: int = 6,
    line_spacing: float = 1.05,
) -> None:
    """Write (text, size, colour, bold) lines into a frame."""
    first = True
    for text, size, color, bold in lines:
        paragraph = frame.paragraphs[0] if first else frame.add_paragraph()
        first = False
        paragraph.alignment = align
        paragraph.space_after = Pt(space_after)
        paragraph.line_spacing = line_spacing
        run = paragraph.add_run()
        run.text = text
        add_font(run, size=size, color=color, bold=bold)


def bullets(
    frame,  # noqa: ANN001
    items: list[str],
    *,
    size: int,
    color: str,
    accent: str,
    space_after: int = 10,
) -> None:
    """A bulleted list with a coloured dot, readable at any length."""
    first = True
    for item in items:
        paragraph = frame.paragraphs[0] if first else frame.add_paragraph()
        first = False
        paragraph.space_after = Pt(space_after)
        paragraph.line_spacing = 1.08
        marker = paragraph.add_run()
        marker.text = "•  "
        add_font(marker, size=size, color=accent, bold=True)
        run = paragraph.add_run()
        run.text = item
        add_font(run, size=size, color=color)


def rect(
    slide,  # noqa: ANN001
    *,
    left: float,
    top: float,
    width: float,
    height: float,
    fill: str | None,
    line: str | None = None,
    radius: float | None = None,
    line_width: float = 1.0,
):  # noqa: ANN201
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE
    shape = slide.shapes.add_shape(
        shape_type, Inches(left), Inches(top), Inches(width), Inches(height)
    )
    if radius is not None:
        shape.adjustments[0] = radius
    if fill is None:
        shape.fill.background()
    else:
        shape.fill.solid()
        shape.fill.fore_color.rgb = rgb(fill)
    if line is None:
        shape.line.fill.background()
    else:
        shape.line.color.rgb = rgb(line)
        shape.line.width = Pt(line_width)
    shape.shadow.inherit = False
    if shape.has_text_frame:
        shape.text_frame.word_wrap = True
    return shape


def connector(slide, *, x1: float, y1: float, x2: float, y2: float, color: str, width: float = 1.5):  # noqa: ANN001, ANN201
    line = slide.shapes.add_connector(1, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    line.line.color.rgb = rgb(color)
    line.line.width = Pt(width)
    return line


def arrow_right(slide, *, left: float, top: float, width: float, height: float, color: str):  # noqa: ANN001, ANN201
    shape = slide.shapes.add_shape(
        MSO_SHAPE.RIGHT_ARROW, Inches(left), Inches(top), Inches(width), Inches(height)
    )
    shape.fill.solid()
    shape.fill.fore_color.rgb = rgb(color)
    shape.line.fill.background()
    shape.shadow.inherit = False
    return shape


def slide_background(slide, theme: Theme, *, accent_bar: bool = False) -> None:  # noqa: ANN001
    """Paint the canvas and an optional accent rule at the top."""
    background = slide.background
    background.fill.solid()
    background.fill.fore_color.rgb = rgb(theme.background)
    if accent_bar:
        rect(
            slide,
            left=0,
            top=0,
            width=SLIDE_WIDTH_IN,
            height=0.09,
            fill=theme.accent,
        )


def content_area(theme: Theme) -> tuple[float, float, float, float]:
    """left, top, width, height of the area a layout may use."""
    left = theme.margin_x
    width = SLIDE_WIDTH_IN - (theme.margin_x * 2)
    top = theme.margin_top
    height = SLIDE_HEIGHT_IN - theme.margin_top - theme.margin_bottom
    return left, top, width, height


def header(
    slide,  # noqa: ANN001
    theme: Theme,
    title: str,
    *,
    eyebrow: str = "",
    top: float | None = None,
    width: float | None = None,
) -> float:
    """Draw the standard slide header and return the y of the content below."""
    left, area_top, area_width, _ = content_area(theme)
    top = area_top if top is None else top
    width = area_width if width is None else width

    y = top
    if eyebrow:
        _, frame = textbox(slide, left=left, top=y, width=width, height=0.3)
        write_lines(frame, [(eyebrow.upper(), theme.caption_size, theme.accent, True)])
        y += 0.32

    _, frame = textbox(slide, left=left, top=y, width=width, height=theme.title_height)
    write_lines(frame, [(title, theme.heading_size, theme.ink, True)], line_spacing=1.0)
    y += 0.72

    rule = rect(
        slide,
        left=left,
        top=y,
        width=0.9,
        height=0.045,
        fill=theme.accent,
    )
    del rule
    return y + 0.24


def footer(slide, theme: Theme, text: str) -> None:  # noqa: ANN001
    if not text.strip():
        return
    left, _, width, _ = content_area(theme)
    _, frame = textbox(
        slide,
        left=left,
        top=SLIDE_HEIGHT_IN - theme.margin_bottom - 0.05,
        width=width,
        height=0.28,
    )
    write_lines(frame, [(text, theme.caption_size, theme.ink_muted, False)])
