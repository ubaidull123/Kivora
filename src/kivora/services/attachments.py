from __future__ import annotations

import hashlib
import os
from pathlib import Path

import filetype
from fastapi import UploadFile
from sqlalchemy import select

from kivora.core.context import AppContext
from kivora.core.ids import new_id
from kivora.models import Attachment, Note
from kivora.schemas import AttachmentOut

MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024

ALLOWED_SNIFFED: dict[str, tuple[str, str]] = {
    "application/pdf": ("application/pdf", ".pdf"),
    "image/png": ("image/png", ".png"),
    "image/jpeg": ("image/jpeg", ".jpg"),
}

TEXT_EXTENSIONS: dict[str, tuple[str, str]] = {
    ".txt": ("text/plain", ".txt"),
    ".md": ("text/markdown", ".md"),
}


class AttachmentNotFoundError(LookupError):
    pass


class AttachmentExistsError(ValueError):
    pass


class AttachmentValidationError(ValueError):
    pass


class AttachmentTooLargeError(ValueError):
    pass


class AttachmentService:
    def __init__(self, context: AppContext) -> None:
        self.context = context

    @staticmethod
    def _ensure_note(session, note_id: str) -> Note:  # noqa: ANN001
        note = session.scalar(
            select(Note).where(Note.id == note_id, Note.deleted_at.is_(None))
        )
        if note is None:
            raise AttachmentNotFoundError("Note not found")
        return note

    @staticmethod
    def _sniff(filename: str, data: bytes) -> tuple[str, str]:
        guessed = filetype.guess(data)
        if guessed is not None:
            if guessed.mime not in ALLOWED_SNIFFED:
                raise AttachmentValidationError(
                    "Only PDF, PNG, JPEG, TXT, and Markdown files are allowed"
                )
            return ALLOWED_SNIFFED[guessed.mime]

        try:
            data.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise AttachmentValidationError(
                "Only PDF, PNG, JPEG, TXT, and Markdown files are allowed"
            ) from exc

        extension = Path(filename).suffix.lower()
        if extension not in TEXT_EXTENSIONS:
            raise AttachmentValidationError(
                "Only PDF, PNG, JPEG, TXT, and Markdown files are allowed"
            )
        return TEXT_EXTENSIONS[extension]

    def _to_out(self, attachment: Attachment) -> AttachmentOut:
        return AttachmentOut(
            id=attachment.id,
            note_id=attachment.note_id,
            file_name=attachment.file_name,
            mime=attachment.mime,
            size_bytes=attachment.size_bytes,
            sha256=attachment.sha256,
            preview_safe=attachment.preview_safe,
            created_at=attachment.created_at,
            download_url=f"/api/attachments/{attachment.id}/blob",
        )

    async def upload(self, note_id: str, upload: UploadFile) -> AttachmentOut:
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
            self._ensure_note(session, note_id)
            existing = session.scalar(
                select(Attachment).where(Attachment.note_id == note_id)
            )
            if existing is not None:
                raise AttachmentExistsError(
                    "This note already has an attachment"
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
                note_id=note_id,
                file_name=filename[:255] or f"attachment{extension}",
                mime=mime,
                size_bytes=len(data),
                storage_path=storage_path,
                sha256=hashlib.sha256(data).hexdigest(),
                preview_safe=True,
            )
            session.add(attachment)
            session.commit()
            session.refresh(attachment)
            return self._to_out(attachment)

    def get_for_note(self, note_id: str) -> AttachmentOut:
        with self.context.db.session() as session:
            self._ensure_note(session, note_id)
            attachment = session.scalar(
                select(Attachment).where(Attachment.note_id == note_id)
            )
            if attachment is None:
                raise AttachmentNotFoundError("This note has no attachment")
            return self._to_out(attachment)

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

    def delete_for_note(self, note_id: str) -> None:
        with self.context.db.session() as session:
            self._ensure_note(session, note_id)
            attachment = session.scalar(
                select(Attachment).where(Attachment.note_id == note_id)
            )
            if attachment is None:
                raise AttachmentNotFoundError("This note has no attachment")
            path = self.context.paths.attachments / attachment.storage_path
            session.delete(attachment)
            session.commit()
            try:
                resolved = path.resolve()
                if resolved.is_relative_to(
                    self.context.paths.attachments.resolve()
                ):
                    resolved.unlink(missing_ok=True)
            except OSError:
                pass
