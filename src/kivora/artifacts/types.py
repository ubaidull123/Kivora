from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Any, Literal, Protocol

from pydantic import BaseModel, Field

BlockType = Literal[
    "heading", "paragraph", "list", "code", "table", "callout", "mermaid"
]


class Block(BaseModel):
    type: BlockType
    text: str = ""
    level: int = 1
    ordered: bool = False
    items: list[str] = Field(default_factory=list)
    depths: list[int] = Field(default_factory=list)
    language: str = ""
    rows: list[list[str]] = Field(default_factory=list)
    tone: str = "info"
    source: str = ""


class Slide(BaseModel):
    title: str
    bullets: list[str] = Field(default_factory=list)
    notes: str = ""


class Sheet(BaseModel):
    name: str = "Sheet1"
    header: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)


class NotebookCell(BaseModel):
    cell_type: Literal["code", "markdown", "raw"] = "markdown"
    source: str = ""


class ZipEntry(BaseModel):
    path: str
    content: str


class Plan(BaseModel):
    format: str
    title: str = "Untitled"
    blocks: list[Block] = Field(default_factory=list)
    slides: list[Slide] = Field(default_factory=list)
    sheets: list[Sheet] = Field(default_factory=list)
    cells: list[NotebookCell] = Field(default_factory=list)
    entries: list[ZipEntry] = Field(default_factory=list)
    meta: dict[str, Any] = Field(default_factory=dict)


class FormatSpec(BaseModel):
    format: str
    label: str
    extension: str
    mime: str
    preview: Literal["text", "html", "pdf", "image", "none"] = "none"


FORMAT_SPECS: dict[str, FormatSpec] = {
    "md": FormatSpec(
        format="md", label="Markdown", extension=".md", mime="text/markdown", preview="text"
    ),
    "html": FormatSpec(
        format="html", label="HTML", extension=".html", mime="text/html", preview="html"
    ),
    "pdf": FormatSpec(
        format="pdf", label="PDF", extension=".pdf", mime="application/pdf", preview="pdf"
    ),
    "docx": FormatSpec(
        format="docx",
        label="Word document",
        extension=".docx",
        mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        preview="none",
    ),
    "csv": FormatSpec(
        format="csv", label="CSV", extension=".csv", mime="text/csv", preview="text"
    ),
    "json": FormatSpec(
        format="json", label="JSON", extension=".json", mime="application/json", preview="text"
    ),
    "pptx": FormatSpec(
        format="pptx",
        label="PowerPoint",
        extension=".pptx",
        mime="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        preview="none",
    ),
    "xlsx": FormatSpec(
        format="xlsx",
        label="Excel workbook",
        extension=".xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        preview="none",
    ),
    "ipynb": FormatSpec(
        format="ipynb",
        label="Jupyter notebook",
        extension=".ipynb",
        mime="application/x-ipynb+json",
        preview="text",
    ),
    "py": FormatSpec(
        format="py",
        label="Python",
        extension=".py",
        mime="text/x-python",
        preview="text",
    ),
    "js": FormatSpec(
        format="js",
        label="JavaScript",
        extension=".js",
        mime="application/javascript",
        preview="text",
    ),
    "ts": FormatSpec(
        format="ts",
        label="TypeScript",
        extension=".ts",
        mime="application/typescript",
        preview="text",
    ),
    "sql": FormatSpec(
        format="sql",
        label="SQL",
        extension=".sql",
        mime="application/sql",
        preview="text",
    ),
    "zip": FormatSpec(
        format="zip",
        label="ZIP archive",
        extension=".zip",
        mime="application/zip",
        preview="none",
    ),
    "mermaid": FormatSpec(
        format="mermaid",
        label="Mermaid diagram",
        extension=".svg",
        mime="image/svg+xml",
        preview="image",
    ),
    "svg": FormatSpec(
        format="svg",
        label="SVG image",
        extension=".svg",
        mime="image/svg+xml",
        preview="image",
    ),
}


class ValidationResult(BaseModel):
    ok: bool
    details: dict[str, Any] = Field(default_factory=dict)
    errors: list[str] = Field(default_factory=list)


class ArtifactResult(BaseModel):
    artifact_id: str
    format: str
    title: str
    extension: str
    mime: str
    size_bytes: int
    checksum_sha256: str
    storage_path: str
    validation: ValidationResult


class ArtifactAdapter(Protocol):
    format: str
    extension: str
    mime: str
    label: str

    def generate(self, plan: Plan) -> bytes: ...

    def validate(self, data: bytes) -> ValidationResult: ...


class UnsupportedFormatError(ValueError):
    def __init__(self, format_name: str) -> None:
        super().__init__(f"Unsupported format: {format_name}")
        self.format_name = format_name


class ArtifactValidationError(ValueError):
    def __init__(self, format_name: str, errors: list[str]) -> None:
        super().__init__(f"{format_name} validation failed: {'; '.join(errors)}")
        self.format_name = format_name
        self.errors = errors


def code_sample(format_name: str, title: str, prompt: str) -> str:
    comment_title = title.replace("\n", " ")
    comment_prompt = prompt.replace("\n", " ")
    if format_name == "py":
        return (
            f"# {comment_title}\n"
            f"# {comment_prompt}\n\n"
            "def main() -> None:\n"
            f"    print({json.dumps(prompt)})\n\n"
            'if __name__ == "__main__":\n'
            "    main()\n"
        )
    if format_name == "js":
        return (
            f"// {comment_title}\n"
            f"// {comment_prompt}\n\n"
            "function main() {\n"
            f"  console.log({json.dumps(prompt)});\n"
            "}\n\n"
            "main();\n"
        )
    if format_name == "ts":
        return (
            f"// {comment_title}\n"
            f"// {comment_prompt}\n\n"
            "function main(): void {\n"
            f"  console.log({json.dumps(prompt)});\n"
            "}\n\n"
            "main();\n"
        )
    escaped = prompt.replace("'", "''").replace("\n", " ")
    return (
        f"-- {comment_title}\n"
        f"-- {escaped}\n\n"
        f"SELECT '{escaped}' AS message;\n"
    )


