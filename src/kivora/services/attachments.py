from __future__ import annotations

import hashlib
import io
import json
import os
import zipfile
from pathlib import Path
from typing import Literal, cast

import filetype
from fastapi import UploadFile
from sqlalchemy import func, select

from kivora.core.context import AppContext
from kivora.core.ids import new_id
from kivora.models import Assignment, Attachment, ChatConversation, Course, Note
from kivora.schemas import AttachmentOut

MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024
MAX_ATTACHMENTS_PER_TARGET = 12

AttachmentTarget = Literal["note", "course", "assignment", "conversation"]
VALID_TARGETS: tuple[str, ...] = ("note", "course", "assignment", "conversation")
VALID_PURPOSES = {"reference", "course_book", "lecture_slides", "assignment_brief", "agent_upload"}

ALLOWED_SNIFFED: dict[str, tuple[str, str]] = {
    "application/pdf": ("application/pdf", ".pdf"),
    "image/png": ("image/png", ".png"),
    "image/jpeg": ("image/jpeg", ".jpg"),
}

TEXT_EXTENSIONS: dict[str, tuple[str, str]] = {
    ".txt": ("text/plain", ".txt"),
    ".md": ("text/markdown", ".md"),
    ".csv": ("text/csv", ".csv"),
    ".py": ("text/x-python", ".py"),
    ".js": ("text/javascript", ".js"),
    ".ts": ("text/plain", ".ts"),
    ".sql": ("text/plain", ".sql"),
}

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PPTX_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
IPYNB_MIME = "application/x-ipynb+json"

ATTACHMENT_TARGETS: dict[str, str] = {
    "note": "note_id",
    "course": "course",
    "assignment": "assignment",
}

_UNSUPPORTED = (
    "Only PDF, PNG, JPEG, TXT, Markdown, CSV, Python/JavaScript/TypeScript/SQL "
    "source, DOCX, XLSX, PPTX, and Jupyter notebook files are allowed"
)


class AttachmentNotFoundError(LookupError):
    pass


class AttachmentValidationError(ValueError):
    pass


class AttachmentTooLargeError(ValueError):
    pass


class AttachmentLimitError(ValueError):
    pass


