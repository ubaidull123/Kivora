from __future__ import annotations

import base64
import contextlib
import csv
import hashlib
import io
import json
import os
import shutil
import sqlite3
import tempfile
import time
import zipfile
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from datetime import time as dt_time
from pathlib import Path, PurePosixPath
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from kivora import __version__
from kivora.artifacts import default_registry
from kivora.core.config import AppConfig
from kivora.core.context import AppContext
from kivora.core.db import Database
from kivora.core.ids import new_id
from kivora.models import (
    AgentRun,
    Artifact,
    Assignment,
    Attachment,
    ChecklistItem,
    Course,
    Note,
    NoteSummaryRecord,
    utcnow,
)
from kivora.services.notes import MAX_NOTE_BYTES
from kivora.services.time import timezone_or_utc

DATA_FORMAT = "kivora-export"
DATA_VERSION = 1
BACKUP_KIND = "kivora-backup"
BACKUP_VERSION = 1
MAX_BACKUP_BYTES = 250 * 1024 * 1024
MAX_BACKUP_FILES = 5_000
MAX_IMPORT_BYTES = 20 * 1024 * 1024
BACKUP_INTERVAL_SECONDS = 24 * 60 * 60
MAX_JSON_EMBED_BYTES = 8 * 1024 * 1024
RESET_PHRASE = "DELETE ALL DATA"
DEFAULT_ASSIGNMENT_TIME = dt_time(23, 59)


class DataError(ValueError):
    pass


class DataImportError(ValueError):
    def __init__(self, errors: list[dict[str, str]]) -> None:
        super().__init__("The import could not be applied")
        self.errors = errors


class DataRestoreError(ValueError):
    pass


@dataclass
class ImportResult:
    dry_run: bool
    courses_created: int = 0
    courses_reused: int = 0
    assignments_created: int = 0
    notes_created: int = 0
    checklist_created: int = 0
    warnings: list[str] = field(default_factory=list)

    attachments_created: int = 0
    artifacts_created: int = 0
    summaries_created: int = 0

    def as_dict(self) -> dict[str, Any]:
        return {
            "dry_run": self.dry_run,
            "courses_created": self.courses_created,
            "courses_reused": self.courses_reused,
            "assignments_created": self.assignments_created,
            "notes_created": self.notes_created,
            "checklist_created": self.checklist_created,
            "attachments_created": self.attachments_created,
            "artifacts_created": self.artifacts_created,
            "summaries_created": self.summaries_created,
            "warnings": self.warnings,
        }


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _export_config(context: AppContext) -> dict[str, Any]:
    return context.config.model_dump(
        mode="json",
        exclude={"ai": {"key_saved", "key_hint"}},
    )


def _embed_file(folder: Path, storage_path: str | None, budget: int) -> tuple[str | None, int]:
    if not storage_path or budget <= 0:
        return None, budget
    root = folder.resolve()
    path = (root / storage_path).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        return None, budget
    size = path.stat().st_size
    if size > budget:
        return None, budget
    return base64.b64encode(path.read_bytes()).decode("ascii"), budget - size


def build_export(
    context: AppContext, *, include_files: bool = False
) -> dict[str, Any]:
    """Build the portable, non-secret JSON export for one workspace."""
    with context.db.session() as session:
        courses = list(
            session.scalars(
                select(Course)
                .where(Course.deleted_at.is_(None))
                .order_by(Course.position, func.lower(Course.name))
            ).all()
        )
        assignments = list(
            session.scalars(
                select(Assignment)
                .where(Assignment.deleted_at.is_(None))
                .options(selectinload(Assignment.checklist))
                .order_by(Assignment.due_at, Assignment.position)
            ).all()
        )
        notes = list(
            session.scalars(
                select(Note)
                .where(Note.deleted_at.is_(None))
                .options(
                    selectinload(Note.attachments),
                    selectinload(Note.summary_history),
                )
                .order_by(Note.updated_at.desc())
            ).all()
        )
        artifacts = list(
            session.scalars(
                select(Artifact)
                .where(Artifact.deleted_at.is_(None))
                .order_by(Artifact.created_at.desc())
            ).all()
        )
        runs = list(
            session.scalars(
                select(AgentRun).order_by(AgentRun.started_at.desc()).limit(500)
            ).all()
        )
        course_ids = [course.id for course in courses]
        assignment_ids = [assignment.id for assignment in assignments]
        target_attachments = list(
            session.scalars(
                select(Attachment)
                .where(
                    Attachment.target_type.in_(["course", "assignment"]),
                )
                .order_by(Attachment.created_at, Attachment.id)
            ).all()
        )
        course_attachments: dict[str, list[Attachment]] = {}
        assignment_attachments: dict[str, list[Attachment]] = {}
        for item in target_attachments:
            if item.target_type == "course" and item.target_id in course_ids:
                course_attachments.setdefault(item.target_id, []).append(item)
            elif item.target_type == "assignment" and item.target_id in assignment_ids:
                assignment_attachments.setdefault(item.target_id, []).append(item)

        def _serialize_attachment(attachment: Attachment) -> dict[str, Any]:
            return {
                "file_name": attachment.file_name,
                "mime": attachment.mime,
                "size_bytes": attachment.size_bytes,
                "sha256": attachment.sha256,
                "storage_path": attachment.storage_path,
                "purpose": attachment.purpose,
            }

        counts = {
            "courses": len(courses),
            "assignments": len(assignments),
            "notes": len(notes),
            "artifacts": len(artifacts),
            "attachments": (
                sum(len(note.attachments or []) for note in notes)
                + sum(len(items) for items in course_attachments.values())
                + sum(len(items) for items in assignment_attachments.values())
            ),
            "agent_runs": len(runs),
        }
        data: dict[str, Any] = {
            "format": DATA_FORMAT,
            "version": DATA_VERSION,
            "app_version": __version__,
            "exported_at": datetime.now(UTC).isoformat(),
            "counts": counts,
            "config": _export_config(context),
            "courses": [
                {
                    "id": course.id,
                    "name": course.name,
                    "code": course.code,
                    "term": course.term,
                    "color": course.color,
                    "description": course.description,
                    "position": course.position,
                    "created_at": _iso(course.created_at),
                    "updated_at": _iso(course.updated_at),
                    "attachments": [
                        _serialize_attachment(attachment)
                        for attachment in course_attachments.get(course.id, [])
                    ],
                }
                for course in courses
            ],
            "assignments": [
                {
                    "id": assignment.id,
                    "course_id": assignment.course_id,
                    "title": assignment.title,
                    "description": assignment.description,
                    "due_at": _iso(assignment.due_at),
                    "timezone": assignment.timezone,
                    "status": assignment.status,
                    "priority": assignment.priority,
                    "position": assignment.position,
                    "created_at": _iso(assignment.created_at),
                    "updated_at": _iso(assignment.updated_at),
                    "checklist": [
                        {
                            "text": item.text,
                            "done": item.done,
                            "position": item.position,
                        }
                        for item in sorted(
                            assignment.checklist or [],
                            key=lambda item: item.position,
                        )
                    ],
                    "attachments": [
                        _serialize_attachment(attachment)
                        for attachment in assignment_attachments.get(assignment.id, [])
                    ],
                }
                for assignment in assignments
            ],
            "notes": [
                {
                    "id": note.id,
                    "course_id": note.course_id,
                    "assignment_id": note.assignment_id,
                    "title": note.title,
                    "lecture_title": note.lecture_title,
                    "body": note.body,
                    "body_bytes": note.body_bytes,
                    "version": note.version,
                    "summary": note.summary,
                    "tags": list(note.tags or []),
                    "summaries": [
                        {
                            "summary": record.summary,
                            "source_version": record.source_version,
                            "agent_run_id": record.agent_run_id,
                            "created_at": _iso(record.created_at),
                        }
                        for record in sorted(
                            note.summary_history or [],
                            key=lambda item: item.created_at,
                            reverse=True,
                        )
                    ],
                    "last_saved_at": _iso(note.last_saved_at),
                    "created_at": _iso(note.created_at),
                    "updated_at": _iso(note.updated_at),
                    "attachments": [
                        _serialize_attachment(attachment)
                        for attachment in sorted(
                            note.attachments or [],
                            key=lambda item: (item.created_at, item.id),
                        )
                    ],
                    "attachment": (
                        _serialize_attachment(note.attachments[0])
                        if note.attachments
                        else None
                    ),
                }
                for note in notes
            ],
            "artifacts": [
                {
                    "id": artifact.id,
                    "note_id": artifact.note_id,
                    "assignment_id": artifact.assignment_id,
                    "format": artifact.format,
                    "title": artifact.title,
                    "mime": artifact.mime,
                    "size_bytes": artifact.size_bytes,
                    "status": artifact.status,
                    "checksum_sha256": artifact.checksum_sha256,
                    "storage_path": artifact.storage_path,
                    "validation": artifact.validation_json,
                    "created_at": _iso(artifact.created_at),
                    "updated_at": _iso(artifact.updated_at),
                }
                for artifact in artifacts
            ],
            "agent_runs": [
                {
                    "id": run.id,
                    "agent_type": run.agent_type,
                    "input_ref_type": run.input_ref_type,
                    "input_ref_id": run.input_ref_id,
                    "prompt_hash": run.prompt_hash,
                    "provider": run.provider,
                    "model": run.model,
                    "input_tokens": run.input_tokens,
                    "output_tokens": run.output_tokens,
                    "duration_ms": run.duration_ms,
                    "status": run.status,
                    "error_code": run.error_code,
                    "started_at": _iso(run.started_at),
                    "finished_at": _iso(run.finished_at),
                }
                for run in runs
            ],
        }
        data["files_included"] = include_files
        data["file_warnings"] = []
        if include_files:
            budget = MAX_JSON_EMBED_BYTES
            for group in (data["courses"], data["assignments"], data["notes"]):
                for owner in group:
                    for attachment in owner.get("attachments") or []:
                        encoded, budget = _embed_file(
                            context.paths.attachments,
                            attachment.get("storage_path"),
                            budget,
                        )
                        if encoded is None:
                            data["file_warnings"].append(
                                f"Attachment {attachment.get('file_name', 'file')} skipped: JSON file budget exceeded."
                            )
                        else:
                            attachment["content_base64"] = encoded
                    if (
                        isinstance(owner.get("attachment"), dict)
                        and owner.get("attachments")
                        and "content_base64" in owner["attachments"][0]
                    ):
                        owner["attachment"]["content_base64"] = owner["attachments"][0][
                            "content_base64"
                        ]
            for artifact in data["artifacts"]:
                encoded, budget = _embed_file(
                    context.paths.artifacts,
                    artifact.get("storage_path"),
                    budget,
                )
                if encoded is None:
                    data["file_warnings"].append(
                        f"Artifact {artifact.get('title', 'file')} skipped: JSON file budget exceeded."
                    )
                else:
                    artifact["content_base64"] = encoded
        return data


