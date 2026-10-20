from __future__ import annotations

from kivora.artifacts.render import blocks_to_markdown
from kivora.artifacts.types import Plan, ValidationResult


class MarkdownAdapter:
    format = "md"
    extension = ".md"
    mime = "text/markdown"
    label = "Markdown"

    def generate(self, plan: Plan) -> bytes:
        return blocks_to_markdown(plan).encode("utf-8")

    def validate(self, data: bytes) -> ValidationResult:
        errors: list[str] = []
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return ValidationResult(ok=False, errors=["Markdown is not valid UTF-8"])

        if not text.strip():
            errors.append("Markdown is empty")
        if "<script" in text.lower():
            errors.append("Markdown contains a script tag")
        if not text.startswith("# "):
            errors.append("Markdown must start with a level-1 title")

        return ValidationResult(
            ok=not errors,
            details={"bytes": len(data), "lines": text.count("\n") + 1},
            errors=errors,
        )
