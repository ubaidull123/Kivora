"""Text sanitisers and content-quality guards.

Two failure modes from the old pipeline are fixed here, both deterministically:

* unfinished template text ("[Your Name]", "[Date]") reaching a slide;
* content that is a paragraph pasted into a box rather than slide copy.
"""

from __future__ import annotations

import re

#: Bracketed template text. Genuine prose rarely wraps a whole bracket in a
#: capitalised placeholder, so these are safe to drop.
_TEMPLATE_PATTERNS = (
    re.compile(r"\[(?:your|insert|add|enter|company|client|author|name|date|"
               r"title|topic|subject|placeholder|todo|xxx|tbd)[^\]]*\]", re.IGNORECASE),
    re.compile(r"\bTODO\b[:\s]?", re.IGNORECASE),
    re.compile(r"\b(?:lorem ipsum|your text here|add details here)\b", re.IGNORECASE),
    re.compile(r"\{\{[^}]*\}\}"),
    re.compile(r"<(?:your|insert|placeholder)[^>]*>", re.IGNORECASE),
)

#: Models sometimes echo a labelling prefix into slide copy.
_LABEL_PREFIX = re.compile(
    r"^(?:slide\s*\d+\s*[:\-–]\s*|bullet\s*\d+\s*[:\-–]\s*|title\s*[:\-–]\s*)",
    re.IGNORECASE,
)

_LEADING_MARKER = re.compile(r"^\s*(?:[-*+•·]|\d{1,3}[.)])\s+")


def strip_placeholders(text: str) -> str:
    """Remove template brackets and their contents."""
    cleaned = text
    for pattern in _TEMPLATE_PATTERNS:
        cleaned = pattern.sub("", cleaned)
    return re.sub(r"\s{2,}", " ", cleaned).strip()


def clean_slide_text(text: str, *, limit: int = 0) -> str:
    """Normalise one piece of slide copy."""
    cleaned = strip_placeholders(text)
    cleaned = _LEADING_MARKER.sub("", cleaned)
    cleaned = _LABEL_PREFIX.sub("", cleaned)
    cleaned = cleaned.replace("**", "").replace("__", "")
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" -–—:;,.")
    if limit and len(cleaned) > limit:
        cut = cleaned[:limit].rsplit(" ", 1)[0]
        cleaned = (cut or cleaned[:limit]).rstrip(",;:") + "…"
    return cleaned


def sentence_count(text: str) -> int:
    return len([part for part in re.split(r"[.!?]+\s", text.strip()) if part.strip()])


def looks_like_paragraph(text: str, *, max_chars: int = 200) -> bool:
    """True when a 'bullet' is really prose (too long, too many sentences)."""
    return len(text) > max_chars or sentence_count(text) > 2


def bulletise(
    bullets: list[str], *, max_items: int = 5, max_chars: int = 150
) -> list[str]:
    """Turn a ragged list into slide copy: dedupe, trim, cap.

    A paragraph is split at sentence boundaries rather than truncated, so the
    information survives even when the model ignored the copy guidance.
    """
    expanded: list[str] = []
    for raw in bullets:
        text = clean_slide_text(raw, limit=0)
        if not text:
            continue
        if looks_like_paragraph(text):
            parts = [
                clean_slide_text(part, limit=max_chars)
                for part in re.split(r"(?<=[.!?])\s+", text)
                if part.strip()
            ]
            expanded.extend(parts)
        else:
            expanded.append(clean_slide_text(text, limit=max_chars))

    seen: set[str] = set()
    result: list[str] = []
    for item in expanded:
        if not item:
            continue
        fingerprint = re.sub(r"\W+", "", item.lower())[:80]
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        result.append(item)
        if len(result) >= max_items:
            break
    return result


def is_repetitive(items: list[str], *, threshold: float = 0.82) -> bool:
    """Do two bullets say almost the same thing?"""
    def tokens(item: str) -> set[str]:
        return {word for word in re.findall(r"[a-z]{3,}", item.lower())}

    sets = [tokens(item) for item in items if item.strip()]
    for left in range(len(sets)):
        for right in range(left + 1, len(sets)):
            a, b = sets[left], sets[right]
            if not a or not b:
                continue
            overlap = len(a & b) / len(a | b)
            if overlap >= threshold:
                return True
    return False
