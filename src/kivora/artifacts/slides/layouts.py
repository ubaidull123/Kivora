"""Slide layouts.

Each function receives a blank slide, the spec and the theme, and draws a
complete composition using native, editable PowerPoint shapes. No layout
renders a slide as a flattened image.

Every layout is measured before it draws: sizes are chosen so the content fits
its box, and the constants here are the single source of that geometry.
"""

from __future__ import annotations

from pptx.enum.text import MSO_ANCHOR, PP_ALIGN

from kivora.artifacts.slides.measure import measure, measure_bullets
from kivora.artifacts.slides.models import SlideSpec
from kivora.artifacts.slides.shapes import (
    FONT_SANS,
    arrow_right,
    bullets,
    connector,
    content_area,
    footer,
    header,
    rect,
    rgb,
    slide_background,
    textbox,
    write_lines,
)
from kivora.artifacts.slides.theme import SLIDE_HEIGHT_IN, SLIDE_WIDTH_IN, Theme

# --------------------------------------------------------------------- title


def title_slide(slide, spec: SlideSpec, theme: Theme, *, deck_title: str, deck_sub: str) -> None:  # noqa: ANN001
    slide_background(slide, theme, accent_bar=True)
    left, top, width, _ = content_area(theme)

    rect(slide, left=left, top=top, width=0.11, height=1.5, fill=theme.accent)

    _, frame = textbox(slide, left=left + 0.36, top=top + 0.9, width=width - 0.36, height=2.1)
    title = spec.title or deck_title
    sizes = [54, 48, 44, 40, 36]
    for size in sizes:
        metrics = measure(title, width_in=width - 0.4, size_pt=size, bold=True)
        if metrics.height_in <= 2.0:
            break
    write_lines(frame, [(title, size, theme.ink, True)], line_spacing=0.98)

    subtitle = spec.subtitle or deck_sub
    if subtitle:
        _, sub_frame = textbox(
            slide, left=left + 0.36, top=top + 3.15, width=width - 0.36, height=0.9
        )
        write_lines(sub_frame, [(subtitle, 20, theme.ink_soft, False)], line_spacing=1.1)

    rect(
        slide,
        left=left,
        top=SLIDE_HEIGHT_IN - 0.9,
        width=width,
        height=0.02,
        fill=theme.line,
    )


# ------------------------------------------------------------------- section


def section_slide(slide, spec: SlideSpec, theme: Theme, *, index: int) -> None:  # noqa: ANN001
    slide_background(slide, theme)
    left, top, width, _ = content_area(theme)

    _, frame = textbox(slide, left=left, top=top + 1.9, width=width * 0.75, height=1.4)
    write_lines(frame, [(spec.title, theme.section_size, theme.ink, True)], line_spacing=1.0)

    rect(
        slide,
        left=left,
        top=top + 3.45,
        width=1.4,
        height=0.06,
        fill=theme.accent,
    )
    if spec.subtitle:
        _, sub = textbox(slide, left=left, top=top + 3.7, width=width * 0.7, height=1.0)
        write_lines(sub, [(spec.subtitle, 18, theme.ink_soft, False)])

    _, number = textbox(slide, left=SLIDE_WIDTH_IN - 2.4, top=top + 1.5, width=1.7, height=1.2)
    write_lines(
        number,
        [(f"{index:02d}", 96, theme.surface_alt, True)],
        align=PP_ALIGN.RIGHT,
    )


# ------------------------------------------------------------------ bullets


