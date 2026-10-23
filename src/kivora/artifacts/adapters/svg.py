from __future__ import annotations

import textwrap
from xml.sax.saxutils import escape

from defusedxml import ElementTree

from kivora.artifacts.types import (
    ArtifactValidationError,
    Plan,
    ValidationResult,
)


def validate_svg(data: bytes, min_bytes: int = 100) -> ValidationResult:
    errors: list[str] = []
    if len(data) < min_bytes:
        errors.append("SVG is too small to be a real diagram")

    lowered = data.lower()
    if b"<script" in lowered:
        errors.append("SVG contains a script tag")

    try:
        root = ElementTree.fromstring(data)
    except Exception as exc:  # noqa: BLE001
        return ValidationResult(ok=False, errors=[f"SVG did not parse: {exc}"])

    if not root.tag.endswith("svg"):
        errors.append("SVG root element is missing")
    if "viewBox" not in root.attrib:
        errors.append("SVG is missing a viewBox")
    for element in root.iter():
        if any(name.lower().startswith("on") for name in element.attrib):
            errors.append("SVG contains an inline event handler")
            break

    return ValidationResult(
        ok=not errors,
        details={
            "bytes": len(data),
            "width": root.attrib.get("width", ""),
            "height": root.attrib.get("height", ""),
            "elements": sum(1 for _ in root.iter()),
        },
        errors=errors,
    )


class SvgAdapter:
    format = "svg"
    extension = ".svg"
    mime = "image/svg+xml"
    label = "SVG image"

    def generate(self, plan: Plan) -> bytes:
        lines: list[tuple[str, int, str, str]] = [
            (plan.title or "Untitled", 28, "700", "#0F172A")
        ]
        for block in plan.blocks:
            if block.type == "heading":
                lines.append((block.text, 20, "600", "#0F172A"))
            elif block.type == "paragraph":
                lines.extend(
                    (part, 14, "400", "#334155")
                    for part in textwrap.wrap(block.text, width=88)
                )
            elif block.type == "list":
                for item in block.items:
                    lines.extend(
                        (f"• {part}", 14, "400", "#334155")
                        for part in textwrap.wrap(item, width=84)
                    )
            elif block.type == "code":
                lines.extend(
                    (part, 12, "400", "#334155")
                    for part in textwrap.wrap(block.text, width=96) or [block.text]
                )
            elif block.type == "table":
                for row in block.rows:
                    lines.append((" | ".join(row), 13, "400", "#334155"))

        height = max(240, 80 + (len(lines) * 26) + 30)
        body: list[str] = [
            '<rect width="900" height="100%" fill="#FAFAF7"/>',
        ]
        y = 50
        for text, size, weight, color in lines:
            body.append(
                f'<text x="40" y="{y}" font-family="Helvetica, Arial, sans-serif" '
                f'font-size="{size}" font-weight="{weight}" fill="{color}">'
                f"{escape(text)}</text>"
            )
            y += 26
        document = (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{height}" '
            f'viewBox="0 0 900 {height}">\n' + "\n".join(body) + "\n</svg>\n"
        )
        return document.encode("utf-8")

    def validate(self, data: bytes) -> ValidationResult:
        return validate_svg(data)


class MermaidAdapter:
    format = "mermaid"
    extension = ".svg"
    mime = "image/svg+xml"
    label = "Mermaid diagram"

    def generate(self, plan: Plan) -> bytes:
        svg = plan.meta.get("svg")
        if not isinstance(svg, str) or not svg.strip():
            raise ArtifactValidationError(
                "mermaid",
                ["Mermaid diagrams must be rendered in the app before saving"],
            )
        return svg.encode("utf-8")

    def validate(self, data: bytes) -> ValidationResult:
        result = validate_svg(data, min_bytes=100)
        if result.ok and "svg" not in data[:500].decode("utf-8", "ignore"):
            return ValidationResult(
                ok=False, errors=["Mermaid output does not look like SVG"]
            )
        return result
