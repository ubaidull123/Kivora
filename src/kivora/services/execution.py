"""Sandbox execution evidence (B-088).

The browser sandbox executes notebooks; this service records what actually
happened. It never trusts the runner's word: the notebook JSON itself is the
ground truth — the backend parses it, validates it with the format's own
checker, derives the evidence (cells, errors, output volume, plots), stores
the executed notebook as an artifact, and writes the verification result
into the plan step.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from kivora.artifacts import UnsupportedFormatError
from kivora.artifacts.orchestrator import ArtifactValidationError
from kivora.core.context import AppContext
from kivora.schemas import (
    ArtifactOut,
    ExecutionOut,
    ExecutionRecordIn,
    StepStatusUpdate,
)
from kivora.services.artifacts import ArtifactService
from kivora.services.plans import PlanService

MAX_NOTEBOOK_JSON_CHARS = 2_000_000
MAX_RECORDED_OUTPUT_CHARS = 40_000

PLOT_IMAGE_MIME = "image/png"


class ExecutionValidationError(ValueError):
    pass


@dataclass
class NotebookEvidence:
    cells: int
    code_cells: int
    clean_cells: int
    error_cells: int
    output_chars: int
    plots: int
    errors: list[str]

    @property
    def ok(self) -> bool:
        return self.error_cells == 0

    @property
    def detail(self) -> str:
        shape = (
            f"{self.code_cells} code cell(s) of {self.cells}; "
            f"{self.clean_cells} clean, {self.error_cells} with errors; "
            f"{self.output_chars} output chars"
        )
        if self.plots:
            shape += f"; {self.plots} plot(s)"
        if self.errors:
            shape += "; first error: " + self.errors[0]
        return shape


def _cell_source(cell: dict) -> str:
    source = cell.get("source", "")
    if isinstance(source, list):
        return "".join(str(part) for part in source)
    return str(source)


def derive_evidence(notebook: dict) -> NotebookEvidence:
    cells = notebook.get("cells", [])
    code_cells = 0
    clean_cells = 0
    error_cells = 0
    output_chars = 0
    plots = 0
    errors: list[str] = []
    for cell in cells:
        if not isinstance(cell, dict):
            continue
        if cell.get("cell_type") != "code":
            continue
        code_cells += 1
        had_error = False
        for output in cell.get("outputs") or []:
            if not isinstance(output, dict):
                continue
            if output.get("output_type") == "error":
                had_error = True
                if len(errors) < 5:
                    name = str(output.get("ename", "Error"))
                    value = str(output.get("evalue", ""))[:200]
                    errors.append(f"{name}: {value}")
            text = output.get("text")
            if isinstance(text, list):
                output_chars += sum(len(str(part)) for part in text)
            elif isinstance(text, str):
                output_chars += len(text)
            data = output.get("data")
            if isinstance(data, dict) and PLOT_IMAGE_MIME in data:
                plots += 1
                image = data[PLOT_IMAGE_MIME]
                size = len(image) if isinstance(image, str) else 0
                output_chars += size // 4  # rough char-equivalent of base64
        if had_error:
            error_cells += 1
        else:
            clean_cells += 1
    return NotebookEvidence(
        cells=len(cells),
        code_cells=code_cells,
        clean_cells=clean_cells,
        error_cells=error_cells,
        output_chars=min(output_chars, MAX_RECORDED_OUTPUT_CHARS * 10),
        plots=plots,
        errors=errors,
    )


class ExecutionService:
    def __init__(self, context: AppContext) -> None:
        self.context = context

    def record(self, payload: ExecutionRecordIn) -> ExecutionOut:
        if len(payload.notebook) > MAX_NOTEBOOK_JSON_CHARS:
            raise ExecutionValidationError(
                "The executed notebook is too large to record (2 MB limit)"
            )
        try:
            notebook = json.loads(payload.notebook)
        except json.JSONDecodeError as exc:
            raise ExecutionValidationError(
                f"The notebook is not valid JSON: {exc}"
            ) from exc
        if not isinstance(notebook, dict) or not isinstance(
            notebook.get("cells"), list
        ):
            raise ExecutionValidationError(
                "The notebook must be an object with a cells list"
            )

        evidence = derive_evidence(notebook)
        service = ArtifactService(self.context)
        try:
            artifact = service.create_from_bytes(
                format="ipynb",
                title=payload.title,
                data=json.dumps(notebook, ensure_ascii=False).encode("utf-8"),
                assignment_id=payload.assignment_id,
            )
        except (UnsupportedFormatError, ArtifactValidationError) as exc:
            raise ExecutionValidationError(str(exc)) from exc

        plan = None
        if payload.step_id is not None:
            plan = self._record_step(payload, evidence)

        return ExecutionOut(
            artifact=ArtifactOut(
                id=artifact.id,
                title=artifact.title,
                format=artifact.format,
                mime=artifact.mime,
                size_bytes=artifact.size_bytes,
                status=artifact.status,
                created_at=artifact.created_at,
                download_url=f"/api/artifacts/{artifact.id}/download",
                validation=artifact.validation_json,
            ),
            evidence={
                "cells": evidence.cells,
                "code_cells": evidence.code_cells,
                "clean_cells": evidence.clean_cells,
                "error_cells": evidence.error_cells,
                "output_chars": evidence.output_chars,
                "plots": evidence.plots,
                "ok": evidence.ok,
                "detail": evidence.detail,
                "runner": payload.runner,
                "duration_ms": payload.duration_ms,
            },
            plan=plan,
        )

    def _record_step(self, payload: ExecutionRecordIn, evidence: NotebookEvidence):
        if payload.step_id is None:
            raise ExecutionValidationError(
                "Recording against a step needs the step id too"
            )
        if payload.plan_id is None:
            raise ExecutionValidationError(
                "Recording against a step needs the plan id too"
            )
        plan_service = PlanService(self.context)
        verification = {
            "ok": evidence.ok,
            "detail": evidence.detail,
            "runner": payload.runner,
        }
        output = (
            f"{evidence.clean_cells}/{evidence.code_cells} code cells clean"
            + (f", {evidence.plots} plot(s)" if evidence.plots else "")
        )
        return plan_service.update_step_status(
            payload.plan_id,
            payload.step_id,
            StepStatusUpdate(
                status="done" if evidence.ok else "failed",
                output=output,
                verification=verification,
            ),
        )