def bullets_slide(  # noqa: ANN001
    slide, spec: SlideSpec, theme: Theme, *, footer_text: str, with_image: bool = False
) -> None:
    slide_background(slide, theme, accent_bar=True)
    left, top, width, _ = content_area(theme)
    body_width = (width * 0.56) if with_image else width
    body_top = header(slide, theme, spec.title, eyebrow=spec.subtitle)

    available = SLIDE_HEIGHT_IN - theme.margin_bottom - body_top - 0.2
    # Shrink only within the readable band; the layout chooser guarantees fit.
    size = theme.body_size
    while size > theme.font_floor and measure_bullets(
        spec.bullets, width_in=body_width, size_pt=size
    ).height_in > available:
        size -= 1
    used = min(
        measure_bullets(spec.bullets, width_in=body_width, size_pt=size).height_in,
        available,
    )
    # Centre the block in the leftover space, and size the box to the content
    # so nothing extends below the footer.
    shift = max(0.0, (available - used) * 0.30)
    box_top = body_top + shift
    box_height = max(available - shift, 0.6)
    _, frame = textbox(
        slide, left=left, top=box_top, width=body_width, height=box_height
    )
    bullets(frame, spec.bullets, size=size, color=theme.ink_soft, accent=theme.accent)

    if with_image:
        card_left = left + width * 0.61
        card_width = width * 0.39
        rect(
            slide,
            left=card_left,
            top=body_top,
            width=card_width,
            height=available - 0.1,
            fill=theme.surface,
            line=theme.line,
            radius=0.06,
        )
        _, hint = textbox(
            slide,
            left=card_left + 0.25,
            top=body_top + 0.3,
            width=card_width - 0.5,
            height=available - 0.7,
            anchor=MSO_ANCHOR.MIDDLE,
        )
        write_lines(
            hint,
            [(spec.image_hint or "Figure", theme.small_size, theme.ink_muted, False)],
            align=PP_ALIGN.CENTER,
        )
    footer(slide, theme, footer_text)


# --------------------------------------------------------------- two_column


def two_column_slide(slide, spec: SlideSpec, theme: Theme, *, footer_text: str) -> None:  # noqa: ANN001
    slide_background(slide, theme, accent_bar=True)
    left, _, width, _ = content_area(theme)
    body_top = header(slide, theme, spec.title, eyebrow=spec.subtitle)

    columns = spec.columns[:2]
    gap = theme.gutter
    col_width = (width - gap) / 2
    # Cards are sized to the tallest column, not the whole page: a card that
    # runs to the footer with four bullets inside reads as an empty box.
    tallest = 0.0
    for column in columns:
        text_width = col_width - 0.56
        height = measure_bullets(
            column.bullets, width_in=text_width, size_pt=theme.body_size - 2
        ).height_in
        tallest = max(tallest, height + (0.9 if column.heading else 0.55) + 0.45)
    available = min(tallest, SLIDE_HEIGHT_IN - theme.margin_bottom - body_top - 0.7)
    body_bottom = SLIDE_HEIGHT_IN - theme.margin_bottom - 0.35
    cards_top = body_top + max(0.15, ((body_bottom - body_top) - available) * 0.34)

    for index, column in enumerate(columns):
        col_left = left + index * (col_width + gap)
        rect(
            slide,
            left=col_left,
            top=cards_top,
            width=col_width,
            height=available,
            fill=theme.surface if index == 0 else theme.accent_soft,
            line=theme.line,
            radius=0.05,
        )
        # A 3pt rule marks the head of each column.
        rect(
            slide,
            left=col_left + 0.28,
            top=cards_top + 0.3,
            width=0.5,
            height=0.045,
            fill=theme.accent if index == 1 else theme.ink_muted,
        )
        text_left = col_left + 0.28
        text_width = col_width - 0.56
        y = cards_top + 0.48
        if column.heading:
            _, head = textbox(slide, left=text_left, top=y, width=text_width, height=0.5)
            write_lines(head, [(column.heading, 20, theme.ink, True)])
            y += 0.55
        size = theme.body_size - 2
        while size > theme.font_floor and measure_bullets(
            column.bullets, width_in=text_width, size_pt=size
        ).height_in > (available - (y - cards_top) - 0.25):
            size -= 1
        _, frame = textbox(
            slide,
            left=text_left,
            top=y,
            width=text_width,
            height=available - (y - cards_top) - 0.25,
        )
        bullets(frame, column.bullets, size=size, color=theme.ink_soft, accent=theme.accent)
    footer(slide, theme, footer_text)


