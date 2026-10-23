from __future__ import annotations

import nbformat
from nbformat.v4 import (
    new_code_cell,
    new_markdown_cell,
    new_notebook,
    new_raw_cell,
)

from kivora.artifacts.render import blocks_to_markdown
from kivora.artifacts.types import NotebookCell, Plan, ValidationResult


class IpynbAdapter:
    format = "ipynb"
    extension = ".ipynb"
    mime = "application/x-ipynb+json"
    label = "Jupyter notebook"

    def generate(self, plan: Plan) -> bytes:
        notebook = new_notebook()
        notebook.metadata["kernelspec"] = {
            "display_name": "Python 3",
            "language": "python",
            "name": "python3",
        }
        notebook.metadata["language_info"] = {"name": "python"}
        cells = plan.cells or self._fallback_cells(plan)
        for cell in cells:
            if cell.cell_type == "code":
                notebook.cells.append(new_code_cell(source=cell.source))
            elif cell.cell_type == "raw":
                notebook.cells.append(new_raw_cell(source=cell.source))
            else:
                notebook.cells.append(new_markdown_cell(source=cell.source))
        nbformat.validate(notebook)
        return nbformat.writes(notebook).encode("utf-8")

    @staticmethod
    def _fallback_cells(plan: Plan) -> list[NotebookCell]:
        return [
            NotebookCell(
                cell_type="markdown",
                source=blocks_to_markdown(plan),
            ),
        ]

    def validate(self, data: bytes) -> ValidationResult:
        errors: list[str] = []
        try:
            notebook = nbformat.reads(data.decode("utf-8"), as_version=4)
            nbformat.validate(notebook)
        except Exception as exc:  # noqa: BLE001
            return ValidationResult(ok=False, errors=[f"Notebook did not validate: {exc}"])

        if not notebook.cells:
            errors.append("Notebook has no cells")
        for index, cell in enumerate(notebook.cells):
            if cell.cell_type not in {"code", "markdown", "raw"}:
                errors.append(f"Cell {index} has an unknown type")
            if not isinstance(cell.source, str) or not cell.source.strip():
                errors.append(f"Cell {index} is empty")

        return ValidationResult(
            ok=not errors,
            details={
                "bytes": len(data),
                "cells": len(notebook.cells),
                "nbformat": notebook.nbformat,
            },
            errors=errors,
        )