def export_json_bytes(
    context: AppContext, *, include_files: bool = False
) -> bytes:
    return json.dumps(
        build_export(context, include_files=include_files),
        ensure_ascii=False,
        indent=2,
    ).encode("utf-8")


def export_assignments_csv(context: AppContext) -> bytes:
    data = build_export(context)
    course_names = {course["id"]: course for course in data["courses"]}
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer)
    writer.writerow(
        [
            "course",
            "course_code",
            "course_term",
            "title",
            "description",
            "due_at",
            "status",
            "priority",
            "checklist",
        ]
    )
    for assignment in data["assignments"]:
        course = course_names.get(assignment["course_id"], {})
        writer.writerow(
            [
                course.get("name") or "",
                course.get("code") or "",
                course.get("term") or "",
                assignment["title"],
                assignment["description"] or "",
                assignment["due_at"] or "",
                assignment["status"],
                assignment["priority"],
                "; ".join(item["text"] for item in assignment["checklist"]),
            ]
        )
    return buffer.getvalue().encode("utf-8")


def _manifest(context: AppContext, data: dict[str, Any], kind: str) -> dict[str, Any]:
    return {
        "kind": kind,
        "format_version": BACKUP_VERSION if kind == BACKUP_KIND else DATA_VERSION,
        "app_version": __version__,
        "created_at": datetime.now(UTC).isoformat(),
        "counts": data["counts"],
        "profile_name": context.config.profile_name,
        "timezone": context.config.timezone,
    }


def _write_zip(
    context: AppContext,
    data: dict[str, Any],
    *,
    kind: str,
    database: Path | None = None,
    checkpoints: Path | None = None,
) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(
            "manifest.json",
            json.dumps(_manifest(context, data, kind), indent=2, ensure_ascii=False),
        )
        archive.writestr(
            "data.json",
            json.dumps(data, ensure_ascii=False, indent=2),
        )
        archive.writestr(
            "config.json",
            json.dumps(_export_config(context), indent=2, ensure_ascii=False),
        )
        archive.writestr(
            "assignments.csv",
            export_assignments_csv(context).decode("utf-8"),
        )
        archive.writestr(
            "README.txt",
            (
                "Kivora local workspace export\n"
                f"Created: {datetime.now(UTC).isoformat()}\n\n"
                "Contents:\n"
                "- manifest.json: format and counts\n"
                "- data.json: courses, assignments, notes, artifact metadata\n"
                "- assignments.csv: spreadsheet-friendly assignments\n"
                "- config.json: profile and non-secret settings\n"
                "- artifacts/: generated files\n"
                "- attachments/: note attachments\n"
                + ("- kivora.db: complete SQLite backup\n" if database else "")
                + (
                    "- agent-checkpoints.sqlite3: LangGraph agent state\n"
                    if checkpoints
                    else ""
                )
                + "\nNo API key is included. Keys stay in the OS credential store.\n"
            ),
        )
        if database is not None:
            archive.write(database, "kivora.db")
        if checkpoints is not None and checkpoints.is_file():
            archive.write(checkpoints, "agent-checkpoints.sqlite3")

        for artifact in data["artifacts"]:
            storage_path = artifact.get("storage_path")
            if not storage_path:
                continue
            source = context.paths.artifacts / storage_path
            if source.is_file():
                archive.write(source, f"artifacts/{Path(storage_path).name}")

        written_attachments: set[str] = set()
        for group in (data.get("courses") or [], data.get("assignments") or [], data.get("notes") or []):
            for owner in group:
                attachments = owner.get("attachments") or []
                if not attachments and owner.get("attachment"):
                    attachments = [owner["attachment"]]
                for attachment in attachments:
                    storage_path = attachment.get("storage_path")
                    if not storage_path:
                        continue
                    arcname = f"attachments/{Path(storage_path).name}"
                    if arcname in written_attachments:
                        continue
                    source = context.paths.attachments / storage_path
                    if source.is_file():
                        archive.write(source, arcname)
                        written_attachments.add(arcname)
        if database is not None:
            with context.db.session() as session:
                all_paths = list(session.scalars(select(Attachment.storage_path)).all())
            for storage_path in all_paths:
                if not storage_path:
                    continue
                arcname = f"attachments/{Path(storage_path).name}"
                if arcname in written_attachments:
                    continue
                source = context.paths.attachments / storage_path
                if source.is_file():
                    archive.write(source, arcname)
                    written_attachments.add(arcname)
    return buffer.getvalue()


