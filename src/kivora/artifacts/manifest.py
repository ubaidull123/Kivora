"""ArtifactManifest definition (Spec §7, §12 Gate 5).

Tracks provenance, source hashes, generator version, validation checks,
visual QA results, and revision lineage.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any

from kivora.artifacts.types import ValidationResult
from kivora.artifacts.visual_qa import VisualQAResult


@dataclass
class ArtifactManifest:
    artifact_id: str
    format: str
    title: str
    generator_version: str = "kivora-artifact-engine-v2.0"
    request: str = ""
    course_id: str | None = None
    assignment_id: str | None = None
    source_hashes: dict[str, str] = field(default_factory=dict)
    output_hash_sha256: str = ""
    size_bytes: int = 0
    storage_path: str = ""
    preview_path: str | None = None
    structural_validation: dict[str, Any] = field(default_factory=dict)
    visual_qa: dict[str, Any] = field(default_factory=dict)
    revision: int = 1
    previous_version_id: str | None = None
    created_at: str = field(default_factory=lambda: datetime.now(UTC).isoformat())

    @classmethod
    def from_results(
        cls,
        *,
        artifact_id: str,
        format_name: str,
        title: str,
        size_bytes: int,
        output_hash: str,
        storage_path: str,
        validation: ValidationResult,
        visual_qa: VisualQAResult,
        request: str = "",
        course_id: str | None = None,
        assignment_id: str | None = None,
        source_hashes: dict[str, str] | None = None,
        revision: int = 1,
    ) -> ArtifactManifest:
        return cls(
            artifact_id=artifact_id,
            format=format_name,
            title=title,
            size_bytes=size_bytes,
            output_hash_sha256=output_hash,
            storage_path=storage_path,
            structural_validation=validation.model_dump(),
            visual_qa=visual_qa.to_dict(),
            request=request,
            course_id=course_id,
            assignment_id=assignment_id,
            source_hashes=source_hashes or {},
            revision=revision,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)
