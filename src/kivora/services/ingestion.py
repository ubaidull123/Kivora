"""Bounded, provenance-preserving file extraction for the agent (B-080).

Readers turn uploaded attachments and generated artifacts into small, chunked,
JSON-safe text with page/cell/line references. Everything extracted is
untrusted data: callers wrap it in the standard redaction and untrusted-data
framing before it reaches a model.

Every extraction reports a truthful status: ``ok``, ``partial`` (capped),
``failed`` (unreadable), or ``unsupported``. Extraction never raises for
content problems; only missing sources do.
"""

from __future__ import annotations

import csv as csv_module
import json
import threading
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

from sqlalchemy import select

from kivora.core.context import AppContext
from kivora.models import Artifact, Attachment
from kivora.services.artifacts import ArtifactService
from kivora.services.attachments import (
    DOCX_MIME,
    IPYNB_MIME,
    PPTX_MIME,
    XLSX_MIME,
    AttachmentNotFoundError,
    AttachmentService,
)

# Extraction bounds (Task 1: bounded extraction and chunking).
MAX_TOTAL_CHARS = 120_000
MAX_CHARS_PER_CHUNK = 4_000
MAX_PDF_PAGES = 120
MAX_DOCX_PARAGRAPHS = 400
MAX_TABLE_ROWS = 200
MAX_TABLE_COLS = 12
MAX_CSV_ROWS = 500
MAX_NOTEBOOK_CELLS = 120
MAX_CODE_LINES = 1_200
MAX_OUTPUT_CHARS_PER_CELL = 500
MAX_FILE_LIST = 100

TEXT_MIMES = {"text/plain", "text/markdown", "text/csv"}

# Extraction runs inside the app process, so a hostile 10 MB upload must not
# be able to hang or exhaust it.
MAX_EXTRACT_SECONDS = 20
MAX_UNCOMPRESSED_BYTES = 150 * 1024 * 1024
ZIP_MIMES = {DOCX_MIME, XLSX_MIME, PPTX_MIME}


def _check_archive_size(path: Path) -> None:
    with zipfile.ZipFile(path) as archive:
        total = sum(info.file_size for info in archive.infolist())
    if total > MAX_UNCOMPRESSED_BYTES:
        raise IngestionError("The file expands to an unsafe size and was not read")


def _run_with_timeout(task, seconds: float) -> None:  # noqa: ANN001
    """Run ``task`` on a daemon thread; give up (not hang) after ``seconds``."""
    failure: list[BaseException] = []

    def target() -> None:
        try:
            task()
        except BaseException as exc:  # noqa: BLE001
            failure.append(exc)

    worker = threading.Thread(target=target, name="kivora-extract", daemon=True)
    worker.start()
    worker.join(seconds)
    if worker.is_alive():
        raise IngestionError("Reading this file took too long and was stopped")
    if failure:
        raise failure[0]


class IngestionError(ValueError):
    pass


@dataclass
class ExtractedChunk:
    reference: str
    text: str


@dataclass
class ExtractionResult:
    source_type: str
    source_id: str
    file_name: str
    mime: str
    size_bytes: int
    sha256: str
    status: str
    detail: str = ""
    chunks: list[ExtractedChunk] = field(default_factory=list)

    def to_payload(self) -> dict[str, Any]:
        return {
            "source_type": self.source_type,
            "source_id": self.source_id,
            "file_name": self.file_name,
            "mime": self.mime,
            "size_bytes": self.size_bytes,
            "sha256": self.sha256,
            "status": self.status,
            "detail": self.detail,
            "chunks": [
                {"reference": chunk.reference, "text": chunk.text}
                for chunk in self.chunks
            ],
        }


class _Budget:
    """Tracks total extracted characters across every chunk."""

    def __init__(self) -> None:
        self.total = 0
        self.overflow = False

    def add(self, text: str) -> str:
        if self.total + len(text) > MAX_TOTAL_CHARS:
            self.overflow = True
        remaining = MAX_TOTAL_CHARS - self.total
        if remaining <= 0:
            return ""
        if len(text) > remaining:
            self.total = MAX_TOTAL_CHARS
            return text[:remaining]
        self.total += len(text)
        return text