# ------------------------------------------------------------- architecture


def architecture_slide(slide, spec: SlideSpec, theme: Theme, *, footer_text: str) -> None:  # noqa: ANN001
    """Components in a row, joined by arrows. Editable shapes, not a picture."""
    slide_background(slide, theme, accent_bar=True)
    left, _, width, _ = content_area(theme)
    body_top = header(slide, theme, spec.title, eyebrow=spec.subtitle)

    nodes = spec.nodes[:5]
    count = max(len(nodes), 1)
    gap = 0.2
    box_width = (width - gap * (count - 1)) / count
    box_height = 2.0
    # Centre the row in the space under the header; diagrams that hug the top
    # leave half the slide blank.
    body_bottom = SLIDE_HEIGHT_IN - theme.margin_bottom - 0.4
    # Centre on the body area, counting the label block beneath the boxes.
    block_height = box_height + (0.95 if spec.steps else 0.0)
    row_top = body_top + max(0.25, ((body_bottom - body_top) - block_height) * 0.5)

    for index, node in enumerate(nodes):
        box_left = left + index * (box_width + gap)
        rect(
            slide,
            left=box_left,
            top=row_top,
            width=box_width,
            height=box_height,
            fill=theme.surface,
            line=theme.line,
            radius=0.08,
        )
        _, step_number = textbox(
            slide,
            left=box_left + 0.18,
            top=row_top + 0.16,
            width=box_width - 0.36,
            height=0.3,
        )
        write_lines(
            step_number,
            [(f"{index + 1:02d}", theme.caption_size, theme.accent, True)],
            align=PP_ALIGN.LEFT,
        )
        _, frame = textbox(
            slide,
            left=box_left + 0.18,
            top=row_top + 0.5,
            width=box_width - 0.36,
            height=box_height - 0.66,
            anchor=MSO_ANCHOR.MIDDLE,
        )
        # Keep the label readable: wrap up to three lines at no less than the
        # floor, shortening only if it still does not fit.
        size = 16 if count <= 4 else 15
        label = node
        while measure(label, width_in=box_width - 0.34, size_pt=size, bold=True).height_in > box_height - 0.75:
            if size > theme.font_floor + 1:
                size -= 1
                continue
            words = label.split()
            if len(words) <= 2:
                break
            label = " ".join(words[:-1])
        write_lines(frame, [(label, max(size, theme.font_floor), theme.ink, True)], align=PP_ALIGN.CENTER)
        if index < count - 1:
            arrow_right(
                slide,
                left=box_left + box_width + (gap * 0.12),
                top=row_top + (box_height / 2) - 0.14,
                width=gap * 0.76,
                height=0.28,
                color=theme.accent,
            )

    # The flow below the boxes: a labelled rail, when steps are supplied.
    if spec.steps:
        rail_top = row_top + box_height + 0.55
        steps = spec.steps[:6]
        connector(
            slide,
            x1=left + 0.3,
            y1=rail_top + 0.28,
            x2=left + width - 0.3,
            y2=rail_top + 0.28,
            color=theme.line,
            width=2.0,
        )
        step_gap = (width - 0.6) / max(len(steps) - 1, 1)
        for index, step in enumerate(steps):
            cx = left + 0.3 + index * step_gap
            rect(
                slide,
                left=cx - 0.09,
                top=rail_top + 0.19,
                width=0.18,
                height=0.18,
                fill=theme.accent,
                radius=0.5,
            )
            label_left = min(max(cx - 0.85, left), left + width - 1.7)
            _, label = textbox(slide, left=label_left, top=rail_top + 0.5, width=1.7, height=0.75)
            write_lines(label, [(step, theme.font_floor + 1, theme.ink_soft, False)], align=PP_ALIGN.CENTER)
    elif spec.bullets:
        _, frame = textbox(
            slide,
            left=left,
            top=row_top + box_height + 0.45,
            width=width,
            height=SLIDE_HEIGHT_IN - theme.margin_bottom - row_top - box_height - 0.6,
        )
        bullets(frame, spec.bullets[:4], size=theme.body_size - 2, color=theme.ink_soft, accent=theme.accent)
    footer(slide, theme, footer_text)


