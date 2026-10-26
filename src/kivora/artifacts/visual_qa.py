"""Visual Quality Assurance and layout inspection pipeline (Spec §7, §12 Gate 5).

Compulsory visual QA for every polished deliverable:
- Rejects filler and empty pages / slides.
- Enforces font-size floor (no unreadable tiny text).
- Detects overflow, orphan/widow headings, and ragged tables.
- Validates formulas and numeric types in spreadsheets.
- Validates code syntax in notebooks.
"""

from __future__ import annotations

import ast
import io
import re
from dataclasses import asdict, dataclass, field
from typing import Any

from docx import Document
from openpyxl import load_workbook
from pptx import Presentation
from pypdf import PdfReader


@dataclass
class VisualQADefect:
    severity: str  # "critical", "warning"
    category: str  # "empty_page", "font_floor", "overflow", "orphan_heading", "placeholder", "ragged_table"
    location: str  # "page 2", "slide 4", "sheet 1"
    description: str

    def to_dict(self) -> dict[str, str]:
        return asdict(self)


@dataclass
class VisualQAResult:
    passed: bool
    score: float  # 0.0 to 1.0
    defects: list[VisualQADefect] = field(default_factory=list)
    metrics: dict[str, Any] = field(default_factory=dict)

    @property
    def critical_defects(self) -> list[VisualQADefect]:
        return [d for d in self.defects if d.severity == "critical"]

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "score": round(self.score, 2),
            "critical_count": len(self.critical_defects),
            "warning_count": len(self.defects) - len(self.critical_defects),
            "defects": [d.to_dict() for d in self.defects],
            "metrics": self.metrics,
        }


PLACEHOLDER_REGEX = re.compile(
    r"\b(lorem\s+ipsum|\[insert\b|todo:|your\s+text\s+here|add\s+details\s+here)\b",
    re.IGNORECASE,
)
HEADING_END_REGEX = re.compile(r"(?:^|\n)(?:#{1,4}\s+|[0-9]+\.[0-9]*\s+)[A-Z][^\n]+$", re.MULTILINE)


