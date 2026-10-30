"""Build a presentation spec from Markdown.

The Work agent writes Markdown, so that is the most common input. This parser
reads its structure — headings, lists, bold labels, pipes, numbered steps — and
infers the layout each slide should use. It is deliberately conservative: it
only chooses a visual layout when the Markdown actually contains the shape for
it (a numbered sequence, a comparison table, a finite set of short items).
"""

from __future__ import annotations

import re

from kivora.artifacts.slides.models import (
    Card,
    ChartSeries,
    ChartSpec,
    Column,
    PresentationSpec,
    SlideSpec,
    Stat,
)
from kivora.artifacts.slides.text import clean_slide_text

_HEADING = re.compile(r"^(#{1,6})\s+(.*)$")
_BULLET = re.compile(r"^\s*(?:[-*+•]|\d{1,3}[.)])\s+(.*)$")
_STAT = re.compile(r"^(?P<value>[\d.,]+\s*(?:%|x|k|m|bn|b|ms|s|GB|MB)?)\s*[—–:-]\s*(?P<label>.+)$")
_COMPARE_WORDS = re.compile(r"\b(vs\.?|versus|compared (?:to|with)|difference between)\b", re.IGNORECASE)


def _sections(markdown: str) -> list[tuple[str, list[str]]]:
    sections: list[tuple[str, list[str]]] = []
    title = ""
    body: list[str] = []
    for raw in markdown.splitlines():
        match = _HEADING.match(raw)
        if match:
            if title or body:
                sections.append((title, body))
            title = clean_slide_text(match.group(2), limit=110)
            body = []
        else:
            body.append(raw)
    if title or body:
        sections.append((title, body))
    return sections