def _chunk_text(chunks: list[ExtractedChunk], budget: _Budget, text: str) -> None:
    """Split a long block into per-chunk slices under the per-chunk cap."""
    for start in range(0, len(text), MAX_CHARS_PER_CHUNK):
        piece = budget.add(text[start : start + MAX_CHARS_PER_CHUNK])
        if not piece:
            return
        chunks.append(ExtractedChunk(reference="", text=piece))


def _renumber(chunks: list[ExtractedChunk]) -> list[ExtractedChunk]:
    """Fill in references after slicing so each chunk names its part."""
    if not chunks:
        return chunks
    total = sum(len(chunk.text) for chunk in chunks)
    offset = 0
    for chunk in chunks:
        start_line = offset
        offset += len(chunk.text)
        chunk.reference = (
            f"chars {start_line}-{offset} of {total}" if len(chunks) > 1 else "full text"
        )
    return chunks


def _finish(
    result: ExtractionResult, budget: _Budget, detail: str
) -> ExtractionResult:
    if result.status == "ok" and budget.overflow:
        result.status = "partial"
        result.detail = detail
    return result


def _pdf_is_image_only(path: Path) -> bool:
    """True when the PDF's pages carry images but no extractable text."""
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        pages = list(reader.pages)[:5]
        if not pages:
            return False
        images = 0
        for page in pages:
            try:
                images += len(page.images)
            except Exception:  # noqa: BLE001 - missing image xobjects are fine
                continue
        return images > 0
    except Exception:  # noqa: BLE001 - a broken PDF is reported elsewhere
        return False