def export_zip_bytes(context: AppContext) -> bytes:
    return _write_zip(context, build_export(context), kind=DATA_FORMAT)


def _backup_metadata(path: Path) -> dict[str, Any]:
    stat = path.stat()
    return {
        "name": path.name,
        "size_bytes": stat.st_size,
        "created_at": datetime.fromtimestamp(stat.st_mtime, UTC).isoformat(),
        "download_url": f"/api/data/backups/{path.name}",
    }


def prune_backups(context: AppContext, keep: int | None = None) -> None:
    keep = keep if keep is not None else context.config.backup_keep
    keep = max(1, min(50, keep))
    paths = sorted(
        (
            path
            for path in context.paths.backups.glob("kivora-backup-*.zip")
            if path.is_file()
        ),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    for path in paths[keep:]:
        path.unlink(missing_ok=True)


def maybe_auto_backup(context: AppContext) -> dict[str, Any] | None:
    if not context.config.backup_auto:
        return None
    backups = sorted(
        (
            path
            for path in context.paths.backups.glob("kivora-backup-*.zip")
            if path.is_file()
        ),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    if backups and time.time() - backups[0].stat().st_mtime < BACKUP_INTERVAL_SECONDS:
        return None
    return create_backup(context, reason="automatic")


def list_backups(context: AppContext) -> list[dict[str, Any]]:
    backups = sorted(
        (
            path
            for path in context.paths.backups.glob("kivora-backup-*.zip")
            if path.is_file()
        ),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    return [_backup_metadata(path) for path in backups]


def backup_path(context: AppContext, name: str) -> Path:
    if (
        Path(name).name != name
        or not name.endswith(".zip")
        or "\\" in name
        or ":" in name
        or "/" in name
    ):
        raise DataRestoreError("Invalid backup name")
    path = context.paths.backups / name
    if not path.is_file() or not path.resolve().is_relative_to(
        context.paths.backups.resolve()
    ):
        raise DataRestoreError("Backup not found")
    return path


def create_backup(context: AppContext, *, reason: str = "manual") -> dict[str, Any]:
    data = build_export(context)
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M%S")
    name = f"kivora-backup-{stamp}-{new_id()[-6:]}.zip"
    target = context.paths.backups / name
    temp_dir = Path(tempfile.mkdtemp(dir=context.paths.root, prefix=".backup-"))
    db_copy = temp_dir / "kivora.db"
    checkpoint_copy = temp_dir / "agent-checkpoints.sqlite3"
    try:
        source = sqlite3.connect(context.paths.database)
        destination = sqlite3.connect(db_copy)
        try:
            source.backup(destination)
        finally:
            destination.close()
            source.close()
        if context.paths.agent_checkpoints.is_file():
            source = sqlite3.connect(context.paths.agent_checkpoints)
            destination = sqlite3.connect(checkpoint_copy)
            try:
                source.backup(destination)
            finally:
                destination.close()
                source.close()
        payload = _write_zip(
            context,
            {**data, "backup_reason": reason},
            kind=BACKUP_KIND,
            database=db_copy,
            checkpoints=checkpoint_copy if checkpoint_copy.is_file() else None,
        )
        target.write_bytes(payload)
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
    prune_backups(context)
    return _backup_metadata(target)


def delete_backup(context: AppContext, name: str) -> None:
    backup_path(context, name).unlink(missing_ok=True)


def _validate_zip_names(archive: zipfile.ZipFile) -> None:
    names = archive.namelist()
    if not names:
        raise DataRestoreError("The backup is empty")
    if len(names) != len(set(names)):
        raise DataRestoreError("The backup contains duplicate entries")
    if len(names) > MAX_BACKUP_FILES:
        raise DataRestoreError("The backup contains too many files")
    total = 0
    for info in archive.infolist():
        raw_name = info.filename.replace("\\", "/")
        path = PurePosixPath(raw_name)
        if (
            path.is_absolute()
            or ".." in path.parts
            or not path.parts
            or ":" in raw_name
            or "\\" in info.filename
        ):
            raise DataRestoreError("The backup contains an unsafe path")
        allowed = (
            raw_name in {
                "manifest.json",
                "data.json",
                "config.json",
                "kivora.db",
                "agent-checkpoints.sqlite3",
                "README.txt",
                "assignments.csv",
            }
            or raw_name.startswith("artifacts/")
            or raw_name.startswith("attachments/")
        )
        if not allowed:
            raise DataRestoreError(f"Unexpected backup entry: {info.filename}")
        total += info.file_size
    if total > MAX_BACKUP_BYTES:
        raise DataRestoreError("The backup is larger than the 250 MB limit")


def _safe_extract(archive: zipfile.ZipFile, target: Path) -> None:
    for info in archive.infolist():
        raw_name = info.filename.replace("\\", "/")
        destination = (target / raw_name).resolve()
        if not destination.is_relative_to(target.resolve()):
            raise DataRestoreError("The backup contains an unsafe path")
        if info.is_dir():
            destination.mkdir(parents=True, exist_ok=True)
            continue
        destination.parent.mkdir(parents=True, exist_ok=True)
        with archive.open(info) as source, destination.open("wb") as output:
            shutil.copyfileobj(source, output)


def _validate_sqlite_integrity(path: Path, label: str = "backup database") -> set[str]:
    try:
        connection = sqlite3.connect(path)
        try:
            integrity = connection.execute("PRAGMA integrity_check").fetchone()
            if not integrity or integrity[0] != "ok":
                raise DataRestoreError(f"The {label} failed its integrity check")
            return {
                row[0]
                for row in connection.execute(
                    "SELECT name FROM sqlite_master WHERE type = 'table'"
                ).fetchall()
            }
        finally:
            connection.close()
    except sqlite3.DatabaseError as exc:
        raise DataRestoreError(f"The {label} is not a valid SQLite file") from exc


def _validate_backup_database(path: Path) -> None:
    tables = _validate_sqlite_integrity(path, "backup database")
    required = {"courses", "assignments", "notes", "artifacts", "attachments"}
    if not required.issubset(tables):
        raise DataRestoreError("The backup database is missing Kivora tables")


def restore_backup(context: AppContext, payload: bytes) -> dict[str, Any]:
    if len(payload) > MAX_BACKUP_BYTES:
        raise DataRestoreError("The backup is larger than the 250 MB limit")
    try:
        archive = zipfile.ZipFile(io.BytesIO(payload))
    except zipfile.BadZipFile as exc:
        raise DataRestoreError("That file is not a valid ZIP backup") from exc

    staging = Path(tempfile.mkdtemp(dir=context.paths.root, prefix=".restore-"))
    old_artifacts = context.paths.artifacts.with_name("artifacts.restore-old")
    old_attachments = context.paths.attachments.with_name("attachments.restore-old")
    old_database = context.paths.database.with_name("kivora.restore-old.db")
    old_config = context.paths.config.with_name("config.restore-old.json")
    old_checkpoints = context.paths.agent_checkpoints.with_name(
        "agent-checkpoints.restore-old.sqlite3"
    )
    for leftover in (old_database, old_config, old_checkpoints):
        leftover.unlink(missing_ok=True)
    for leftover in (old_artifacts, old_attachments):
        shutil.rmtree(leftover, ignore_errors=True)
    had_old_artifacts = context.paths.artifacts.exists()
    had_old_attachments = context.paths.attachments.exists()
    had_old_database = context.paths.database.exists()
    had_old_config = context.paths.config.exists()
    had_old_checkpoints = context.paths.agent_checkpoints.exists()
    swap_started = False
    safety: dict[str, Any] | None = None
    try:
        with archive:
            _validate_zip_names(archive)
            try:
                manifest = json.loads(archive.read("manifest.json"))
            except (KeyError, json.JSONDecodeError) as exc:
                raise DataRestoreError("The backup manifest is invalid") from exc
            if not isinstance(manifest, dict):
                raise DataRestoreError("The backup manifest is invalid")
            if manifest.get("kind") != BACKUP_KIND:
                raise DataRestoreError("That ZIP is an export, not a restorable backup")
            if manifest.get("format_version") != BACKUP_VERSION:
                raise DataRestoreError("That backup format version is not supported")
            _safe_extract(archive, staging)

        staged_db = staging / "kivora.db"
        if not staged_db.is_file():
            raise DataRestoreError("The backup is missing its database")
        _validate_backup_database(staged_db)
        staged_checkpoints = staging / "agent-checkpoints.sqlite3"
        if staged_checkpoints.is_file():
            _validate_sqlite_integrity(staged_checkpoints, "agent checkpoint database")
        try:
            staged_data = json.loads((staging / "data.json").read_text("utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise DataRestoreError("The backup data file is invalid") from exc
        staged_config: AppConfig | None = None
        if (staging / "config.json").is_file():
            try:
                staged_config = AppConfig.model_validate_json(
                    (staging / "config.json").read_text("utf-8")
                )
            except ValueError as exc:
                raise DataRestoreError("The backup config is invalid") from exc

        # Keep a recovery point in the backups folder before replacing anything.
        safety = create_backup(context, reason="pre-restore")

        swap_started = True
        context.db.close()
        if had_old_database:
            os.replace(context.paths.database, old_database)
        if had_old_config:
            os.replace(context.paths.config, old_config)
        if had_old_checkpoints:
            os.replace(context.paths.agent_checkpoints, old_checkpoints)

        if had_old_artifacts:
            os.replace(context.paths.artifacts, old_artifacts)
        if had_old_attachments:
            os.replace(context.paths.attachments, old_attachments)
        context.paths.artifacts.mkdir(parents=True, exist_ok=True)
        context.paths.attachments.mkdir(parents=True, exist_ok=True)
        if (staging / "artifacts").is_dir():
            shutil.copytree(
                staging / "artifacts",
                context.paths.artifacts,
                dirs_exist_ok=True,
            )
        if (staging / "attachments").is_dir():
            shutil.copytree(
                staging / "attachments",
                context.paths.attachments,
                dirs_exist_ok=True,
            )
        shutil.copy2(staged_db, context.paths.database)
        for suffix in ("-wal", "-shm"):
            Path(str(context.paths.database) + suffix).unlink(missing_ok=True)
        if staged_checkpoints.is_file():
            shutil.copy2(staged_checkpoints, context.paths.agent_checkpoints)
        else:
            context.paths.agent_checkpoints.unlink(missing_ok=True)
        for suffix in ("-wal", "-shm"):
            Path(str(context.paths.agent_checkpoints) + suffix).unlink(missing_ok=True)
        if staged_config is not None:
            context.config_store.save(staged_config)
        else:
            context.config_store.load()

        context.db = Database(context.paths.database)
        context.db.migrate()
        context.ensure_profile()
    except Exception:
        if not swap_started:
            raise
        # Put the previous state back if the swap failed partway through.
        with contextlib.suppress(Exception):
            context.db.close()
        if old_database.exists():
            if context.paths.database.exists():
                context.paths.database.unlink()
            os.replace(old_database, context.paths.database)
        if old_config.exists():
            if context.paths.config.exists():
                context.paths.config.unlink()
            os.replace(old_config, context.paths.config)
        if old_checkpoints.exists():
            if context.paths.agent_checkpoints.exists():
                context.paths.agent_checkpoints.unlink()
            os.replace(old_checkpoints, context.paths.agent_checkpoints)
        for current, previous, existed in (
            (context.paths.artifacts, old_artifacts, had_old_artifacts),
            (context.paths.attachments, old_attachments, had_old_attachments),
        ):
            if existed and previous.exists():
                if current.exists():
                    shutil.rmtree(current, ignore_errors=True)
                os.replace(previous, current)
            elif not existed and current.exists():
                shutil.rmtree(current, ignore_errors=True)
        context.paths.ensure()
        try:
            context.config_store.load()
            context.db = Database(context.paths.database)
            context.db.migrate()
            context.ensure_profile()
        except Exception:  # noqa: BLE001
            pass
        raise
    else:
        for path in (old_database, old_config, old_checkpoints):
            path.unlink(missing_ok=True)
        for path in (old_artifacts, old_attachments):
            shutil.rmtree(path, ignore_errors=True)
        counts = staged_data.get("counts", {})
        return {
            "restored": True,
            "counts": counts,
            "safety_backup": safety["name"] if safety else None,
            "message": "Backup restored. Reload the window to use the restored data.",
        }
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def _clean_text(
    value: Any,
    field_name: str,
    max_length: int,
    *,
    row: str,
    errors: list[dict[str, str]],
    required: bool = False,
) -> str | None:
    if value is None:
        if required:
            errors.append({"row": row, "message": f"{field_name} is required"})
        return None
    if not isinstance(value, str):
        errors.append({"row": row, "message": f"{field_name} must be text"})
        return None
    cleaned = value.strip()
    if required and not cleaned:
        errors.append({"row": row, "message": f"{field_name} is required"})
        return None
    if len(cleaned) > max_length:
        errors.append(
            {
                "row": row,
                "message": f"{field_name} must be at most {max_length} characters",
            }
        )
        return None
    return cleaned or None


def _parse_position(value: Any, row: str, errors: list[dict[str, str]]) -> int | None:
    if value is None or value == "":
        return None
    try:
        position = int(value)
    except (TypeError, ValueError):
        errors.append({"row": row, "message": "position must be a whole number"})
        return None
    if not 0 <= position <= 10_000:
        errors.append({"row": row, "message": "position must be between 0 and 10000"})
        return None
    return position


def _parse_due_at(
    value: Any,
    timezone: str,
    row: str,
    errors: list[dict[str, str]],
) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        errors.append({"row": row, "message": "due_at is required"})
        return None
    raw = value.strip().replace("Z", "+00:00")
    try:
        if len(raw) == 10:
            parsed_date = date.fromisoformat(raw)
            local = datetime.combine(
                parsed_date,
                DEFAULT_ASSIGNMENT_TIME,
                tzinfo=ZoneInfo(timezone),
            )
            return local.astimezone(UTC)
        parsed = datetime.fromisoformat(raw)
    except ValueError:
        errors.append(
            {
                "row": row,
                "message": "due_at must be an ISO date or date-time",
            }
        )
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=ZoneInfo(timezone))
    return parsed.astimezone(UTC)


def _decode_embedded_file(
    value: Any, row: str, errors: list[dict[str, str]]
) -> bytes | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        content = base64.b64decode(value, validate=True)
    except (ValueError, TypeError):
        errors.append({"row": row, "message": "embedded file is not valid base64"})
        return None
    if len(content) > MAX_IMPORT_BYTES:
        errors.append({"row": row, "message": "embedded file is too large"})
        return None
    return content


def _write_import_file(root: Path, storage_path: str, content: bytes) -> Path:
    target = (root / storage_path).resolve()
    target_root = root.resolve()
    if not target.is_relative_to(target_root):
        raise DataImportError(
            [{"row": "files", "message": "invalid embedded file path"}]
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    temp = target.with_name(target.name + ".tmp")
    try:
        temp.write_bytes(content)
        os.replace(temp, target)
    finally:
        temp.unlink(missing_ok=True)
    return target


def _parse_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "done"}
    return bool(value)


def _unwrap_import(payload: Any) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise DataImportError(
            [{"row": "file", "message": "The JSON root must be an object"}]
        )
    nested = payload.get("data")
    if isinstance(nested, dict) and not any(
        key in payload for key in ("courses", "assignments", "notes")
    ):
        payload = nested
    return payload


def _flatten_payload(payload: dict[str, Any]) -> tuple[list[Any], list[Any], list[Any]]:
    raw_courses = payload.get("courses", [])
    raw_assignments = payload.get("assignments", [])
    raw_notes = payload.get("notes", [])
    if not isinstance(raw_courses, list):
        raise DataImportError(
            [{"row": "courses", "message": "courses must be a list"}]
        )
    if not isinstance(raw_assignments, list):
        raise DataImportError(
            [{"row": "assignments", "message": "assignments must be a list"}]
        )
    if not isinstance(raw_notes, list):
        raise DataImportError(
            [{"row": "notes", "message": "notes must be a list"}]
        )

    courses = list(raw_courses)
    assignments = list(raw_assignments)
    notes = list(raw_notes)
    for index, course in enumerate(raw_courses):
        if not isinstance(course, dict):
            continue
        course_name = course.get("name")
        for nested in course.get("assignments", []) or []:
            if isinstance(nested, dict):
                item = dict(nested)
                item.setdefault("course_id", course.get("id"))
                if course_name and not item.get("course_name"):
                    item.setdefault("course_name", course_name)
                if "code" not in item and course.get("code"):
                    item.setdefault("course_code", course.get("code"))
                item.setdefault("_row", f"courses[{index}].assignments")
                assignments.append(item)
        for nested in course.get("notes", []) or []:
            if isinstance(nested, dict):
                item = dict(nested)
                item.setdefault("course_id", course.get("id"))
                item.setdefault("_row", f"courses[{index}].notes")
                notes.append(item)
    return courses, assignments, notes


def _resolve_course(
    session: Any,
    raw: dict[str, Any],
    *,
    old_course_ids: dict[str, Course],
    courses_by_name: dict[str, Course],
    courses_by_code: dict[str, Course],
    timezone: str,
    row: str,
    errors: list[dict[str, str]],
    created: list[Course],
) -> Course | None:
    reference = raw.get("course_id")
    course: Course | None = None
    if reference:
        course = old_course_ids.get(str(reference))
        if course is None:
            existing = session.get(Course, str(reference))
            if existing is not None and existing.deleted_at is None:
                course = existing
    if course is None:
        name = raw.get("course_name") or raw.get("course")
        if isinstance(name, str) and name.strip():
            course = courses_by_name.get(name.strip().casefold())
    if course is None:
        code = raw.get("course_code") or raw.get("code")
        if isinstance(code, str) and code.strip():
            course = courses_by_code.get(code.strip().casefold())
    if course is None:
        name = raw.get("course_name") or raw.get("course")
        if isinstance(name, str) and name.strip():
            name = name.strip()
            code_value = raw.get("course_code") or raw.get("code")
            code = (
                str(code_value).strip()[:24]
                if isinstance(code_value, str) and code_value.strip()
                else None
            )
            course = Course(
                id=new_id(),
                name=name[:120],
                code=code,
                term=None,
                color="#6B7280",
                position=0,
            )
            session.add(course)
            courses_by_name[name.casefold()] = course
            if code:
                courses_by_code[code.casefold()] = course
            created.append(course)
    if course is None:
        errors.append(
            {
                "row": row,
                "message": "Course is required (course_id, course_name, or course_code)",
            }
        )
    return course


_IMPORT_ATTACHMENT_MIMES: dict[str, str] = {
    ".pdf": "application/pdf",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".csv": "text/csv",
    ".py": "text/x-python",
    ".js": "text/javascript",
    ".ts": "text/plain",
    ".sql": "text/plain",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    ".ipynb": "application/x-ipynb+json",
}
_VALID_IMPORT_PURPOSES = {
    "reference",
    "course_book",
    "lecture_slides",
    "assignment_brief",
    "agent_upload",
}


def _collect_import_attachments(
    raw: dict[str, Any],
    *,
    row: str,
    owner_label: str,
    target_type: str,
    target_id: str,
    default_purpose: str,
    note: Note | None,
    pending_attachments: list[dict[str, Any]],
    result: ImportResult,
    errors: list[dict[str, str]],
) -> None:
    raw_attachments = raw.get("attachments")
    if raw_attachments is None and raw.get("attachment"):
        raw_attachments = [raw["attachment"]]
    if raw_attachments is None:
        raw_attachments = []
    if not isinstance(raw_attachments, list):
        errors.append({"row": row, "message": "attachments must be a list"})
        return
    if len(raw_attachments) > 12:
        errors.append({"row": row, "message": f"{owner_label} can have at most 12 attachments"})
        return
    for attachment_index, attachment_raw in enumerate(raw_attachments):
        attachment_row = f"{row}.attachments[{attachment_index}]"
        if not isinstance(attachment_raw, dict):
            errors.append(
                {
                    "row": attachment_row,
                    "message": "attachment must be an object",
                }
            )
            continue
        encoded = attachment_raw.get("content_base64")
        if encoded is None:
            continue
        content = _decode_embedded_file(encoded, attachment_row, errors)
        if content is None:
            continue
        file_name = _clean_text(
            attachment_raw.get("file_name"),
            "file_name",
            255,
            row=attachment_row,
            errors=errors,
            required=True,
        )
        if not file_name:
            continue
        extension = Path(file_name).suffix.lower()
        if extension not in _IMPORT_ATTACHMENT_MIMES:
            errors.append(
                {
                    "row": attachment_row,
                    "message": "unsupported attachment type",
                }
            )
            continue
        mime = attachment_raw.get("mime")
        if not isinstance(mime, str) or not mime:
            mime = _IMPORT_ATTACHMENT_MIMES[extension]
        purpose = attachment_raw.get("purpose")
        if not isinstance(purpose, str) or purpose not in _VALID_IMPORT_PURPOSES:
            purpose = default_purpose
        storage_path = f"{new_id()}{extension}"
        pending_attachments.append(
            {
                "note": note,
                "target_type": target_type,
                "target_id": target_id,
                "purpose": purpose,
                "file_name": file_name,
                "mime": mime[:120],
                "content": content,
                "storage_path": storage_path,
                "preview_safe": extension not in {".docx", ".xlsx", ".ipynb"},
            }
        )
        result.attachments_created += 1


def _import_payload(
    context: AppContext, payload: dict[str, Any], *, dry_run: bool
) -> ImportResult:
    payload = _unwrap_import(payload)
    courses_raw, assignments_raw, notes_raw = _flatten_payload(payload)
    errors: list[dict[str, str]] = []
    result = ImportResult(dry_run=dry_run)
    old_note_ids: dict[str, Note] = {}
    pending_attachments: list[dict[str, Any]] = []
    pending_artifacts: list[dict[str, Any]] = []
    timezone = timezone_or_utc(
        str(payload.get("timezone") or context.config.timezone)
    )

    with context.db.session() as session:
        existing_courses = list(
            session.scalars(
                select(Course).where(Course.deleted_at.is_(None))
            ).all()
        )
        courses_by_name = {course.name.casefold(): course for course in existing_courses}
        courses_by_code = {
            course.code.casefold(): course
            for course in existing_courses
            if course.code
        }
        old_course_ids: dict[str, Course] = {}
        created_courses: list[Course] = []
        payload_names: set[str] = set()
        max_course_position = max(
            (course.position for course in existing_courses), default=0
        )

        for index, raw in enumerate(courses_raw):
            row = f"courses[{index}]"
            if not isinstance(raw, dict):
                errors.append({"row": row, "message": "Course must be an object"})
                continue
            name = _clean_text(
                raw.get("name"),
                "name",
                120,
                row=row,
                errors=errors,
                required=True,
            )
            if not name:
                continue
            key = name.casefold()
            if key in payload_names:
                errors.append(
                    {"row": row, "message": f"Duplicate course name: {name}"}
                )
                continue
            payload_names.add(key)
            course = courses_by_name.get(key)
            if course is None:
                code = _clean_text(
                    raw.get("code"), "code", 24, row=row, errors=errors
                )
                term = _clean_text(
                    raw.get("term"), "term", 32, row=row, errors=errors
                )
                description = _clean_text(
                    raw.get("description"),
                    "description",
                    2_000,
                    row=row,
                    errors=errors,
                )
                color = _clean_text(
                    raw.get("color"), "color", 7, row=row, errors=errors
                )
                if color and not (
                    len(color) == 7
                    and color.startswith("#")
                    and all(
                        character in "0123456789abcdefABCDEF"
                        for character in color[1:]
                    )
                ):
                    errors.append(
                        {"row": row, "message": "color must look like #2563EB"}
                    )
                    color = None
                position = _parse_position(raw.get("position"), row, errors)
                max_course_position += 1
                course = Course(
                    id=new_id(),
                    name=name,
                    code=code,
                    term=term,
                    color=(color or "#6B7280").upper(),
                    description=description,
                    position=(
                        position
                        if position is not None
                        else max_course_position
                    ),
                )
                session.add(course)
                created_courses.append(course)
                result.courses_created += 1
            else:
                result.courses_reused += 1
            if isinstance(raw.get("id"), str):
                old_course_ids[raw["id"]] = course
            courses_by_name[key] = course
            if course.code:
                courses_by_code[course.code.casefold()] = course
            _collect_import_attachments(
                raw,
                row=row,
                owner_label="courses",
                target_type="course",
                target_id=course.id,
                default_purpose="course_book",
                note=None,
                pending_attachments=pending_attachments,
                result=result,
                errors=errors,
            )

        existing_assignments = {
            (assignment.course_id, assignment.title.casefold())
            for assignment in session.scalars(
                select(Assignment).where(Assignment.deleted_at.is_(None))
            ).all()
        }
        old_assignment_ids: dict[str, Assignment] = {}
        assignment_titles: set[tuple[str, str]] = set()

        for index, raw in enumerate(assignments_raw):
            row = str(raw.get("_row", f"assignments[{index}]"))
            if not isinstance(raw, dict):
                errors.append({"row": row, "message": "Assignment must be an object"})
                continue
            title = _clean_text(
                raw.get("title"),
                "title",
                160,
                row=row,
                errors=errors,
                required=True,
            )
            course = _resolve_course(
                session,
                raw,
                old_course_ids=old_course_ids,
                courses_by_name=courses_by_name,
                courses_by_code=courses_by_code,
                timezone=timezone,
                row=row,
                errors=errors,
                created=created_courses,
            )
            if not title or course is None:
                continue
            due_at = _parse_due_at(raw.get("due_at"), timezone, row, errors)
            if due_at is None:
                continue
            status = raw.get("status", "todo")
            if status not in {"todo", "doing", "done"}:
                errors.append(
                    {
                        "row": row,
                        "message": "status must be todo, doing, or done",
                    }
                )
                continue
            priority = raw.get("priority", "med")
            if priority not in {"low", "med", "high"}:
                errors.append(
                    {
                        "row": row,
                        "message": "priority must be low, med, or high",
                    }
                )
                continue
            title_key = (course.id, title.casefold())
            if title_key in existing_assignments or title_key in assignment_titles:
                errors.append(
                    {
                        "row": row,
                        "message": (
                            f'Assignment "{title}" already exists in '
                            f'"{course.name}"'
                        ),
                    }
                )
                continue
            assignment_titles.add(title_key)
            description = _clean_text(
                raw.get("description"),
                "description",
                20_000,
                row=row,
                errors=errors,
            )
            position = _parse_position(raw.get("position"), row, errors)
            assignment = Assignment(
                id=new_id(),
                course_id=course.id,
                title=title,
                description=description,
                due_at=due_at,
                timezone=timezone,
                status=status,
                priority=priority,
                position=(
                    position
                    if position is not None
                    else len(assignment_titles)
                ),
            )
            session.add(assignment)
            result.assignments_created += 1
            if isinstance(raw.get("id"), str):
                old_assignment_ids[raw["id"]] = assignment

            checklist = raw.get("checklist", [])
            if checklist is None:
                checklist = []
            if not isinstance(checklist, list):
                errors.append({"row": row, "message": "checklist must be a list"})
                continue
            for item_index, item in enumerate(checklist):
                if isinstance(item, str):
                    text = item.strip()
                    done = False
                    item_position = item_index
                elif isinstance(item, dict):
                    text = _clean_text(
                        item.get("text"),
                        "checklist text",
                        280,
                        row=row,
                        errors=errors,
                        required=True,
                    )
                    done = _parse_bool(item.get("done", False))
                    parsed_position = _parse_position(
                        item.get("position"), row, errors
                    )
                    item_position = (
                        parsed_position
                        if parsed_position is not None
                        else item_index
                    )
                else:
                    errors.append(
                        {"row": row, "message": "checklist items must be text"}
                    )
                    continue
                if not text:
                    continue
                session.add(
                    ChecklistItem(
                        assignment_id=assignment.id,
                        text=text[:280],
                        done=done,
                        position=item_position,
                    )
                )
                result.checklist_created += 1
            _collect_import_attachments(
                raw,
                row=row,
                owner_label="assignments",
                target_type="assignment",
                target_id=assignment.id,
                default_purpose="assignment_brief",
                note=None,
                pending_attachments=pending_attachments,
                result=result,
                errors=errors,
            )

        result.courses_created = len(created_courses)
        for index, raw in enumerate(notes_raw):
            row = str(raw.get("_row", f"notes[{index}]"))
            if not isinstance(raw, dict):
                errors.append({"row": row, "message": "Note must be an object"})
                continue
            title = _clean_text(
                raw.get("title"), "title", 200, row=row, errors=errors
            ) or "Untitled"
            lecture_title = _clean_text(
                raw.get("lecture_title"), "lecture_title", 160, row=row, errors=errors
            )
            body = raw.get("body", "")
            if not isinstance(body, str):
                errors.append({"row": row, "message": "body must be text"})
                continue
            body_bytes = len(body.encode("utf-8"))
            if body_bytes > MAX_NOTE_BYTES:
                errors.append({"row": row, "message": "note body must be at most 1 MB"})
                continue
            summary = raw.get("summary")
            if summary is not None and not isinstance(summary, str):
                errors.append({"row": row, "message": "summary must be text"})
                continue
            raw_tags = raw.get("tags", [])
            if raw_tags is None:
                raw_tags = []
            if not isinstance(raw_tags, list):
                errors.append({"row": row, "message": "tags must be a list"})
                continue
            tags: list[str] = []
            tag_keys: set[str] = set()
            tags_valid = True
            for tag in raw_tags:
                if not isinstance(tag, str):
                    errors.append({"row": row, "message": "tags must be text"})
                    tags_valid = False
                    break
                cleaned = " ".join(tag.strip().split())
                if not cleaned:
                    continue
                if len(cleaned) > 24:
                    errors.append(
                        {"row": row, "message": "tags must be 24 characters or shorter"}
                    )
                    tags_valid = False
                    break
                key = cleaned.casefold()
                if key in tag_keys:
                    continue
                tag_keys.add(key)
                tags.append(cleaned)
            if not tags_valid:
                continue
            if len(tags) > 8:
                errors.append(
                    {"row": row, "message": "notes can have at most 8 tags"}
                )
                continue

            course = None
            course_ref = raw.get("course_id")
            if course_ref:
                course = old_course_ids.get(str(course_ref))
                if course is None:
                    existing = session.get(Course, str(course_ref))
                    if existing is not None and existing.deleted_at is None:
                        course = existing
            if course is None:
                course_name = raw.get("course_name") or raw.get("course")
                if isinstance(course_name, str) and course_name.strip():
                    course = courses_by_name.get(course_name.strip().casefold())
            assignment = None
            assignment_ref = raw.get("assignment_id")
            if assignment_ref:
                assignment = old_assignment_ids.get(str(assignment_ref))
                if assignment is None:
                    existing_assignment = session.get(Assignment, str(assignment_ref))
                    if (
                        existing_assignment is not None
                        and existing_assignment.deleted_at is None
                    ):
                        assignment = existing_assignment
                if assignment is None:
                    result.warnings.append(
                        f"{row}: assignment reference was not found; note kept without it"
                    )
            if assignment is not None:
                if course is not None and course.id != assignment.course_id:
                    errors.append(
                        {
                            "row": row,
                            "message": "note course does not match assignment course",
                        }
                    )
                    continue
                course = session.get(Course, assignment.course_id)
                if course is None:
                    course = next(
                        (
                            item
                            for item in old_course_ids.values()
                            if item.id == assignment.course_id
                        ),
                        None,
                    )
            note = Note(
                id=new_id(),
                course_id=course.id if course else None,
                assignment_id=assignment.id if assignment else None,
                title=title,
                lecture_title=lecture_title,
                body=body,
                body_bytes=body_bytes,
                version=1,
                summary=summary,
                summary_version=1 if summary else None,
                tags=tags,
                last_saved_at=utcnow(),
            )
            session.add(note)
            result.notes_created += 1
            if isinstance(raw.get("id"), str):
                old_note_ids[raw["id"]] = note

            raw_summaries = raw.get("summaries", [])
            if raw_summaries is None:
                raw_summaries = []
            if not isinstance(raw_summaries, list):
                errors.append({"row": row, "message": "summaries must be a list"})
            else:
                for summary_index, summary_raw in enumerate(raw_summaries[:20]):
                    if not isinstance(summary_raw, dict):
                        errors.append(
                            {
                                "row": f"{row}.summaries[{summary_index}]",
                                "message": "summary must be an object",
                            }
                        )
                        continue
                    summary_text = summary_raw.get("summary")
                    if not isinstance(summary_text, str) or not summary_text.strip():
                        errors.append(
                            {
                                "row": f"{row}.summaries[{summary_index}]",
                                "message": "summary text is required",
                            }
                        )
                        continue
                    session.add(
                        NoteSummaryRecord(
                            note=note,
                            summary=summary_text,
                            source_version=1,
                            agent_run_id=(
                                summary_raw.get("agent_run_id")
                                if isinstance(summary_raw.get("agent_run_id"), str)
                                else None
                            ),
                            created_at=utcnow(),
                        )
                    )
                    result.summaries_created += 1
                if raw_summaries and not summary:
                    first = raw_summaries[0]
                    if isinstance(first, dict) and isinstance(first.get("summary"), str):
                        note.summary = first["summary"]
                        note.summary_version = 1

            _collect_import_attachments(
                raw,
                row=row,
                owner_label="notes",
                target_type="note",
                target_id=note.id,
                default_purpose="reference",
                note=note,
                pending_attachments=pending_attachments,
                result=result,
                errors=errors,
            )

        artifacts_raw = payload.get("artifacts", [])
        if artifacts_raw is None:
            artifacts_raw = []
        if not isinstance(artifacts_raw, list):
            errors.append({"row": "artifacts", "message": "artifacts must be a list"})
        else:
            registry = default_registry()
            for artifact_index, artifact_raw in enumerate(artifacts_raw):
                artifact_row = f"artifacts[{artifact_index}]"
                if not isinstance(artifact_raw, dict):
                    errors.append(
                        {"row": artifact_row, "message": "artifact must be an object"}
                    )
                    continue
                encoded = artifact_raw.get("content_base64")
                if encoded is None:
                    continue
                content = _decode_embedded_file(encoded, artifact_row, errors)
                if content is None:
                    continue
                format_name = artifact_raw.get("format")
                if not isinstance(format_name, str) or format_name not in registry.formats():
                    errors.append(
                        {"row": artifact_row, "message": "unsupported artifact format"}
                    )
                    continue
                title = _clean_text(
                    artifact_raw.get("title"),
                    "title",
                    200,
                    row=artifact_row,
                    errors=errors,
                ) or "Imported artifact"
                adapter = registry.get(format_name)
                note_ref = artifact_raw.get("note_id")
                assignment_ref = artifact_raw.get("assignment_id")
                note = old_note_ids.get(str(note_ref)) if note_ref else None
                assignment = old_assignment_ids.get(str(assignment_ref)) if assignment_ref else None
                storage_path = f"{new_id()}{adapter.extension}"
                pending_artifacts.append(
                    {
                        "format": format_name,
                        "title": title,
                        "mime": artifact_raw.get("mime") if isinstance(artifact_raw.get("mime"), str) else adapter.mime,
                        "content": content,
                        "storage_path": storage_path,
                        "note": note,
                        "assignment": assignment,
                        "validation": artifact_raw.get("validation")
                        if isinstance(artifact_raw.get("validation"), dict)
                        else {},
                    }
                )
                result.artifacts_created += 1

        if errors:
            raise DataImportError(errors[:100])
        if dry_run:
            return result
        written: list[Path] = []
        try:
            for item in pending_attachments:
                written.append(
                    _write_import_file(
                        context.paths.attachments,
                        item["storage_path"],
                        item["content"],
                    )
                )
                session.add(
                    Attachment(
                        note=item["note"],
                        target_type=item["target_type"],
                        target_id=item["target_id"],
                        purpose=item["purpose"],
                        file_name=item["file_name"],
                        mime=item["mime"],
                        size_bytes=len(item["content"]),
                        storage_path=item["storage_path"],
                        sha256=hashlib.sha256(item["content"]).hexdigest(),
                        preview_safe=item["preview_safe"],
                    )
                )
            for item in pending_artifacts:
                written.append(
                    _write_import_file(
                        context.paths.artifacts,
                        item["storage_path"],
                        item["content"],
                    )
                )
                session.add(
                    Artifact(
                        note=item["note"],
                        assignment=item["assignment"],
                        format=item["format"],
                        title=item["title"],
                        mime=item["mime"],
                        size_bytes=len(item["content"]),
                        storage_path=item["storage_path"],
                        checksum_sha256=hashlib.sha256(item["content"]).hexdigest(),
                        status="ready",
                        validation_json=item["validation"],
                    )
                )
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            for path in written:
                path.unlink(missing_ok=True)
            raise DataImportError(
                [
                    {
                        "row": "database",
                        "message": "The import conflicts with existing data",
                    }
                ]
            ) from exc
        except Exception:
            session.rollback()
            for path in written:
                path.unlink(missing_ok=True)
            raise
    return result


def import_json(
    context: AppContext, content: bytes, *, dry_run: bool
) -> ImportResult:
    if len(content) > MAX_IMPORT_BYTES:
        raise DataImportError(
            [{"row": "file", "message": "JSON imports must be 20 MB or smaller"}]
        )
    try:
        payload = json.loads(content.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise DataImportError(
            [{"row": "file", "message": f"Invalid JSON: {exc}"}]
        ) from exc
    return _import_payload(context, payload, dry_run=dry_run)


def import_assignments_csv(
    context: AppContext, content: bytes, *, dry_run: bool
) -> ImportResult:
    if len(content) > MAX_IMPORT_BYTES:
        raise DataImportError(
            [{"row": "file", "message": "CSV imports must be 20 MB or smaller"}]
        )
    try:
        text = content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise DataImportError(
            [{"row": "file", "message": "CSV must be UTF-8 text"}]
        ) from exc
    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise DataImportError([{"row": "file", "message": "CSV has no header row"}])
    fields = {field.strip() for field in reader.fieldnames}
    if "title" not in fields or not ({"due_at", "dueAt"} & fields):
        raise DataImportError(
            [
                {
                    "row": "file",
                    "message": 'CSV needs at least "title" and "due_at" (or "dueAt") columns',
                }
            ]
        )
    if not ({"course", "course_name", "courseName", "course_id"} & fields):
        raise DataImportError(
            [
                {
                    "row": "file",
                    "message": (
                        'CSV needs a "course", "course_name", "courseName", '
                        'or "course_id" column'
                    ),
                }
            ]
        )

    payload_courses: dict[str, dict[str, Any]] = {}
    payload_assignments: list[dict[str, Any]] = []
    errors: list[dict[str, str]] = []
    for line_number, raw in enumerate(reader, start=2):
        if not any(value.strip() for value in raw.values() if isinstance(value, str)):
            continue
        row = f"row {line_number}"
        course_name = (
            raw.get("course")
            or raw.get("course_name")
            or raw.get("courseName")
            or ""
        ).strip()
        course_code = (
            raw.get("course_code") or raw.get("courseCode") or raw.get("code") or ""
        ).strip()
        course_term = (
            raw.get("course_term") or raw.get("courseTerm") or raw.get("term") or ""
        ).strip()
        if course_name:
            key = course_name.casefold()
            payload_courses.setdefault(
                key,
                {
                    "name": course_name,
                    "code": course_code or None,
                    "term": course_term or None,
                },
            )
        checklist = [
            item.strip()
            for item in (raw.get("checklist") or "").replace("|", ";").split(";")
            if item.strip()
        ]
        payload_assignments.append(
            {
                "_row": row,
                "course_id": (raw.get("course_id") or "").strip() or None,
                "course_name": course_name or None,
                "course_code": course_code or None,
                "title": raw.get("title"),
                "description": raw.get("description"),
                "due_at": raw.get("due_at") or raw.get("dueAt"),
                "status": (raw.get("status") or "todo").strip(),
                "priority": (raw.get("priority") or "med").strip(),
                "checklist": checklist,
            }
        )
    if errors:
        raise DataImportError(errors)
    return _import_payload(
        context,
        {
            "format": "assignments-csv",
            "version": DATA_VERSION,
            "courses": list(payload_courses.values()),
            "assignments": payload_assignments,
            "notes": [],
        },
        dry_run=dry_run,
    )


def import_file(
    context: AppContext,
    content: bytes,
    filename: str,
    *,
    dry_run: bool,
) -> ImportResult:
    extension = Path(filename or "").suffix.lower()
    if extension == ".json":
        return import_json(context, content, dry_run=dry_run)
    if extension == ".csv":
        return import_assignments_csv(context, content, dry_run=dry_run)
    raise DataImportError(
        [
            {
                "row": "file",
                "message": "Import a .json export or an assignments .csv file",
            }
        ]
    )


def reset_data(context: AppContext, confirmation: str) -> None:
    if confirmation.strip() != RESET_PHRASE:
        raise DataError(f'Type "{RESET_PHRASE}" exactly to reset the workspace.')
    context.db.close()
    for path in (
        context.paths.database,
        Path(str(context.paths.database) + "-wal"),
        Path(str(context.paths.database) + "-shm"),
        context.paths.agent_checkpoints,
        Path(str(context.paths.agent_checkpoints) + "-wal"),
        Path(str(context.paths.agent_checkpoints) + "-shm"),
    ):
        path.unlink(missing_ok=True)
    for directory in (
        context.paths.artifacts,
        context.paths.attachments,
        context.paths.backups,
    ):
        shutil.rmtree(directory, ignore_errors=True)
    context.paths.config.unlink(missing_ok=True)
    context.paths.ensure()
    try:
        from kivora.core import secrets

        secrets.delete_api_key()
    except Exception:  # noqa: BLE001
        pass
    context.config_store.save(AppConfig())
    context.config_store.load()
    context.db = Database(context.paths.database)
    context.db.migrate()
    context.ensure_profile()