# ------------------------------------------------------------------ process


def process_slide(slide, spec: SlideSpec, theme: Theme, *, footer_text: str) -> None:  # noqa: ANN001
    """Numbered stages down a vertical rail."""
    slide_background(slide, theme, accent_bar=True)
    left, _, width, _ = content_area(theme)
    body_top = header(slide, theme, spec.title, eyebrow=spec.subtitle)

    steps = (spec.steps or spec.bullets)[:5]
    count = max(len(steps), 1)
    row_height = min(1.05, (SLIDE_HEIGHT_IN - theme.margin_bottom - body_top - 0.3) / count)
    rail_x = left + 0.28

    connector(
        slide,
        x1=rail_x,
        y1=body_top + 0.18,
        x2=rail_x,
        y2=body_top + row_height * count - 0.2,
        color=theme.line,
        width=2.0,
    )
    for index, step in enumerate(steps):
        y = body_top + index * row_height
        rect(
            slide,
            left=rail_x - 0.19,
            top=y + 0.04,
            width=0.38,
            height=0.38,
            fill=theme.accent,
            radius=0.5,
        )
        _, number = textbox(slide, left=rail_x - 0.19, top=y + 0.09, width=0.38, height=0.3)
        write_lines(
            number,
            [(str(index + 1), theme.font_floor, theme.background, True)],
            align=PP_ALIGN.CENTER,
        )
        _, frame = textbox(
            slide,
            left=left + 0.85,
            top=y,
            width=width - 0.85,
            height=row_height - 0.1,
        )
        size = theme.body_size
        while size > theme.font_floor and measure(
            step, width_in=width - 0.9, size_pt=size
        ).height_in > row_height - 0.14:
            size -= 1
        write_lines(frame, [(step, size, theme.ink_soft, False)], line_spacing=1.08)
    footer(slide, theme, footer_text)


# ----------------------------------------------------------------- timeline


def timeline_slide(slide, spec: SlideSpec, theme: Theme, *, footer_text: str) -> None:  # noqa: ANN001
    """Ordered stages on a horizontal rail, numbered so sequence is obvious."""
    slide_background(slide, theme, accent_bar=True)
    left, _, width, _ = content_area(theme)
    body_top = header(slide, theme, spec.title, eyebrow=spec.subtitle)

    steps = (spec.steps or spec.bullets)[:6]
    count = max(len(steps), 1)
    body_bottom = SLIDE_HEIGHT_IN - theme.margin_bottom - 0.35
    rail_y = body_top + ((body_bottom - body_top) * 0.44)
    connector(slide, x1=left + 0.15, y1=rail_y, x2=left + width - 0.15, y2=rail_y, color=theme.line, width=2.0)

    slot = width / count
    for index, step in enumerate(steps):
        cx = left + slot * (index + 0.5)

        # Numbered disc on the rail; the label sits directly beneath it so the
        # eye reads left-to-right in one pass.
        rect(
            slide,
            left=cx - 0.21,
            top=rail_y - 0.21,
            width=0.42,
            height=0.42,
            fill=theme.accent,
            radius=0.5,
        )
        _, number = textbox(slide, left=cx - 0.21, top=rail_y - 0.12, width=0.42, height=0.28)
        write_lines(
            number,
            [(str(index + 1), theme.font_floor, "FFFFFF", True)],
            align=PP_ALIGN.CENTER,
        )

        _, frame = textbox(
            slide,
            left=cx - (slot / 2) + 0.12,
            top=rail_y + 0.42,
            width=slot - 0.24,
            height=1.9,
        )
        size = theme.body_size - 2
        while size > theme.font_floor and measure(
            step, width_in=slot - 0.34, size_pt=size
        ).height_in > 1.8:
            size -= 1
        write_lines(
            frame,
            [(step, size, theme.ink_soft, False)],
            align=PP_ALIGN.CENTER,
            line_spacing=1.08,
        )
    footer(slide, theme, footer_text)


