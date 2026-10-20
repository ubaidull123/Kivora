from __future__ import annotations

import bleach
import markdown

from kivora.artifacts.render import blocks_to_markdown
from kivora.artifacts.types import Plan, ValidationResult

ALLOWED_TAGS = {
    "a",
    "blockquote",
    "br",
    "code",
    "div",
    "em",
    "h1",
    "h2",
    "h3",
    "h4",
    "h5",
    "h6",
    "hr",
    "li",
    "ol",
    "p",
    "pre",
    "span",
    "strong",
    "table",
    "tbody",
    "td",
    "th",
    "thead",
    "tr",
    "ul",
}
ALLOWED_ATTRIBUTES = {
    "a": ["href", "title"],
    "code": ["class"],
    "th": ["align"],
    "td": ["align"],
}

STYLE = """
:root { color-scheme: light dark; }
body {
  margin: 0;
  background: #fafaf7;
  color: #0f172a;
  font-family: -apple-system, "Segoe UI", Roboto, sans-serif;
  line-height: 1.6;
}
main {
  max-width: 820px;
  margin: 0 auto;
  padding: 48px 28px 80px;
}
h1, h2, h3, h4 { line-height: 1.2; }
h1 { font-size: 2rem; margin-bottom: 1.25rem; }
h2 { font-size: 1.35rem; margin-top: 2rem; }
a { color: #4f46e5; }
code { background: #f1f5f9; padding: 0.15rem 0.35rem; border-radius: 4px; }
pre { background: #f1f5f9; padding: 1rem; border-radius: 10px; overflow-x: auto; }
pre code { background: transparent; padding: 0; }
blockquote { border-left: 3px solid #a5b4fc; margin-left: 0; padding-left: 1rem; color: #334155; }
table { border-collapse: collapse; width: 100%; margin: 1rem 0; }
th, td { border: 1px solid #e2e8f0; padding: 0.55rem 0.7rem; text-align: left; }
th { background: #f1f5f9; }
@media (prefers-color-scheme: dark) {
  body { background: #0b0f19; color: #e2e8f0; }
  code, pre, th { background: #111827; }
  th, td { border-color: #1f2937; }
  blockquote { color: #cbd5e1; }
}
"""


class HtmlAdapter:
    format = "html"
    extension = ".html"
    mime = "text/html"
    label = "HTML"

    def generate(self, plan: Plan) -> bytes:
        markdown_body = blocks_to_markdown(plan)
        rendered = markdown.markdown(
            markdown_body,
            extensions=["extra", "tables", "fenced_code", "sane_lists"],
        )
        cleaned = bleach.clean(
            rendered,
            tags=ALLOWED_TAGS,
            attributes=ALLOWED_ATTRIBUTES,
            protocols=["http", "https", "mailto"],
            strip=True,
        )
        document = (
            "<!doctype html>\n"
            '<html lang="en">\n<head>\n'
            '<meta charset="utf-8">\n'
            '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
            f"<title>{bleach.clean(plan.title)}</title>\n"
            f"<style>{STYLE}</style>\n"
            "</head>\n<body>\n<main>\n"
            f"{cleaned}\n"
            "</main>\n</body>\n</html>\n"
        )
        return document.encode("utf-8")

    def validate(self, data: bytes) -> ValidationResult:
        errors: list[str] = []
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            return ValidationResult(ok=False, errors=["HTML is not valid UTF-8"])

        lowered = text.lower()
        if "<!doctype html>" not in lowered:
            errors.append("HTML is missing a doctype")
        if "<body" not in lowered or "</html>" not in lowered:
            errors.append("HTML document is incomplete")
        if "<script" in lowered:
            errors.append("HTML contains a script tag")
        if "onerror=" in lowered or "onclick=" in lowered:
            errors.append("HTML contains an inline event handler")

        return ValidationResult(
            ok=not errors,
            details={"bytes": len(data), "lines": text.count("\n") + 1},
            errors=errors,
        )
