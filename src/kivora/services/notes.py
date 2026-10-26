from __future__ import annotations

from typing import TYPE_CHECKING, cast

from sqlalchemy import select
from sqlalchemy.orm import selectinload

from kivora.core.context import AppContext
from kivora.models import (
    Assignment,
    Attachment,
    Course,
    Note,
    NoteSummaryRecord,
    utcnow,
)
from kivora.schemas import (
    AttachmentOut,
    NoteCreate,
    NoteOut,
    NoteSummary,
    NoteSummaryRecordOut,
    NoteUpdate,
)

if TYPE_CHECKING:
    from kivora.services.attachments import AttachmentTarget

MAX_NOTE_BYTES = 1_048_576


class NoteNotFoundError(LookupError):
    pass


class NoteValidationError(ValueError):
    pass


class NoteTooLargeError(ValueError):
    pass


class NoteStaleError(RuntimeError):
    def __init__(self, server_version: int, server_body: str) -> None:
        super().__init__("The note was changed elsewhere")
        self.server_version = server_version
        self.server_body = server_body


class NoteService:
    def __init__(self, context: AppContext) -> None:
        self.context = context

    def _base_query(self):  # noqa: ANN201
        return (
            select(Note)
            .where(Note.deleted_at.is_(None))
            .options(
                selectinload(Note.course),
                selectinload(Note.assignment),
                selectinload(Note.attachments),
            )
        )

    def _find_model(self, session, note_id: str) -> Note:  # noqa: ANN001
        note = session.scalar(self._base_query().where(Note.id == note_id))
        if note is None:
            raise NoteNotFoundError("Note not found")
        return note

    @staticmethod
    def _ensure_course(session, course_id: str) -> Course:  # noqa: ANN001
        course = session.scalar(
            select(Course).where(
                Course.id == course_id, Course.deleted_at.is_(None)
            )
        )
        if course is None:
            raise NoteValidationError("Course not found")
        return course

    @staticmethod
    def _ensure_assignment(session, assignment_id: str) -> Assignment:  # noqa: ANN001
        assignment = session.scalar(
            select(Assignment).where(
                Assignment.id == assignment_id,
                Assignment.deleted_at.is_(None),
            )
        )
        if assignment is None:
            raise NoteValidationError("Assignment not found")
        return assignment

    @staticmethod
    def _normalize_tags(tags: list[str]) -> list[str]:
        result: list[str] = []
        seen: set[str] = set()
        for raw in tags:
            tag = " ".join(raw.strip().split())
            if not tag:
                continue
            key = tag.casefold()
            if key in seen:
                continue
            seen.add(key)
            result.append(tag)
        return result[:8]

    @staticmethod
    def _attachment_out(attachment: Attachment) -> AttachmentOut:
        return AttachmentOut(
            id=attachment.id,
            note_id=attachment.note_id,
            # The column is constrained to the valid targets at every write.
            target_type=cast("AttachmentTarget", attachment.target_type),
            target_id=attachment.target_id,
            file_name=attachment.file_name,
            mime=attachment.mime,
            size_bytes=attachment.size_bytes,
            sha256=attachment.sha256,
            preview_safe=attachment.preview_safe,
            created_at=attachment.created_at,
            download_url=f"/api/attachments/{attachment.id}/blob",
        )

    def _to_out(self, note: Note) -> NoteOut:
        attachments = [
            self._attachment_out(attachment)
            for attachment in sorted(
                note.attachments or [], key=lambda item: (item.created_at, item.id)
            )
        ]
        return NoteOut(
            id=note.id,
            title=note.title,
            body=note.body,
            body_bytes=note.body_bytes,
            version=note.version,
            last_saved_at=note.last_saved_at,
            course_id=note.course_id,
            course_name=note.course.name if note.course else None,
            course_color=note.course.color if note.course else None,
            assignment_id=note.assignment_id,
            assignment_title=note.assignment.title if note.assignment else None,
            lecture_title=note.lecture_title,
            attachments=attachments,
            attachment=attachments[0] if attachments else None,
            summary=note.summary,
            summary_version=note.summary_version,
            summary_stale=bool(
                note.summary
                and note.summary_version is not None
                and note.summary_version != note.version
            ),
            tags=list(note.tags or []),
            created_at=note.created_at,
            updated_at=note.updated_at,
        )

    @staticmethod
    def _to_summary(note: Note) -> NoteSummary:
        return NoteSummary(
            id=note.id,
            title=note.title,
            updated_at=note.updated_at,
            course_id=note.course_id,
            course_name=note.course.name if note.course else None,
            course_color=note.course.color if note.course else None,
            assignment_id=note.assignment_id,
            assignment_title=note.assignment.title if note.assignment else None,
            lecture_title=note.lecture_title,
            has_attachment=bool(note.attachments),
            attachment_count=len(note.attachments or []),
            tags=list(note.tags or []),
        )

    def list(
        self,
        course_id: str | None = None,
        assignment_id: str | None = None,
        limit: int = 50,
    ) -> list[NoteSummary]:
        query = self._base_query()
        if course_id:
            query = query.where(Note.course_id == course_id)
        if assignment_id:
            query = query.where(Note.assignment_id == assignment_id)
        query = query.order_by(Note.updated_at.desc()).limit(limit)
        with self.context.db.session() as session:
            notes = list(session.scalars(query).all())
            return [self._to_summary(note) for note in notes]

    def get(self, note_id: str) -> NoteOut:
        with self.context.db.session() as session:
            return self._to_out(self._find_model(session, note_id))

    def list_summaries(self, note_id: str, limit: int = 20) -> list[NoteSummaryRecordOut]:
        with self.context.db.session() as session:
            self._find_model(session, note_id)
            records = list(
                session.scalars(
                    select(NoteSummaryRecord)
                    .where(NoteSummaryRecord.note_id == note_id)
                    .order_by(
                        NoteSummaryRecord.created_at.desc(),
                        NoteSummaryRecord.id.desc(),
                    )
                    .limit(limit)
                ).all()
            )
            return [
                NoteSummaryRecordOut(
                    id=record.id,
                    summary=record.summary,
                    source_version=record.source_version,
                    agent_run_id=record.agent_run_id,
                    created_at=record.created_at,
                )
                for record in records
            ]

    def create(self, data: NoteCreate) -> NoteOut:
        title = data.title.strip() or "Untitled"
        body = data.body
        body_bytes = len(body.encode("utf-8"))
        if body_bytes > MAX_NOTE_BYTES:
            raise NoteTooLargeError("Note body must be at most 1 MB")

        with self.context.db.session() as session:
            course_id = data.course_id
            if data.assignment_id:
                assignment = self._ensure_assignment(session, data.assignment_id)
                if course_id and assignment.course_id != course_id:
                    raise NoteValidationError(
                        "The assignment does not belong to that course"
                    )
                course_id = course_id or assignment.course_id
            if course_id:
                self._ensure_course(session, course_id)

            now = utcnow()
            note = Note(
                title=title,
                body=body,
                body_bytes=body_bytes,
                version=1,
                course_id=course_id,
                assignment_id=data.assignment_id,
                lecture_title=(data.lecture_title or "").strip() or None,
                tags=self._normalize_tags(data.tags),
                last_saved_at=now,
            )
            session.add(note)
            session.commit()
            return self._to_out(self._find_model(session, note.id))

    def update(self, note_id: str, data: NoteUpdate) -> NoteOut:
        with self.context.db.session() as session:
            note = self._find_model(session, note_id)
            if data.version != note.version:
                raise NoteStaleError(note.version, note.body)

            fields = data.model_fields_set

            if "title" in fields and data.title is not None:
                title = data.title.strip()
                if not title:
                    raise NoteValidationError("Note title is required")
                note.title = title

            if "body" in fields and data.body is not None:
                body_bytes = len(data.body.encode("utf-8"))
                if body_bytes > MAX_NOTE_BYTES:
                    raise NoteTooLargeError("Note body must be at most 1 MB")
                note.body = data.body
                note.body_bytes = body_bytes

            if "course_id" in fields:
                if data.course_id:
                    self._ensure_course(session, data.course_id)
                    note.course_id = data.course_id
                else:
                    note.course_id = None

            if "assignment_id" in fields:
                if data.assignment_id:
                    assignment = self._ensure_assignment(session, data.assignment_id)
                    if note.course_id and assignment.course_id != note.course_id:
                        raise NoteValidationError(
                            "The assignment does not belong to that course"
                        )
                    note.assignment_id = data.assignment_id
                    note.course_id = note.course_id or assignment.course_id
                else:
                    note.assignment_id = None

            if "tags" in fields and data.tags is not None:
                note.tags = self._normalize_tags(data.tags)

            if "lecture_title" in fields:
                note.lecture_title = (data.lecture_title or "").strip() or None

            if "assignment_id" not in fields and note.assignment_id:
                assignment = session.get(Assignment, note.assignment_id)
                if (
                    assignment is None
                    or assignment.deleted_at is not None
                    or note.course_id is None
                    or assignment.course_id != note.course_id
                ):
                    note.assignment_id = None

            note.version += 1
            note.last_saved_at = utcnow()
            session.commit()
            return self._to_out(self._find_model(session, note_id))

    def delete(self, note_id: str) -> None:
        with self.context.db.session() as session:
            note = self._find_model(session, note_id)
            attachments = list(note.attachments or [])
            note.deleted_at = utcnow()
            for attachment in attachments:
                path = self.context.paths.attachments / attachment.storage_path
                try:
                    resolved = path.resolve()
                    if resolved.is_relative_to(
                        self.context.paths.attachments.resolve()
                    ):
                        resolved.unlink(missing_ok=True)
                except OSError:
                    pass
                session.delete(attachment)
            session.commit()