def _table_rows(lines: list[str]) -> list[list[str]]:
    rows = []
    for line in lines:
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [clean_slide_text(cell, limit=80) for cell in stripped.strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", cell or "-") for cell in cells):
            continue
        rows.append(cells)
    return rows


def _classify(title: str, lines: list[str]) -> SlideSpec:
    bullets_raw: list[str] = []
    raw_bullets: list[str] = []
    numbered: list[str] = []
    plain: list[str] = []
    rows: list[list[str]] = []

    for line in lines:
        stripped = line.strip()
        if not stripped:
            continue
        if stripped.startswith("|"):
            continue
        bullet = _BULLET.match(line)
        if bullet:
            raw_text = bullet.group(1).strip()
            text = clean_slide_text(raw_text, limit=150)
            if not text:
                continue
            if re.match(r"^\s*\d", line):
                numbered.append(text)
            else:
                bullets_raw.append(text)
                # Keep the original markup for structure detection below.
                raw_bullets.append(raw_text)
            continue
        plain.append(clean_slide_text(stripped, limit=160))
    rows = _table_rows(lines)

    notes = "\n".join(item for item in plain if item) [:1200]

    # A table with a header row is the strongest comparison signal.
    if rows and len(rows) >= 3 and len(rows[0]) == 2:
        heading = rows[0]
        columns = [
            Column(
                heading=heading[0] or "Option A",
                bullets=[row[0] for row in rows[1:] if row],
            ),
            Column(
                heading=heading[1] or "Option B",
                bullets=[row[1] for row in rows[1:] if len(row) > 1],
            ),
        ]
        return SlideSpec(layout="two_column", title=title, columns=columns, notes=notes)

    # "X vs Y" with two groups of bullets is a comparison too.
    if _COMPARE_WORDS.search(title) and len(bullets_raw) >= 4:
        half = len(bullets_raw) // 2
        return SlideSpec(
            layout="two_column",
            title=title,
            columns=[
                Column(heading="A", bullets=bullets_raw[:half]),
                Column(heading="B", bullets=bullets_raw[half:]),
            ],
            notes=notes,
        )

    # A numbered sequence is a process.
    if len(numbered) >= 3 and len(numbered) >= len(bullets_raw):
        return SlideSpec(layout="process", title=title, steps=numbered, notes=notes)

    # Short pipe-separated "value — label" lines are statistics.
    stats: list[Stat] = []
    for item in bullets_raw:
        match = _STAT.match(item.replace("—", "—"))
        if match and len(match.group("value")) <= 10:
            stats.append(Stat(value=match.group("value").strip(), label=match.group("label").strip()))
    if len(stats) >= 2:
        return SlideSpec(layout="stats", title=title, stats=stats[:3], notes=notes)

    # A short set of "**Label:** detail" bullets reads as feature cards.
    cards: list[Card] = []
    for item in raw_bullets or bullets_raw:
        card = re.match(r"^\*\*(?P<head>[^*]{2,48})\*\*[:：]?\s*(?P<body>.+)$", item)
        if card:
            cards.append(Card(heading=card.group("head").strip(), body=card.group("body").strip()))
    if len(cards) >= 3:
        return SlideSpec(layout="cards", title=title, cards=cards[:4], notes=notes)

    if len(bullets_raw) >= 3 and all(len(item) <= 26 for item in bullets_raw) and len(bullets_raw) <= 5:
        return SlideSpec(layout="architecture", title=title, nodes=bullets_raw, notes=notes)

    return SlideSpec(layout="bullets", title=title, bullets=bullets_raw or plain[:5], notes=notes)


def spec_from_markdown(
    markdown: str,
    *,
    title: str = "",
    subtitle: str = "",
    target_slides: int | None = None,
    theme: str = "light",
) -> PresentationSpec:
    sections = _sections(markdown)
    deck_title = title.strip()
    slides: list[SlideSpec] = []

    # The opening H1 is the deck's title, and whatever immediately follows it —
    # a "Subtitle:" line or a one-line tagline — is its subtitle, not slide
    # copy. Without this, the same text appears twice: once as the title slide
    # and again as a one-bullet content slide.
    if sections and sections[0][0] and not deck_title:
        deck_title = clean_slide_text(sections[0][0], limit=110)
    if sections and sections[0][1]:
        leading = [line.strip() for line in sections[0][1] if line.strip()]
        labelled = (
            re.match(
                r"^(?:subtitle|sub-title|tagline)\s*[:：]\s*(.+)$",
                leading[0],
                re.IGNORECASE,
            )
            if leading
            else None
        )
        if labelled or (leading and not leading[0].startswith(("-", "*", "|"))):
            if not subtitle:
                subtitle = clean_slide_text(
                    labelled.group(1) if labelled else leading[0], limit=120
                )
            leading = leading[1:] if len(leading) > 1 else []
        sections = [(sections[0][0], leading), *sections[1:]]

    # A Markdown file that opens with plain text instead of an H1.
    if sections and not sections[0][0]:
        preamble = [line.strip() for line in sections[0][1] if line.strip()]
        if preamble and not deck_title:
            deck_title = clean_slide_text(preamble[0], limit=110)
        sections = sections[1:]

    if deck_title:
        slides.append(
            SlideSpec(layout="title", title=deck_title, subtitle=subtitle)
        )
    seen_titles: set[str] = set()
    for section_title, lines in sections:
        body_lines = [line for line in lines if line.strip()]
        # A heading repeating the deck title, or carrying no body at all,
        # would render as a near-empty duplicate of the title slide.
        fingerprint = section_title.strip().lower()
        if not body_lines or (fingerprint and fingerprint in seen_titles) or (
            fingerprint and fingerprint == (deck_title or "").strip().lower()
        ):
            continue
        if fingerprint:
            seen_titles.add(fingerprint)
        slides.append(_classify(section_title, body_lines))

    if not slides and markdown.strip():
        slides.append(
            SlideSpec(
                layout="bullets",
                title=deck_title or "Overview",
                bullets=[line.strip() for line in markdown.splitlines() if line.strip()][:5],
            )
        )

    return PresentationSpec(
        title=deck_title or title or "Presentation",
        subtitle=subtitle,
        theme=theme,
        target_slides=target_slides,
        slides=slides,
    )


def spec_from_legacy_slides(slides: list[dict], *, title: str, target_slides: int | None = None) -> PresentationSpec:  # noqa: ANN001
    """Adapt the old flat Slide model into a spec, without losing content."""
    adapted: list[SlideSpec] = []
    for index, raw in enumerate(slides):
        layout = str(raw.get("layout") or "bullets")
        raw_title = str(raw.get("title") or "").strip()
        # Only an explicit "title" layout opens the deck. Inferring it from a
        # matching heading would silently drop every slide in a deck whose
        # titles were blank, and an empty deck is worse than a plain one.
        if index == 0 and layout == "title":
            adapted.append(
                SlideSpec(
                    layout="title",
                    title=raw_title or title,
                    subtitle=str(raw.get("subtitle") or ""),
                )
            )
            continue
        if layout == "two_column" and raw.get("columns"):
            columns = raw["columns"]
            adapted.append(
                SlideSpec(
                    layout="two_column",
                    title=str(raw.get("title") or ""),
                    columns=[
                        Column(heading="", bullets=list(group))
                        for group in columns[:2]
                    ],
                    notes=str(raw.get("notes") or ""),
                )
            )
            continue
        if layout == "stat" and raw.get("stat"):
            adapted.append(
                SlideSpec(
                    layout="stats",
                    title=str(raw.get("title") or ""),
                    stats=[Stat(value=str(raw["stat"]), label=str(raw.get("stat_label") or ""))],
                    bullets=list(raw.get("bullets") or [])[:2],
                    notes=str(raw.get("notes") or ""),
                )
            )
            continue
        adapted.append(
            SlideSpec(
                layout="title" if layout == "title" else "bullets",
                title=str(raw.get("title") or ""),
                subtitle=str(raw.get("subtitle") or ""),
                bullets=list(raw.get("bullets") or []),
                notes=str(raw.get("notes") or ""),
            )
        )
    return PresentationSpec(
        title=title or "Presentation", target_slides=target_slides, slides=adapted
    )


def chart_from_rows(
    *, title: str, categories: list[str], series: list[ChartSeries], unit: str = "", source: str = ""
) -> SlideSpec:
    """Build a chart slide from real numbers the caller supplied."""
    return SlideSpec(
        layout="chart",
        title=title,
        chart=ChartSpec(
            kind="column",
            categories=categories,
            series=series,
            unit=unit,
            source=source,
        ),
    )
