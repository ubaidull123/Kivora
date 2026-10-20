from __future__ import annotations

import io
import zipfile

from kivora.artifacts.render import blocks_to_markdown
from kivora.artifacts.types import Plan, ValidationResult, ZipEntry

MAX_ZIP_BYTES = 50 * 1024 * 1024
MAX_ZIP_FILES = 1_000
MAX_COMPRESSION_RATIO = 100


class ZipAdapter:
    format = "zip"
    extension = ".zip"
    mime = "application/zip"
    label = "ZIP archive"

    def generate(self, plan: Plan) -> bytes:
        entries = plan.entries or self._fallback_entries(plan)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            for index, entry in enumerate(entries):
                path = self._safe_path(entry.path, index)
                archive.writestr(path, entry.content.encode("utf-8"))
        return buffer.getvalue()

    @staticmethod
    def _safe_path(path: str, index: int) -> str:
        raw = str(path).replace("\\", "/").lstrip("/")
        parts = [part for part in raw.split("/") if part not in {"", ".", ".."}]
        if not parts:
            return f"file-{index + 1}.txt"
        return "/".join(parts)

    @staticmethod
    def _fallback_entries(plan: Plan) -> list[ZipEntry]:
        return [
            ZipEntry(
                path="README.md",
                content=blocks_to_markdown(plan),
            ),
            ZipEntry(
                path="notes.txt",
                content=str(plan.meta.get("request") or plan.title) + "\n",
            ),
        ]

    def validate(self, data: bytes) -> ValidationResult:
        errors: list[str] = []
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                files = archive.infolist()
                bad = archive.testzip()
        except zipfile.BadZipFile as exc:
            return ValidationResult(ok=False, errors=[f"ZIP did not open: {exc}"])

        if bad is not None:
            errors.append(f"ZIP entry failed its CRC check: {bad}")
        if len(files) > MAX_ZIP_FILES:
            errors.append(f"ZIP has more than {MAX_ZIP_FILES} files")

        total = sum(info.file_size for info in files)
        if total > MAX_ZIP_BYTES:
            errors.append("ZIP uncompressed size exceeds 50 MB")
        for info in files:
            if info.compress_size == 0:
                continue
            ratio = info.file_size / info.compress_size
            if ratio > MAX_COMPRESSION_RATIO:
                errors.append(f"ZIP entry {info.filename} has a suspicious ratio")
                break

        return ValidationResult(
            ok=not errors,
            details={
                "bytes": len(data),
                "files": len(files),
                "uncompressed_bytes": total,
            },
            errors=errors,
        )