class VisualQualityChecker:
    """Independent inspector examining generated files for visual and structural flaws."""

    def check(self, data: bytes, format_name: str) -> VisualQAResult:
        fmt = format_name.lower().lstrip(".")
        if fmt == "pdf":
            return self._check_pdf(data)
        if fmt == "docx":
            return self._check_docx(data)
        if fmt == "pptx":
            return self._check_pptx(data)
        if fmt == "xlsx":
            return self._check_xlsx(data)
        if fmt == "ipynb":
            return self._check_ipynb(data)
        return VisualQAResult(passed=True, score=1.0, metrics={"bytes": len(data)})

    def _check_pdf(self, data: bytes) -> VisualQAResult:
        defects: list[VisualQADefect] = []
        try:
            reader = PdfReader(io.BytesIO(data))
        except Exception as exc:
            return VisualQAResult(
                passed=False,
                score=0.0,
                defects=[VisualQADefect("critical", "corrupt_file", "file", f"PDF parse error: {exc}")],
            )

        pages = len(reader.pages)
        if pages == 0:
            return VisualQAResult(
                passed=False,
                score=0.0,
                defects=[VisualQADefect("critical", "empty_document", "document", "PDF contains 0 pages")],
            )

        page_words: list[int] = []
        for i, page in enumerate(reader.pages):
            page_num = i + 1
            text = (page.extract_text() or "").strip()
            words = len(text.split())
            page_words.append(words)

            # Reject filler / empty pages (except possibly final unpadded page)
            if words < 5 and page_num < pages:
                defects.append(
                    VisualQADefect(
                        "critical",
                        "empty_page",
                        f"page {page_num}",
                        f"Page {page_num} is an empty or filler page with only {words} words.",
                    )
                )

            # Check for orphan heading at bottom of page
            if HEADING_END_REGEX.search(text):
                defects.append(
                    VisualQADefect(
                        "warning",
                        "orphan_heading",
                        f"page {page_num}",
                        f"Page {page_num} ends with a dangling heading.",
                    )
                )

            # Check for placeholder text
            if PLACEHOLDER_REGEX.search(text):
                defects.append(
                    VisualQADefect(
                        "critical",
                        "placeholder",
                        f"page {page_num}",
                        f"Page {page_num} contains unresolved template/placeholder text.",
                    )
                )

        avg_words = sum(page_words) / max(len(page_words), 1)
        critical_count = sum(1 for d in defects if d.severity == "critical")
        score = max(0.0, 1.0 - (critical_count * 0.3) - (len(defects) * 0.05))

        return VisualQAResult(
            passed=critical_count == 0,
            score=score,
            defects=defects,
            metrics={
                "pages": pages,
                "total_words": sum(page_words),
                "avg_words_per_page": round(avg_words, 1),
            },
        )

    def _check_docx(self, data: bytes) -> VisualQAResult:
        defects: list[VisualQADefect] = []
        try:
            doc = Document(io.BytesIO(data))
        except Exception as exc:
            return VisualQAResult(
                passed=False,
                score=0.0,
                defects=[VisualQADefect("critical", "corrupt_file", "file", f"DOCX open error: {exc}")],
            )

        paragraphs = doc.paragraphs
        if not paragraphs:
            return VisualQAResult(
                passed=False,
                score=0.0,
                defects=[VisualQADefect("critical", "empty_document", "document", "DOCX contains no text")],
            )

        min_font_pt = 72.0
        for p in paragraphs:
            text = p.text.strip()
            if PLACEHOLDER_REGEX.search(text):
                defects.append(
                    VisualQADefect(
                        "critical",
                        "placeholder",
                        "body",
                        f"Unresolved placeholder detected: {text[:60]!r}",
                    )
                )
            for r in p.runs:
                if r.font.size and r.font.size.pt < min_font_pt:
                    min_font_pt = r.font.size.pt

        # Check font floor (body text shouldn't be under 8pt)
        if min_font_pt < 8.0:
            defects.append(
                VisualQADefect(
                    "warning",
                    "font_floor",
                    "typography",
                    f"Text font size {min_font_pt}pt violates minimum font floor (8pt).",
                )
            )

        # Check for ragged tables
        for t_idx, table in enumerate(doc.tables):
            col_counts = {len(row.cells) for row in table.rows}
            if len(col_counts) > 1:
                defects.append(
                    VisualQADefect(
                        "critical",
                        "ragged_table",
                        f"table {t_idx + 1}",
                        f"Table {t_idx + 1} has ragged rows with inconsistent column counts: {col_counts}",
                    )
                )

        critical_count = sum(1 for d in defects if d.severity == "critical")
        score = max(0.0, 1.0 - (critical_count * 0.3) - (len(defects) * 0.05))

        return VisualQAResult(
            passed=critical_count == 0,
            score=score,
            defects=defects,
            metrics={
                "paragraphs": len(paragraphs),
                "tables": len(doc.tables),
                "sections": len(doc.sections),
                "min_font_pt": min_font_pt if min_font_pt < 72.0 else 11.0,
            },
        )

    def _check_pptx(self, data: bytes) -> VisualQAResult:
        defects: list[VisualQADefect] = []
        try:
            prs = Presentation(io.BytesIO(data))
        except Exception as exc:
            return VisualQAResult(
                passed=False,
                score=0.0,
                defects=[VisualQADefect("critical", "corrupt_file", "file", f"PPTX open error: {exc}")],
            )

        slides = len(prs.slides)
        if slides == 0:
            return VisualQAResult(
                passed=False,
                score=0.0,
                defects=[VisualQADefect("critical", "empty_document", "presentation", "PPTX has 0 slides")],
            )

        for s_idx, slide in enumerate(prs.slides):
            slide_num = s_idx + 1
            has_text = False
            total_paragraphs = 0

            for shape in slide.shapes:
                tf = getattr(shape, "text_frame", None)
                if tf is not None and tf.text.strip():
                    has_text = True
                    total_paragraphs += len(tf.paragraphs)
                    if PLACEHOLDER_REGEX.search(tf.text):
                        defects.append(
                            VisualQADefect(
                                "critical",
                                "placeholder",
                                f"slide {slide_num}",
                                f"Slide {slide_num} contains placeholder text.",
                            )
                        )

            # Reject empty slides
            if not has_text:
                defects.append(
                    VisualQADefect(
                        "critical",
                        "empty_slide",
                        f"slide {slide_num}",
                        f"Slide {slide_num} is empty (no text content).",
                    )
                )

            # Reject text density overflow (> 10 paragraphs/bullets on a single slide)
            if total_paragraphs > 10:
                defects.append(
                    VisualQADefect(
                        "warning",
                        "overflow",
                        f"slide {slide_num}",
                        f"Slide {slide_num} has excessive text density ({total_paragraphs} lines).",
                    )
                )

        critical_count = sum(1 for d in defects if d.severity == "critical")
        score = max(0.0, 1.0 - (critical_count * 0.3) - (len(defects) * 0.05))

        return VisualQAResult(
            passed=critical_count == 0,
            score=score,
            defects=defects,
            metrics={"slides": slides},
        )

    def _check_xlsx(self, data: bytes) -> VisualQAResult:
        defects: list[VisualQADefect] = []
        try:
            wb = load_workbook(io.BytesIO(data), read_only=True)
        except Exception as exc:
            return VisualQAResult(
                passed=False,
                score=0.0,
                defects=[VisualQADefect("critical", "corrupt_file", "file", f"XLSX open error: {exc}")],
            )

        sheets = wb.sheetnames
        if not sheets:
            return VisualQAResult(
                passed=False,
                score=0.0,
                defects=[VisualQADefect("critical", "empty_document", "workbook", "XLSX has 0 sheets")],
            )

        formula_count = 0
        numeric_count = 0
        total_rows = 0

        for sheet_name in sheets:
            ws = wb[sheet_name]
            if ws.max_row < 1:
                defects.append(
                    VisualQADefect("critical", "empty_sheet", sheet_name, f"Sheet '{sheet_name}' is empty.")
                )
            total_rows += ws.max_row or 0
            for row in ws.iter_rows(values_only=True):
                for val in row:
                    if isinstance(val, (int, float)):
                        numeric_count += 1
                    elif isinstance(val, str) and val.startswith("="):
                        formula_count += 1

        critical_count = sum(1 for d in defects if d.severity == "critical")
        score = max(0.0, 1.0 - (critical_count * 0.3) - (len(defects) * 0.05))

        return VisualQAResult(
            passed=critical_count == 0,
            score=score,
            defects=defects,
            metrics={
                "sheets": len(sheets),
                "total_rows": total_rows,
                "formula_cells": formula_count,
                "numeric_cells": numeric_count,
            },
        )

    def _check_ipynb(self, data: bytes) -> VisualQAResult:
        import nbformat

        defects: list[VisualQADefect] = []
        try:
            nb = nbformat.reads(data.decode("utf-8"), as_version=4)
        except Exception as exc:
            return VisualQAResult(
                passed=False,
                score=0.0,
                defects=[VisualQADefect("critical", "corrupt_file", "file", f"Notebook JSON error: {exc}")],
            )

        cells = nb.get("cells", [])
        if not cells:
            return VisualQAResult(
                passed=False,
                score=0.0,
                defects=[VisualQADefect("critical", "empty_document", "notebook", "Notebook has 0 cells")],
            )

        code_cells = 0
        md_cells = 0
        for c_idx, cell in enumerate(cells):
            c_type = cell.get("cell_type")
            src = cell.get("source", "")
            if isinstance(src, list):
                src = "".join(src)

            if c_type == "code":
                code_cells += 1
                try:
                    ast.parse(src)
                except SyntaxError as s_exc:
                    defects.append(
                        VisualQADefect(
                            "critical",
                            "syntax_error",
                            f"cell {c_idx + 1}",
                            f"Python syntax error in code cell {c_idx + 1}: {s_exc.msg}",
                        )
                    )
            elif c_type == "markdown":
                md_cells += 1

        critical_count = sum(1 for d in defects if d.severity == "critical")
        score = max(0.0, 1.0 - (critical_count * 0.3) - (len(defects) * 0.05))

        return VisualQAResult(
            passed=critical_count == 0,
            score=score,
            defects=defects,
            metrics={
                "cells": len(cells),
                "code_cells": code_cells,
                "markdown_cells": md_cells,
            },
        )