class AttachmentService:
    def __init__(self, context: AppContext) -> None:
        self.context = context

    @staticmethod
    def _ensure_target(session, target_type: str, target_id: str):  # noqa: ANN001
        if target_type == "note":
            target = session.scalar(
                select(Note).where(Note.id == target_id, Note.deleted_at.is_(None))
            )
        elif target_type == "assignment":
            target = session.scalar(
                select(Assignment).where(
                    Assignment.id == target_id, Assignment.deleted_at.is_(None)
                )
            )
        elif target_type == "conversation":
            target = session.scalar(
                select(ChatConversation).where(
                    ChatConversation.id == target_id,
                    ChatConversation.deleted_at.is_(None),
                )
            )
        else:
            target = session.scalar(
                select(Course).where(
                    Course.id == target_id, Course.deleted_at.is_(None)
                )
            )
        if target is None:
            raise AttachmentNotFoundError(f"{target_type.capitalize()} not found")
        return target

    @staticmethod
    def _sniff_ooxml(data: bytes) -> str | None:
        """Classify a ZIP-based Office file by its [Content_Types].xml parts."""
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                content_types = archive.read("[Content_Types].xml")
        except (zipfile.BadZipFile, KeyError, OSError):
            return None
        if b"word/" in content_types:
            return DOCX_MIME
        if b"xl/" in content_types:
            return XLSX_MIME
        if b"ppt/" in content_types:
            return PPTX_MIME
        return None

    @staticmethod
    def _sniff_ipynb(data: bytes) -> str | None:
        try:
            payload = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        if not isinstance(payload, dict):
            return None
        cells = payload.get("cells")
        nbformat = payload.get("nbformat")
        if isinstance(cells, list) and isinstance(nbformat, int):
            return IPYNB_MIME
        return None

    @staticmethod
    def _sniff(filename: str, data: bytes) -> tuple[str, str]:
        guessed = filetype.guess(data)
        known = set(ALLOWED_SNIFFED) | {
            "application/zip", DOCX_MIME, XLSX_MIME, PPTX_MIME
        }
        if guessed is not None and guessed.mime not in known:
            # ZIP-based Office files are classified below by extension and
            # their [Content_Types].xml contents.
            raise AttachmentValidationError(_UNSUPPORTED)
        if guessed is not None and guessed.mime in ALLOWED_SNIFFED:
            return ALLOWED_SNIFFED[guessed.mime]

        extension = Path(filename).suffix.lower()
        if extension == ".ipynb":
            notebook_mime = AttachmentService._sniff_ipynb(data)
            if notebook_mime is not None:
                return notebook_mime, ".ipynb"
            raise AttachmentValidationError(_UNSUPPORTED)

        if extension in {".docx", ".xlsx", ".pptx"}:
            office_mime = AttachmentService._sniff_ooxml(data)
            if office_mime == DOCX_MIME and extension == ".docx":
                return office_mime, ".docx"
            if office_mime == XLSX_MIME and extension == ".xlsx":
                return office_mime, ".xlsx"
            if office_mime == PPTX_MIME and extension == ".pptx":
                return office_mime, ".pptx"
            raise AttachmentValidationError(_UNSUPPORTED)

        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise AttachmentValidationError(_UNSUPPORTED) from exc

        if extension not in TEXT_EXTENSIONS:
            raise AttachmentValidationError(_UNSUPPORTED)
        return TEXT_EXTENSIONS[extension]

    def _to_out(self, attachment: Attachment) -> AttachmentOut:
        return AttachmentOut(
            id=attachment.id,
            note_id=attachment.note_id,
            # The column is constrained to the valid targets at every write.
            target_type=cast(AttachmentTarget, attachment.target_type),
            target_id=attachment.target_id,
            purpose=attachment.purpose,
            file_name=attachment.file_name,
            mime=attachment.mime,
            size_bytes=attachment.size_bytes,
            sha256=attachment.sha256,
            preview_safe=attachment.preview_safe,
            created_at=attachment.created_at,
            download_url=f"/api/attachments/{attachment.id}/blob",
        )

    async def upload(
        self, target_type: str, target_id: str, upload: UploadFile,
        purpose: str = "reference",
    ) -> AttachmentOut:
        if target_type not in VALID_TARGETS:
            raise AttachmentValidationError(
                f"Unknown attachment target type: {target_type}"
            )
        if purpose not in VALID_PURPOSES:
            raise AttachmentValidationError("Choose a supported file purpose")
        data = await upload.read(MAX_ATTACHMENT_BYTES + 1)
        if len(data) > MAX_ATTACHMENT_BYTES:
            raise AttachmentTooLargeError("Attachments must be 10 MB or smaller")
        if not data:
            raise AttachmentValidationError("The file is empty")

        filename = Path(upload.filename or "attachment").name
        mime, extension = self._sniff(filename, data)
        attachment_id = new_id()
        storage_path = f"{attachment_id}{extension}"

        with self.context.db.session() as session:
            self._ensure_target(session, target_type, target_id)
            count = session.scalar(
                select(func.count())
                .select_from(Attachment)
                .where(
                    Attachment.target_type == target_type,
                    Attachment.target_id == target_id,
                )
            )
            if (count or 0) >= MAX_ATTACHMENTS_PER_TARGET:
                raise AttachmentLimitError(
                    "A target can have at most "
                    f"{MAX_ATTACHMENTS_PER_TARGET} attachments"
                )

            target = self.context.paths.attachments / storage_path
            temp = target.with_name(target.name + ".tmp")
            try:
                temp.write_bytes(data)
                os.replace(temp, target)
            finally:
                temp.unlink(missing_ok=True)

            attachment = Attachment(
                id=attachment_id,
                note_id=target_id if target_type == "note" else None,
                target_type=target_type,
                target_id=target_id,
                purpose=purpose,
                file_name=filename[:255] or f"attachment{extension}",
                mime=mime,
                size_bytes=len(data),
                storage_path=storage_path,
                sha256=hashlib.sha256(data).hexdigest(),
                # Everything with an existing preview (PDF, images, text)
                # previews; DOCX/XLSX/notebooks have no preview yet.
                preview_safe=mime not in {DOCX_MIME, XLSX_MIME, IPYNB_MIME},
            )
            session.add(attachment)
            session.commit()
            session.refresh(attachment)
            return self._to_out(attachment)

    async def upload_to_note(self, note_id: str, upload: UploadFile) -> AttachmentOut:
        return await self.upload("note", note_id, upload)

    def list_for_target(
        self, target_type: str, target_id: str
    ) -> list[AttachmentOut]:
        if target_type not in VALID_TARGETS:
            raise AttachmentValidationError(
                f"Unknown attachment target type: {target_type}"
            )
        with self.context.db.session() as session:
            self._ensure_target(session, target_type, target_id)
            attachments = list(
                session.scalars(
                    select(Attachment)
                    .where(
                        Attachment.target_type == target_type,
                        Attachment.target_id == target_id,
                    )
                    .order_by(Attachment.created_at, Attachment.id)
                ).all()
            )
            return [self._to_out(attachment) for attachment in attachments]

    def list_for_note(self, note_id: str) -> list[AttachmentOut]:
        return self.list_for_target("note", note_id)

    def get_for_note(self, note_id: str) -> AttachmentOut:
        attachments = self.list_for_note(note_id)
        if not attachments:
            raise AttachmentNotFoundError("This note has no attachment")
        return attachments[0]

    def path_for(self, attachment_id: str) -> tuple[Attachment, Path]:
        with self.context.db.session() as session:
            attachment = session.get(Attachment, attachment_id)
            if attachment is None:
                raise AttachmentNotFoundError("Attachment not found")
            root = self.context.paths.attachments.resolve()
            path = (root / attachment.storage_path).resolve()
            if not path.is_relative_to(root):
                raise AttachmentValidationError("Invalid attachment path")
            if not path.is_file():
                raise AttachmentNotFoundError("Attachment file is missing")
            session.expunge(attachment)
            return attachment, path

    def _delete_rows(self, session, attachments: list[Attachment]) -> None:  # noqa: ANN001
        paths = [
            self.context.paths.attachments / attachment.storage_path
            for attachment in attachments
        ]
        for attachment in attachments:
            session.delete(attachment)
        session.commit()
        for path in paths:
            try:
                resolved = path.resolve()
                if resolved.is_relative_to(
                    self.context.paths.attachments.resolve()
                ):
                    resolved.unlink(missing_ok=True)
            except OSError:
                pass

    def delete_for_note(self, note_id: str) -> None:
        with self.context.db.session() as session:
            self._ensure_target(session, "note", note_id)
            attachments = list(
                session.scalars(
                    select(Attachment).where(Attachment.note_id == note_id)
                ).all()
            )
            if not attachments:
                raise AttachmentNotFoundError("This note has no attachment")
            self._delete_rows(session, attachments)

    def delete(self, attachment_id: str) -> None:
        with self.context.db.session() as session:
            attachment = session.get(Attachment, attachment_id)
            if attachment is None:
                raise AttachmentNotFoundError("Attachment not found")
            self._delete_rows(session, [attachment])
