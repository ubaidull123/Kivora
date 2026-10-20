from __future__ import annotations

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