class IngestionService:
    def __init__(self, context: AppContext) -> None:
        self.context = context
        self.attachments = AttachmentService(context)
        self.artifacts = ArtifactService(context)

    # ------------------------------------------------------------------
    # Catalog
    # ------------------------------------------------------------------

    def list_files(self) -> list[dict[str, Any]]:
        """Readable files across attachments and generated artifacts."""
        with self.context.db.session() as session:
            attachments = list(
                session.scalars(
                    select(Attachment)
                    .order_by(Attachment.created_at.desc())
                    .limit(MAX_FILE_LIST)
                ).all()
            )
            artifacts = list(
                session.scalars(
                    select(Artifact)
                    .where(Artifact.deleted_at.is_(None))
                    .order_by(Artifact.created_at.desc())
                    .limit(MAX_FILE_LIST)
                ).all()
            )
        files: list[dict[str, Any]] = [
            {
                "source_type": "attachment",
                "source_id": attachment.id,
                "name": attachment.file_name,
                "mime": attachment.mime,
                "size_bytes": attachment.size_bytes,
                "target": (
                    f"{attachment.target_type}:{attachment.target_id}"
                    if attachment.target_type != "note"
                    else f"note:{attachment.note_id}"
                ),
            }
            for attachment in attachments
        ]
        files.extend(
            {
                "source_type": "artifact",
                "source_id": artifact.id,
                "name": artifact.title,
                "mime": artifact.mime,
                "size_bytes": artifact.size_bytes,
                "format": artifact.format,
            }
            for artifact in artifacts
        )
        return files[:MAX_FILE_LIST]

    # ------------------------------------------------------------------
    # Reading
    # ------------------------------------------------------------------

    def read_attachment(self, attachment_id: str) -> ExtractionResult:
        try:
            attachment, path = self.attachments.path_for(attachment_id)
        except AttachmentNotFoundError as exc:
            raise IngestionError(str(exc)) from exc
        return self._extract(
            path,
            attachment.mime,
            attachment.file_name,
            "attachment",
            attachment.id,
            attachment.size_bytes,
            attachment.sha256,
        )

    def read_artifact(self, artifact_id: str) -> ExtractionResult:
        artifact = self.artifacts.get(artifact_id)
        if artifact is None or artifact.deleted_at is not None:
            raise IngestionError("Artifact not found")
        try:
            path = self.artifacts.path_for(artifact)
        except (FileNotFoundError, PermissionError) as exc:
            raise IngestionError(str(exc)) from exc
        return self._extract(
            path,
            artifact.mime,
            artifact.title,
            "artifact",
            artifact.id,
            artifact.size_bytes,
            artifact.checksum_sha256 or "",
        )

    def _extract(  # noqa: PLR0912
        self,
        path: Path,
        mime: str,
        file_name: str,
        source_type: str,
        source_id: str,
        size_bytes: int,
        sha256: str,
    ) -> ExtractionResult:
        result = ExtractionResult(
            source_type=source_type,
            source_id=source_id,
            file_name=file_name,
            mime=mime,
            size_bytes=size_bytes,
            sha256=sha256,
            status="ok",
        )
        budget = _Budget()
        chunks: list[ExtractedChunk] = result.chunks
        reader = self._reader_for(mime)
        if reader is None:
            result.status = "unsupported"
            result.detail = f"No reader for this file type ({mime})"
            return result
        method, detail = reader
        try:
            if mime in ZIP_MIMES:
                _check_archive_size(path)
            _run_with_timeout(
                lambda: method(path, chunks, budget), MAX_EXTRACT_SECONDS
            )
            finished = _finish(result, budget, detail)
            # A PDF with no text layer is a scan: the pages are pictures.
            # Saying "empty" makes the agent think the upload failed.
            if (
                not finished.chunks
                and finished.status == "ok"
                and mime == "application/pdf"
                and _pdf_is_image_only(path)
            ):
                    finished.status = "no_text"
                    finished.detail = (
                        "This PDF has no text layer — its pages are images "
                        "(a scan or an export from slides). OCR is not available "
                        "in this build, so the text cannot be extracted. Ask the "
                        "student to paste the text, or to export a text-based PDF."
                    )
            return finished
        except Exception as exc:  # noqa: BLE001 - extraction is best-effort
            # Malformed input must surface as a truthful status, never as a
            # 500 or an unhandled tool error.
            result.chunks = []
            result.status = "failed"
            result.detail = f"Extraction failed: {exc}"
            return result

    def _reader_for(self, mime: str):  # noqa: ANN202
        if mime == "application/pdf":
            return self._extract_pdf, "page or character cap reached"
        if mime == DOCX_MIME:
            return self._extract_docx, "paragraph or character cap reached"
        if mime == XLSX_MIME:
            return self._extract_xlsx, "sheet, row, or character cap reached"
        if mime == PPTX_MIME:
            return self._extract_pptx, "slide or character cap reached"
        if mime == IPYNB_MIME:
            return self._extract_ipynb, "cell or character cap reached"
        if mime == "text/csv":
            return self._extract_csv, "row or character cap reached"
        if mime.startswith("text/") or mime == "application/json":
            return self._extract_text, "character cap reached"
        return None

    # ------------------------------------------------------------------
    # Per-format readers
    # ------------------------------------------------------------------

    def _extract_pdf(
        self, path: Path, chunks: list[ExtractedChunk], budget: _Budget
    ) -> None:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        pages = min(len(reader.pages), MAX_PDF_PAGES)
        for index in range(pages):
            text = (reader.pages[index].extract_text() or "").strip()
            if not text:
                continue
            piece = budget.add(text[:MAX_CHARS_PER_CHUNK])
            if not piece:
                return
            chunks.append(ExtractedChunk(reference=f"page {index + 1}", text=piece))

    def _extract_docx(
        self, path: Path, chunks: list[ExtractedChunk], budget: _Budget
    ) -> None:
        from docx import Document

        document = Document(str(path))
        block_count = 0
        for paragraph in document.paragraphs:
            if block_count >= MAX_DOCX_PARAGRAPHS:
                return
            text = paragraph.text.strip()
            if not text:
                continue
            block_count += 1
            piece = budget.add(text[:MAX_CHARS_PER_CHUNK])
            if not piece:
                return
            style = (
                (paragraph.style.name or "") if paragraph.style is not None else ""
            )
            prefix = f"{style}: " if style.lower().startswith("heading") else ""
            chunks.append(
                ExtractedChunk(reference=f"paragraph {block_count}", text=f"{prefix}{piece}")
            )
        for table in document.tables:
            rows = table.rows[:MAX_TABLE_ROWS]
            rendered = "\n".join(
                " | ".join(
                    cell.text.strip()[:120] for cell in row.cells[:MAX_TABLE_COLS]
                )
                for row in rows
            ).strip()
            if not rendered:
                continue
            piece = budget.add(rendered[:MAX_CHARS_PER_CHUNK])
            if not piece:
                return
            chunks.append(ExtractedChunk(reference="table", text=piece))

    def _extract_xlsx(
        self, path: Path, chunks: list[ExtractedChunk], budget: _Budget
    ) -> None:
        from openpyxl import load_workbook

        workbook = load_workbook(str(path), read_only=True, data_only=True)
        try:
            for worksheet in workbook.worksheets:
                rows = worksheet.iter_rows(values_only=True)
                rendered_lines: list[str] = []
                for row_index, row in enumerate(rows, start=1):
                    if row_index > MAX_TABLE_ROWS:
                        break
                    cells = ["" if cell is None else str(cell) for cell in row]
                    cells = cells[:MAX_TABLE_COLS]
                    if any(cell.strip() for cell in cells):
                        rendered_lines.append(" | ".join(cells))
                if not rendered_lines:
                    continue
                piece = budget.add("\n".join(rendered_lines)[:MAX_CHARS_PER_CHUNK])
                if not piece:
                    return
                chunks.append(
                    ExtractedChunk(reference=f"sheet '{worksheet.title}'", text=piece)
                )
        finally:
            workbook.close()

    def _extract_pptx(
        self, path: Path, chunks: list[ExtractedChunk], budget: _Budget
    ) -> None:
        from pptx import Presentation

        presentation = Presentation(str(path))
        for index, slide in enumerate(presentation.slides):
            if index >= MAX_PDF_PAGES:
                break
            texts: list[str] = []
            for shape in slide.shapes:
                if getattr(shape, "has_text_frame", False):
                    text = cast(Any, shape).text.strip()
                    if text:
                        texts.append(text)
                if getattr(shape, "has_table", False):
                    for row in cast(Any, shape).table.rows[:MAX_TABLE_ROWS]:
                        cells = [cell.text.strip() for cell in row.cells[:MAX_TABLE_COLS]]
                        if any(cells):
                            texts.append(" | ".join(cells))
            if not texts:
                continue
            piece = budget.add("\n".join(texts)[:MAX_CHARS_PER_CHUNK])
            if not piece:
                return
            chunks.append(ExtractedChunk(reference=f"slide {index + 1}", text=piece))

    def _extract_ipynb(
        self, path: Path, chunks: list[ExtractedChunk], budget: _Budget
    ) -> None:
        payload = json.loads(path.read_text(encoding="utf-8"))
        cells = payload.get("cells", [])[:MAX_NOTEBOOK_CELLS]
        for index, cell in enumerate(cells, start=1):
            if not isinstance(cell, dict):
                continue
            kind = str(cell.get("cell_type", "unknown"))
            source = cell.get("source", "")
            if isinstance(source, list):
                source = "".join(str(part) for part in source)
            text = str(source).strip()
            outputs_text = ""
            if kind == "code":
                pieces: list[str] = []
                for output in (cell.get("outputs") or [])[:3]:
                    if not isinstance(output, dict):
                        continue
                    out_text = output.get("text")
                    if isinstance(out_text, list):
                        out_text = "".join(str(part) for part in out_text)
                    if isinstance(out_text, str) and out_text.strip():
                        pieces.append(out_text.strip()[:MAX_OUTPUT_CHARS_PER_CELL])
                outputs_text = "\n".join(pieces)
            body = text if not outputs_text else f"{text}\n\n[output]\n{outputs_text}"
            if not body.strip():
                continue
            piece = budget.add(body[:MAX_CHARS_PER_CHUNK])
            if not piece:
                return
            chunks.append(
                ExtractedChunk(reference=f"cell {index} ({kind})", text=piece)
            )

    def _extract_csv(
        self, path: Path, chunks: list[ExtractedChunk], budget: _Budget
    ) -> None:
        with path.open("r", encoding="utf-8-sig", newline="") as handle:
            rows = list(csv_module.reader(handle))[: MAX_CSV_ROWS + 1]
        rendered = "\n".join(
            " | ".join(cell[:120] for cell in row[:MAX_TABLE_COLS])
            for row in rows[:MAX_CSV_ROWS]
            if any(cell.strip() for cell in row)
        )
        if not rendered:
            return
        _chunk_text(chunks, budget, rendered)
        _renumber(chunks)

    def _extract_text(
        self, path: Path, chunks: list[ExtractedChunk], budget: _Budget
    ) -> None:
        text = path.read_text(encoding="utf-8")
        _chunk_text(chunks, budget, text)
        _renumber(chunks)