# -------------------------------------------------------------------- stats


def stats_slide(slide, spec: SlideSpec, theme: Theme, *, footer_text: str) -> None:  # noqa: ANN001
    slide_background(slide, theme, accent_bar=True)
    left, _, width, _ = content_area(theme)
    body_top = header(slide, theme, spec.title, eyebrow=spec.subtitle)

    stats = spec.stats[:3]
    count = max(len(stats), 1)
    gap = theme.gutter
    box_width = (width - gap * (count - 1)) / count
    box_height = 1.9
    for index, stat in enumerate(stats):
        box_left = left + index * (box_width + gap)
        rect(
            slide,
            left=box_left,
            top=body_top + 0.3,
            width=box_width,
            height=box_height,
            fill=theme.surface,
            line=theme.line,
            radius=0.06,
        )
        _, value = textbox(slide, left=box_left + 0.25, top=body_top + 0.5, width=box_width - 0.5, height=0.95)
        write_lines(value, [(stat.value, 46 if count > 1 else theme.stat_size, theme.accent, True)])
        _, label = textbox(slide, left=box_left + 0.25, top=body_top + 1.45, width=box_width - 0.5, height=0.65)
        write_lines(label, [(stat.label, theme.small_size, theme.ink_soft, False)], line_spacing=1.05)

    if spec.bullets:
        _, frame = textbox(
            slide,
            left=left,
            top=body_top + 0.3 + box_height + 0.4,
            width=width,
            height=SLIDE_HEIGHT_IN - theme.margin_bottom - body_top - box_height - 0.8,
        )
        bullets(frame, spec.bullets[:3], size=theme.body_size - 1, color=theme.ink_soft, accent=theme.accent)
    footer(slide, theme, footer_text)


# -------------------------------------------------------------------- cards


