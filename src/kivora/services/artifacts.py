from __future__ import annotations

from pathlib import Path

from sqlalchemy import select

from kivora.artifacts import (
    ArtifactOrchestrator,
    Plan,
    UnsupportedFormatError,
    default_registry,
    sample_plan,
)
from kivora.core.context import AppContext
from kivora.core.ids import new_id
from kivora.models import Artifact, utcnow
from kivora.schemas import CreateArtifactRequest


class ArtifactService:
    def __init__(self, context: AppContext) -> None:
        self.context = context
        self.registry = default_registry()
        self.orchestrator = ArtifactOrchestrator(self.registry, context.paths.artifacts)

    def create(self, request: CreateArtifactRequest) -> Artifact:
        if request.format not in self.registry.formats():
            raise UnsupportedFormatError(request.format)

        if request.blocks:
            plan = Plan(
                format=request.format,
                title=request.title or "Untitled",
                blocks=request.blocks,
                meta=request.options,
            )
        else:
            plan = sample_plan(
                request.title or "Untitled",
                request.prompt,
                request.format,
            )
            plan.meta.update(request.options)
        if request.report_title_page and request.report_title_page.enabled:
            plan.meta["report_title_page"] = request.report_title_page.model_dump(
                mode="json", exclude_none=True
            )

        return self.create_from_plan(
            plan,
            note_id=request.source_note_id,
            assignment_id=request.source_assignment_id,
        )

    def create_from_bytes(
        self,
        *,
        format: str,  # noqa: A002
        title: str,
        data: bytes,
        note_id: str | None = None,
        assignment_id: str | None = None,
    ) -> Artifact:
        """Store externally produced bytes (e.g. an executed notebook).

        The format's independent validator gates the write; no AI and no
        plan generation involved.
        """
        if format not in self.registry.formats():
            raise UnsupportedFormatError(format)
        artifact_id = new_id()
        result = self.orchestrator.store_bytes(format, artifact_id, title, data)

        with self.context.db.session() as session:
            artifact = Artifact(
                id=artifact_id,
                note_id=note_id,
                assignment_id=assignment_id,
                format=result.format,
                title=result.title or "Untitled",
                storage_path=result.storage_path,
                size_bytes=result.size_bytes,
                mime=result.mime,
                checksum_sha256=result.checksum_sha256,
                status="ready",
                validation_json={
                    "ok": result.validation.ok,
                    "details": result.validation.details,
                    "errors": result.validation.errors,
                },
            )
            session.add(artifact)
            session.commit()
            session.refresh(artifact)
            return artifact

    def create_from_plan(
        self,
        plan: Plan,
        note_id: str | None = None,
        assignment_id: str | None = None,
    ) -> Artifact:
        if plan.format not in self.registry.formats():
            raise UnsupportedFormatError(plan.format)

        artifact_id = new_id()
        result = self.orchestrator.generate(plan, artifact_id)

        with self.context.db.session() as session:
            artifact = Artifact(
                id=artifact_id,
                note_id=note_id,
                assignment_id=assignment_id,
                format=result.format,
                title=result.title or "Untitled",
                storage_path=result.storage_path,
                size_bytes=result.size_bytes,
                mime=result.mime,
                checksum_sha256=result.checksum_sha256,
                status="ready",
                validation_json={
                    "ok": result.validation.ok,
                    "details": result.validation.details,
                    "errors": result.validation.errors,
                },
            )
            session.add(artifact)
            session.commit()
            session.refresh(artifact)
            return artifact

    def list(self, limit: int = 50) -> list[Artifact]:
        with self.context.db.session() as session:
            query = (
                select(Artifact)
                .where(Artifact.deleted_at.is_(None))
                .order_by(Artifact.created_at.desc())
                .limit(limit)
            )
            return list(session.scalars(query).all())

    def get(self, artifact_id: str) -> Artifact | None:
        with self.context.db.session() as session:
            return session.get(Artifact, artifact_id)

    def delete(self, artifact_id: str) -> bool:
        with self.context.db.session() as session:
            artifact = session.get(Artifact, artifact_id)
            if artifact is None or artifact.deleted_at is not None:
                return False
            storage_path = artifact.storage_path
            artifact.deleted_at = utcnow()
            session.commit()
        if storage_path:
            target = (self.context.paths.artifacts.resolve() / storage_path).resolve()
            if target.is_relative_to(self.context.paths.artifacts.resolve()):
                target.unlink(missing_ok=True)
        return True

    def path_for(self, artifact: Artifact) -> Path:
        if not artifact.storage_path:
            raise FileNotFoundError("Artifact has no stored file")
        root = self.context.paths.artifacts.resolve()
        path = (root / artifact.storage_path).resolve()
        if not path.is_relative_to(root):
            raise PermissionError("Artifact path escapes the data directory")
        if not path.is_file():
            raise FileNotFoundError("Artifact file is missing")
        return path
