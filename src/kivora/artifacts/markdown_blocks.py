"""Markdown helpers shared by the document adapters.

Models usually write Markdown even when they are asked for plain blocks. These
helpers turn that Markdown into real structure so DOCX, PDF, and PPTX files show
bold text, lists, tables, and links instead of literal ``**`` and ``#``.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse

from kivora.artifacts.types import Block, Plan, Slide

SAFE_LINK_SCHEMES = {"http", "https", "mailto"}
MAX_LIST_DEPTH = 3
DOCUMENT_FORMATS = {"md", "html", "docx", "pdf"}

# ---------------------------------------------------------------------------
# Inline parsing
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Run:
    text: str
    bold: bool = False
    italic: bool = False
    code: bool = False
    href: str | None = None


_INLINE = re.compile(
    r"(?P<fence>`+)(?P<code>.+?)(?P=fence)"
    r"|\[(?P<ltext>[^\]\n]+)\]\((?P<lurl>[^)\s]+)\)"
    r"|\*\*\*(?P<bi>[^\s*](?:.*?[^\s*])?)\*\*\*"
    r"|\*\*(?P<b>[^\s*](?:.*?[^\s*])?)\*\*"
    r"|(?<![\w_])__(?P<b2>[^\s_](?:.*?[^\s_])?)__(?![\w_])"
    r"|(?<![\w*])\*(?P<i>[^\s*](?:.*?[^\s*])?)\*(?![\w*])"
    r"|(?<![\w_])_(?P<i2>[^\s_](?:.*?[^\s_])?)_(?![\w_])",
    re.DOTALL,
)


def safe_href(url: str) -> str | None:
    """Return the URL only when its scheme is safe to put in a file."""
    cleaned = url.strip()
    scheme = urlparse(cleaned).scheme.lower()
    return cleaned if scheme in SAFE_LINK_SCHEMES else None


def parse_inline(
    text: str,
    *,
    bold: bool = False,
    italic: bool = False,
    href: str | None = None,
) -> list[Run]:
    """Split inline Markdown into styled runs. Unmatched markers stay as text."""
    runs: list[Run] = []
    position = 0
    for match in _INLINE.finditer(text):
        if match.start() > position:
            runs.append(Run(text[position : match.start()], bold, italic, False, href))
        position = match.end()
        if match.group("code") is not None:
            runs.append(Run(match.group("code").strip(), bold, italic, True, href))
        elif match.group("ltext") is not None:
            link = safe_href(match.group("lurl"))
            if link is None:
                runs.extend(parse_inline(match.group("ltext"), bold=bold, italic=italic))
            else:
                runs.extend(
                    parse_inline(match.group("ltext"), bold=bold, italic=italic, href=link)
                )
        elif match.group("bi") is not None:
            runs.extend(parse_inline(match.group("bi"), bold=True, italic=True, href=href))
        elif match.group("b") is not None or match.group("b2") is not None:
            inner = match.group("b") or match.group("b2")
            runs.extend(parse_inline(inner, bold=True, italic=italic, href=href))
        else:
            inner = match.group("i") or match.group("i2")
            runs.extend(parse_inline(inner, bold=bold, italic=True, href=href))
    if position < len(text):
        runs.append(Run(text[position:], bold, italic, False, href))
    return [run for run in runs if run.text]


def plain_text(text: str) -> str:
    """The text with inline Markdown markers removed."""
    return "".join(run.text for run in parse_inline(text))


# ---------------------------------------------------------------------------
# Block parsing
# ---------------------------------------------------------------------------

_HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
_FENCE = re.compile(r"^ {0,3}(```|~~~)[ \t]*([\w+#.-]*)[ \t]*$")
_LIST_ITEM = re.compile(r"^(?P<indent>[ \t]*)(?P<marker>[-*+•]|\d{1,3}[.)])[ \t]+(?P<text>.*)$")
_TABLE_ROW = re.compile(r"^\s*\|.*\|\s*$")
_TABLE_RULE = re.compile(r"^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$")
_RULE = re.compile(r"^ {0,3}([-*_])([ \t]*\1){2,}[ \t]*$")
_QUOTE = re.compile(r"^ {0,3}>[ \t]?(.*)$")
_CALLOUT_LABEL = re.compile(
    r"^\*{0,2}(note|tip|warning|important|caution|info|key takeaway)s?:?\*{0,2}:?\s+",
    re.IGNORECASE,
)
_BLOCK_SIGNS = re.compile(
    r"^ {0,3}(#{1,6}[ \t]+\S|[-*+•][ \t]+\S|\d{1,3}[.)][ \t]+\S|>|```|~~~|\|.*\|)",
    re.MULTILINE,
)

_TONES = {
    "note": "info",
    "info": "info",
    "tip": "tip",
    "key takeaway": "tip",
    "important": "warning",
    "warning": "warning",
    "caution": "warning",
}


def looks_like_block_markdown(text: str) -> bool:
    """True when a single paragraph holds headings, lists, tables, or fences."""
    return bool(_BLOCK_SIGNS.search(text))


def _split_row(line: str) -> list[str]:
    stripped = line.strip()
    if stripped.startswith("|"):
        stripped = stripped[1:]
    if stripped.endswith("|") and not stripped.endswith("\\|"):
        stripped = stripped[:-1]
    cells = re.split(r"(?<!\\)\|", stripped)
    return [cell.replace("\\|", "|").strip() for cell in cells]


def markdown_to_blocks(text: str) -> list[Block]:
    """Parse Markdown into plan blocks. Heading levels are kept as written."""
    lines = text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
    blocks: list[Block] = []
    paragraph: list[str] = []
    index = 0

    def flush_paragraph() -> None:
        if paragraph:
            blocks.append(Block(type="paragraph", text=" ".join(paragraph).strip()))
            paragraph.clear()

    while index < len(lines):
        line = lines[index]

        if not line.strip():
            flush_paragraph()
            index += 1
            continue

        fence = _FENCE.match(line)
        if fence:
            flush_paragraph()
            marker, language = fence.group(1), fence.group(2)
            code: list[str] = []
            index += 1
            while index < len(lines) and not lines[index].strip().startswith(marker):
                code.append(lines[index])
                index += 1
            index += 1
            if language.lower() == "mermaid":
                blocks.append(Block(type="mermaid", source="\n".join(code).strip("\n")))
            else:
                blocks.append(
                    Block(type="code", language=language, text="\n".join(code).strip("\n"))
                )
            continue

        heading = _HEADING.match(line)
        if heading:
            flush_paragraph()
            blocks.append(
                Block(type="heading", level=len(heading.group(1)), text=heading.group(2).strip())
            )
            index += 1
            continue

        if _RULE.match(line) and not _LIST_ITEM.match(line):
            flush_paragraph()
            index += 1
            continue

        if (
            _TABLE_ROW.match(line)
            and index + 1 < len(lines)
            and _TABLE_RULE.match(lines[index + 1])
        ):
            flush_paragraph()
            rows = [_split_row(line)]
            index += 2
            while index < len(lines) and _TABLE_ROW.match(lines[index]):
                rows.append(_split_row(lines[index]))
                index += 1
            width = max(len(row) for row in rows)
            blocks.append(
                Block(type="table", rows=[row + [""] * (width - len(row)) for row in rows])
            )
            continue

        if _QUOTE.match(line):
            flush_paragraph()
            quote: list[str] = []
            while index < len(lines) and _QUOTE.match(lines[index]):
                match = _QUOTE.match(lines[index])
                quote.append(match.group(1) if match else "")
                index += 1
            body = " ".join(part.strip() for part in quote if part.strip())
            tone = "info"
            label = _CALLOUT_LABEL.match(body)
            if label:
                tone = _TONES.get(label.group(1).lower(), "info")
                body = body[label.end() :]
            blocks.append(Block(type="callout", text=body.strip(), tone=tone))
            continue

        item = _LIST_ITEM.match(line)
        if item:
            flush_paragraph()
            index = _consume_list(lines, index, blocks)
            continue

        paragraph.append(line.strip())
        index += 1

    flush_paragraph()
    return blocks


def _consume_list(lines: list[str], index: int, blocks: list[Block]) -> int:
    first = _LIST_ITEM.match(lines[index])
    assert first is not None
    ordered = first.group("marker")[0].isdigit()
    items: list[str] = []
    depths: list[int] = []
    indents: list[int] = []

    while index < len(lines):
        line = lines[index]
        if not line.strip():
            # A blank line ends the list unless another item follows directly.
            lookahead = index + 1
            if lookahead < len(lines) and _LIST_ITEM.match(lines[lookahead]):
                index += 1
                continue
            break
        match = _LIST_ITEM.match(line)
        if match:
            width = len(match.group("indent").replace("\t", "    "))
            while indents and width < indents[-1]:
                indents.pop()
            if not indents or width > indents[-1]:
                indents.append(width)
            depth = min(len(indents) - 1, MAX_LIST_DEPTH)
            if depth == 0 and match.group("marker")[0].isdigit() != ordered:
                # A top-level bullet list followed by a numbered list (or the
                # reverse) is two lists, not one.
                break
            items.append(match.group("text").strip())
            depths.append(depth)
            index += 1
            continue
        if line.startswith((" ", "\t")) and items:
            items[-1] = f"{items[-1]} {line.strip()}"
            index += 1
            continue
        break

    blocks.append(
        Block(
            type="list",
            ordered=ordered,
            items=items,
            depths=depths if any(depths) else [],
        )
    )
    return index


def document_from_markdown(text: str) -> tuple[str, list[Block]]:
    """Return ``(title, blocks)`` with heading levels normalized to start at 1.

    A single leading ``#`` heading becomes the title. Remaining headings are
    shifted so the top section level is 1.
    """
    blocks = markdown_to_blocks(text)
    title = ""
    top_level_count = sum(
        1 for block in blocks if block.type == "heading" and block.level == 1
    )
    if (
        blocks
        and blocks[0].type == "heading"
        and blocks[0].level == 1
        and top_level_count == 1
    ):
        title = plain_text(blocks[0].text)
        blocks = blocks[1:]
    return title, normalize_heading_levels(blocks)


def normalize_heading_levels(blocks: list[Block]) -> list[Block]:
    levels = [block.level for block in blocks if block.type == "heading"]
    if not levels:
        return blocks
    shift = min(levels) - 1
    if shift <= 0:
        return [
            block.model_copy(update={"level": min(block.level, 4)})
            if block.type == "heading"
            else block
            for block in blocks
        ]
    return [
        block.model_copy(update={"level": max(1, min(block.level - shift, 4))})
        if block.type == "heading"
        else block
        for block in blocks
    ]


_LEADING_MARKER = re.compile(r"^\s*(?:[-*+•]|\d{1,3}[.)])\s+")


def normalize_blocks(blocks: list[Block]) -> list[Block]:
    """Repair the common ways models smuggle Markdown into plain blocks."""
    result: list[Block] = []
    for block in blocks:
        if block.type == "paragraph" and looks_like_block_markdown(block.text):
            expanded = markdown_to_blocks(block.text)
            if expanded:
                result.extend(expanded)
                continue
        if block.type == "heading":
            text = re.sub(r"^\s*#{1,6}\s+", "", block.text).strip()
            result.append(block.model_copy(update={"text": text or block.text}))
            continue
        if block.type == "list":
            aligned = len(block.depths) == len(block.items)
            items = []
            depths = []
            for position, item in enumerate(block.items):
                cleaned = _LEADING_MARKER.sub("", item).strip()
                if cleaned:
                    items.append(cleaned)
                    depths.append(block.depths[position] if aligned else 0)
            if not items:
                continue
            result.append(
                block.model_copy(
                    update={"items": items, "depths": depths if any(depths) else []}
                )
            )
            continue
        if block.type == "paragraph" and not block.text.strip():
            continue
        result.append(block)
    return result


def prepare_plan(plan: Plan) -> Plan:
    """Normalize a plan before rendering. Only document formats are changed."""
    if plan.format not in DOCUMENT_FORMATS or not plan.blocks:
        return plan
    return plan.model_copy(update={"blocks": normalize_blocks(plan.blocks)})


# ---------------------------------------------------------------------------
# Slides
# ---------------------------------------------------------------------------

MAX_SLIDE_BULLETS = 6


def markdown_to_slides(text: str, title: str) -> list[Slide]:
    """Build a deck: a title slide, then one slide per section heading."""
    _doc_title, blocks = document_from_markdown(text)
    slides: list[Slide] = []
    current_title: str | None = None
    bullets: list[str] = []

    def flush() -> None:
        nonlocal bullets
        if current_title is None and not bullets:
            return
        heading = current_title or title
        for start in range(0, max(len(bullets), 1), MAX_SLIDE_BULLETS):
            chunk = bullets[start : start + MAX_SLIDE_BULLETS]
            suffix = " (cont.)" if start else ""
            slides.append(Slide(title=f"{heading}{suffix}", bullets=chunk))
        bullets = []

    for block in blocks:
        if block.type == "heading":
            flush()
            current_title = plain_text(block.text)
        elif block.type == "list":
            bullets.extend(item for item in block.items if item.strip())
        elif block.type in {"paragraph", "callout"} and block.text.strip():
            bullets.append(block.text.strip()[:240])
        elif block.type == "table" and block.rows:
            bullets.extend(" · ".join(row) for row in block.rows[1:6])
    flush()
    if slides and slides[0].title != title:
        slides.insert(0, Slide(title=title, bullets=["Generated locally by Kivora."]))
    return slides
