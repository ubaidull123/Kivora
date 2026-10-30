"""Word document adapter delegating to the professional document engine."""

from __future__ import annotations

import io
from typing import Any

from docx import Document

from kivora.artifacts.documents import (
    DocumentSpec,
    build_document,
    inspect_document,
    spec_from_plan,
)
from kivora.artifacts.types import Plan, ValidationResult


class DocxAdapter:
    """Render a Plan into a professional, layout-aware Word document.

    Keeps the registry contract (``generate`` / ``validate``); document composition,
    typography, table pagination controls, and geometric inspection are delegated
    to ``kivora.artifacts.documents``.
    """

    format = "docx"
    extension = ".docx"
    mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    label = "Word document"

    def generate(self, plan: Plan) -> bytes:
        spec = spec_from_plan(plan)
        result = build_document(spec)
        return result.data

    def validate(self, data: bytes) -> ValidationResult:
        errors: list[str] = []
        try:
            document = Document(io.BytesIO(data))
        except Exception as exc:  # noqa: BLE001
            return ValidationResult(ok=False, errors=[f"DOCX did not open: {exc}"])

        paragraphs = [p.text for p in document.paragraphs if p.text.strip()]
        if not paragraphs and not document.tables:
            errors.append("DOCX has no text content")
        if not document.core_properties.title:
            errors.append("DOCX is missing core properties title")

        inspection = inspect_document(data)
        for err in inspection.errors:
            if err not in errors:
                errors.append(err)

        return ValidationResult(
            ok=not errors,
            details={
                "bytes": len(data),
                "word_count": inspection.word_count,
                "paragraphs": len(paragraphs),
                "tables": len(document.tables),
                "sections": len(document.sections),
                "headings": inspection.heading_count,
                "findings": [f.message for f in inspection.findings],
            },
            errors=errors,
        )

    def describe(self) -> dict[str, Any]:
        return {"format": self.format, "label": self.label, "extension": self.extension}


__all__ = ["DocxAdapter", "DocumentSpec"]
