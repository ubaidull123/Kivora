from __future__ import annotations

import hashlib
import os
from pathlib import Path

from kivora.artifacts.markdown_blocks import prepare_plan
from kivora.artifacts.quality import plan_warnings
from kivora.artifacts.registry import ArtifactRegistry
from kivora.artifacts.types import (
    ArtifactResult,
    ArtifactValidationError,
    Plan,
)


class ArtifactOrchestrator:
    """Generate, validate, and atomically store one artifact."""

    def __init__(self, registry: ArtifactRegistry, artifacts_dir: Path) -> None:
        self.registry = registry
        self.artifacts_dir = artifacts_dir
        self.artifacts_dir.mkdir(parents=True, exist_ok=True)

    def generate(self, plan: Plan, artifact_id: str) -> ArtifactResult:
        adapter = self.registry.get(plan.format)
        plan = prepare_plan(plan)
        data = adapter.generate(plan)
        validation = adapter.validate(data)
        if not validation.ok:
            raise ArtifactValidationError(plan.format, validation.errors)
        warnings = plan_warnings(plan)
        if warnings:
            validation = validation.model_copy(
                update={"details": {**validation.details, "warnings": warnings}}
            )

        filename = f"{artifact_id}{adapter.extension}"
        target = self.artifacts_dir / filename
        temp = target.with_name(target.name + ".tmp")
        try:
            temp.write_bytes(data)
            os.replace(temp, target)
        finally:
            if temp.exists():
                temp.unlink(missing_ok=True)

        return ArtifactResult(
            artifact_id=artifact_id,
            format=adapter.format,
            title=plan.title,
            extension=adapter.extension,
            mime=adapter.mime,
            size_bytes=len(data),
            checksum_sha256=hashlib.sha256(data).hexdigest(),
            storage_path=filename,
            validation=validation,
        )

    def store_bytes(
        self, format_name: str, artifact_id: str, title: str, data: bytes
    ) -> ArtifactResult:
        """Validate and atomically store externally produced bytes.

        Used for files the app did not generate from a Plan — e.g. an
        executed notebook coming back from the sandbox. The format's
        independent validator still gates the write.
        """
        adapter = self.registry.get(format_name)
        validation = adapter.validate(data)
        if not validation.ok:
            raise ArtifactValidationError(format_name, validation.errors)

        filename = f"{artifact_id}{adapter.extension}"
        target = self.artifacts_dir / filename
        temp = target.with_name(target.name + ".tmp")
        try:
            temp.write_bytes(data)
            os.replace(temp, target)
        finally:
            if temp.exists():
                temp.unlink(missing_ok=True)

        return ArtifactResult(
            artifact_id=artifact_id,
            format=adapter.format,
            title=title or "Untitled",
            extension=adapter.extension,
            mime=adapter.mime,
            size_bytes=len(data),
            checksum_sha256=hashlib.sha256(data).hexdigest(),
            storage_path=filename,
            validation=validation,
        )