def sample_plan(title: str, prompt: str, format_name: str) -> Plan:
    """A deterministic first artifact used to prove the pipeline."""
    cleaned_title = title.strip() or "Kivora sample"
    request = prompt.strip() or "A short report created from your Kivora workspace."
    now = datetime.now(UTC).strftime("%Y-%m-%d %H:%M UTC")

    if format_name == "csv":
        return Plan(
            format="csv",
            title=cleaned_title,
            blocks=[
                Block(
                    type="table",
                    rows=[
                        ["Course", "Assignment", "Due"],
                        ["CS 101", "Problem set 1", "Friday"],
                        ["PHIL 210", "Reflection essay", "Next week"],
                    ],
                )
            ],
            meta={
                "headers": ["Course", "Assignment", "Due"],
                "rows": [
                    ["CS 101", "Problem set 1", "Friday"],
                    ["PHIL 210", "Reflection essay", "Next week"],
                ],
            },
        )

    if format_name == "json":
        return Plan(
            format="json",
            title=cleaned_title,
            meta={
                "title": cleaned_title,
                "generated_at": now,
                "request": request,
                "sections": [
                    {"heading": "Overview", "body": request},
                    {
                        "heading": "Next steps",
                        "items": ["Review the outline", "Add your sources", "Export again"],
                    },
                ],
            },
        )

    if format_name == "pptx":
        return Plan(
            format="pptx",
            title=cleaned_title,
            slides=[
                Slide(
                    title=cleaned_title,
                    bullets=[request],
                    notes="Generated locally by Kivora.",
                ),
                Slide(
                    title="What this deck covers",
                    bullets=[
                        "A clear opening",
                        "Three focused sections",
                        "A next-steps close",
                    ],
                ),
                Slide(
                    title="Next steps",
                    bullets=[
                        "Review the slides",
                        "Add your course-specific notes",
                        "Present or submit",
                    ],
                ),
            ],
            meta={"generated_at": now, "request": request},
        )

    if format_name == "xlsx":
        return Plan(
            format="xlsx",
            title=cleaned_title,
            sheets=[
                Sheet(
                    name="Overview",
                    header=["Item", "Detail"],
                    rows=[
                        ["Title", cleaned_title],
                        ["Request", request],
                        ["Generated", now],
                    ],
                ),
                Sheet(
                    name="Tasks",
                    header=["Task", "Status", "Owner"],
                    rows=[
                        ["Draft the content", "Done", "You"],
                        ["Review", "Next", "You"],
                        ["Submit", "Later", "You"],
                    ],
                ),
            ],
            meta={"generated_at": now, "request": request},
        )

    if format_name == "ipynb":
        return Plan(
            format="ipynb",
            title=cleaned_title,
            cells=[
                NotebookCell(
                    cell_type="markdown",
                    source=f"# {cleaned_title}\n\n{request}",
                ),
                NotebookCell(
                    cell_type="code",
                    source=(
                        "# Load your data here\n"
                        "import pandas as pd\n\n"
                        "df = pd.DataFrame()\n"
                        "df.head()"
                    ),
                ),
                NotebookCell(
                    cell_type="markdown",
                    source=(
                        "## Next steps\n\n"
                        "- Add your dataset\n"
                        "- Run the cells\n"
                        "- Summarize the result"
                    ),
                ),
            ],
            meta={"generated_at": now, "request": request, "nbformat": 4},
        )

    if format_name in {"py", "js", "ts", "sql"}:
        return Plan(
            format=format_name,
            title=cleaned_title,
            meta={
                "code": code_sample(format_name, cleaned_title, request),
                "prompt": request,
                "generated_at": now,
            },
        )

    if format_name == "zip":
        readme = (
            f"# {cleaned_title}\n\n{request}\n\n"
            f"Generated locally by Kivora on {now}.\n"
        )
        return Plan(
            format="zip",
            title=cleaned_title,
            entries=[
                ZipEntry(path="README.md", content=readme),
                ZipEntry(path="notes.txt", content=request + "\n"),
            ],
            meta={"generated_at": now},
        )

    if format_name == "mermaid":
        return Plan(
            format="mermaid",
            title=cleaned_title,
            meta={
                "source": (
                    "graph TD\n"
                    "  A[Assignment] --> B[Break it down]\n"
                    "  B --> C[Create the file]\n"
                    "  C --> D[Submit]"
                ),
                "svg": "",
                "generated_at": now,
            },
        )

    return Plan(
        format=format_name,
        title=cleaned_title,
        blocks=[
            Block(type="heading", text="Overview", level=1),
            Block(type="paragraph", text=request),
            Block(type="heading", text="What this file contains", level=2),
            Block(
                type="list",
                items=[
                    "A clear title and section structure",
                    "A short summary of the request",
                    "A next-steps checklist",
                ],
            ),
            Block(type="heading", text="Next steps", level=2),
            Block(
                type="list",
                ordered=True,
                items=[
                    "Review the generated content",
                    "Add course-specific details",
                    "Download and submit",
                ],
            ),
            Block(
                type="table",
                rows=[
                    ["Step", "Status"],
                    ["Draft generated", "Done"],
                    ["Review", "Next"],
                    ["Submit", "Later"],
                ],
            ),
            Block(type="callout", text=f"Generated locally by Kivora on {now}.", tone="info"),
        ],
        meta={"generated_at": now, "request": request},
    )