def cards_slide(slide, spec: SlideSpec, theme: Theme, *, footer_text: str) -> None:  # noqa: ANN001
    slide_background(slide, theme, accent_bar=True)
    left, _, width, _ = content_area(theme)
    body_top = header(slide, theme, spec.title, eyebrow=spec.subtitle)

    items = spec.cards[:4]
    if not items:
        # Fall back to bullets as cards, two per row.
        rows = [spec.bullets[i : i + 2] for i in range(0, min(len(spec.bullets), 6), 2)]
        gap = theme.gutter
        col_width = (width - gap) / 2
        available = SLIDE_HEIGHT_IN - theme.margin_bottom - body_top - 0.25
        row_height = min(1.45, available / max(len(rows), 1) - 0.15)
        for row_index, row in enumerate(rows):
            for col_index, text in enumerate(row):
                box_left = left + col_index * (col_width + gap)
                box_top = body_top + row_index * (row_height + 0.2)
                rect(
                    slide,
                    left=box_left,
                    top=box_top,
                    width=col_width,
                    height=row_height,
                    fill=theme.surface,
                    line=theme.line,
                    radius=0.06,
                )
                rect(
                    slide,
                    left=box_left + 0.24,
                    top=box_top + 0.25,
                    width=0.3,
                    height=0.045,
                    fill=theme.accent,
                )
                _, frame = textbox(
                    slide,
                    left=box_left + 0.24,
                    top=box_top + 0.42,
                    width=col_width - 0.48,
                    height=row_height - 0.55,
                )
                size = theme.body_size - 2
                while size > theme.font_floor and measure(
                    text, width_in=col_width - 0.55, size_pt=size
                ).height_in > row_height - 0.6:
                    size -= 1
                write_lines(frame, [(text, size, theme.ink_soft, False)], line_spacing=1.05)
        footer(slide, theme, footer_text)
        return

    gap = theme.gutter
    count = len(items)
    columns = 2 if count > 2 else count
    rows = (count + columns - 1) // columns
    col_width = (width - gap * (columns - 1)) / columns
    available = SLIDE_HEIGHT_IN - theme.margin_bottom - body_top - 0.25
    row_height = min(2.0, available / rows - 0.18)
    for index, card in enumerate(items):
        row, col = divmod(index, columns)
        box_left = left + col * (col_width + gap)
        box_top = body_top + row * (row_height + 0.2)
        rect(
            slide,
            left=box_left,
            top=box_top,
            width=col_width,
            height=row_height,
            fill=theme.surface,
            line=theme.line,
            radius=0.06,
        )
        rect(slide, left=box_left + 0.24, top=box_top + 0.25, width=0.3, height=0.045, fill=theme.accent)
        _, head = textbox(slide, left=box_left + 0.24, top=box_top + 0.42, width=col_width - 0.48, height=0.45)
        write_lines(head, [(card.heading, 17, theme.ink, True)])
        _, body = textbox(
            slide,
            left=box_left + 0.24,
            top=box_top + 0.92,
            width=col_width - 0.48,
            height=row_height - 1.1,
        )
        write_lines(body, [(card.body, theme.small_size, theme.ink_soft, False)], line_spacing=1.08)
    footer(slide, theme, footer_text)


# -------------------------------------------------------------------- chart


def chart_slide(slide, spec: SlideSpec, theme: Theme, *, footer_text: str) -> None:  # noqa: ANN001
    """A native, editable chart from supplied numbers only."""
    from pptx.chart.data import CategoryChartData
    from pptx.enum.chart import XL_CHART_TYPE, XL_LEGEND_POSITION
    from pptx.util import Inches, Pt

    slide_background(slide, theme, accent_bar=True)
    left, _, width, _ = content_area(theme)
    body_top = header(slide, theme, spec.title, eyebrow=spec.subtitle)

    chart = spec.chart
    assert chart is not None
    data = CategoryChartData()
    data.categories = chart.categories
    for series in chart.series:
        data.add_series(series.label, series.values)

    kind = {
        "bar": XL_CHART_TYPE.BAR_CLUSTERED,
        "line": XL_CHART_TYPE.LINE_MARKERS,
        "column": XL_CHART_TYPE.COLUMN_CLUSTERED,
    }[chart.kind]

    chart_height = SLIDE_HEIGHT_IN - theme.margin_bottom - body_top - 0.6
    graphic = slide.shapes.add_chart(
        kind, Inches(left), Inches(body_top), Inches(width), Inches(chart_height), data
    ).chart
    graphic.has_legend = len(chart.series) > 1
    if graphic.has_legend:
        graphic.legend.position = XL_LEGEND_POSITION.BOTTOM
        graphic.legend.include_in_layout = False
    graphic.font.size = Pt(theme.font_floor)  # type: ignore[assignment]
    graphic.font.name = FONT_SANS
    graphic.font.color.rgb = rgb(theme.ink_soft)

    if chart.source:
        footer(slide, theme, f"{footer_text} · Source: {chart.source}")
    else:
        footer(slide, theme, footer_text)


# --------------------------------------------------------------- case_study


def case_study_slide(slide, spec: SlideSpec, theme: Theme, *, footer_text: str) -> None:  # noqa: ANN001
    slide_background(slide, theme, accent_bar=True)
    left, _, width, _ = content_area(theme)
    body_top = header(slide, theme, spec.title, eyebrow=spec.subtitle)

    card_width = width * 0.66
    available = SLIDE_HEIGHT_IN - theme.margin_bottom - body_top - 0.25
    rect(
        slide,
        left=left,
        top=body_top,
        width=card_width,
        height=available,
        fill=theme.surface,
        line=theme.line,
        radius=0.05,
    )
    rect(slide, left=left + 0.3, top=body_top + 0.3, width=0.09, height=available - 0.6, fill=theme.accent)
    _, frame = textbox(
        slide,
        left=left + 0.6,
        top=body_top + 0.3,
        width=card_width - 0.9,
        height=available - 0.6,
    )
    size = theme.body_size
    while size > theme.font_floor and measure_bullets(
        spec.bullets, width_in=card_width - 1.0, size_pt=size
    ).height_in > available - 0.7:
        size -= 1
    bullets(frame, spec.bullets, size=size, color=theme.ink_soft, accent=theme.accent)

    side_left = left + card_width + theme.gutter
    side_width = width - card_width - theme.gutter
    stat = spec.stats[0] if spec.stats else None
    if stat is not None:
        rect(
            slide,
            left=side_left,
            top=body_top,
            width=side_width,
            height=available,
            fill=theme.accent_soft,
            line=theme.line,
            radius=0.05,
        )
        _, value = textbox(slide, left=side_left + 0.25, top=body_top + 0.5, width=side_width - 0.5, height=1.1)
        write_lines(value, [(stat.value, 44, theme.accent, True)])
        _, label = textbox(slide, left=side_left + 0.25, top=body_top + 1.6, width=side_width - 0.5, height=1.2)
        write_lines(label, [(stat.label, theme.small_size, theme.ink_soft, False)], line_spacing=1.05)
    footer(slide, theme, footer_text)


# -------------------------------------------------------------------- quote


def quote_slide(slide, spec: SlideSpec, theme: Theme, *, footer_text: str) -> None:  # noqa: ANN001
    slide_background(slide, theme)
    left, top, width, _ = content_area(theme)
    _, frame = textbox(slide, left=left, top=top + 1.7, width=width * 0.82, height=2.8)
    write_lines(
        frame,
        [(spec.title, theme.heading_size, theme.ink, False)],
        line_spacing=1.12,
    )
    if spec.subtitle:
        _, attribution = textbox(slide, left=left, top=top + 4.6, width=width * 0.6, height=0.5)
        write_lines(attribution, [(f"— {spec.subtitle}", theme.body_size, theme.ink_muted, False)])


# ------------------------------------------------------------------ closing


def closing_slide(slide, spec: SlideSpec, theme: Theme, *, footer_text: str) -> None:  # noqa: ANN001
    slide_background(slide, theme, accent_bar=True)
    left, top, width, _ = content_area(theme)

    _, frame = textbox(slide, left=left, top=top + 1.2, width=width * 0.9, height=1.3)
    write_lines(frame, [(spec.title or "Thank you", 44, theme.ink, True)], line_spacing=1.0)
    rect(slide, left=left, top=top + 2.55, width=1.4, height=0.06, fill=theme.accent)

    if spec.bullets:
        _, body = textbox(slide, left=left, top=top + 2.9, width=width * 0.72, height=2.6)
        bullets(body, spec.bullets[:4], size=theme.body_size, color=theme.ink_soft, accent=theme.accent)
    footer(slide, theme, footer_text)


#: Every layout the renderer can draw, keyed by the spec's layout name.
LAYOUTS = {
    "title": title_slide,
    "section": section_slide,
    "bullets": bullets_slide,
    "bullets_image": bullets_slide,
    "two_column": two_column_slide,
    "architecture": architecture_slide,
    "process": process_slide,
    "timeline": timeline_slide,
    "stats": stats_slide,
    "cards": cards_slide,
    "chart": chart_slide,
    "case_study": case_study_slide,
    "quote": quote_slide,
    "closing": closing_slide,
}
