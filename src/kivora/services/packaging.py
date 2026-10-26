"""Submission packages (Phase 17).

A package is the plan's produced files plus a neutral manifest: steps,
rubric results, unresolved items, and per-file hashes and validation. It is
built from evidence already recorded on the plan — never re-generated — so
the package always matches what was verified.
"""

from __future__ import annotations

import hashlib
import io
import json
import re
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import select

from kivora.core.context import AppContext
from kivora.models import Artifact, PlanStep, RubricCriterion, WorkPlan
from kivora.services.artifacts import ArtifactService

MAX_PACKAGE_BYTES = 100 * 1024 * 1024

_UNSAFE = re.compile(r"[^A-Za-z0-9._ -]+")
RESERVED_NAMES = frozenset({"README.md", "manifest.json"})


class PackageError(ValueError):
    pass


class PackageNotFoundError(PackageError):
    pass


@dataclass
class PackageResult:
    artifact: Artifact
    manifest: dict


def _safe_name(title: str, extension: str) -> str:
    cleaned = _UNSAFE.sub("", title).strip(" .-")[:80] or "deliverable"
    if cleaned.lower().endswith(extension.lower()):
        return cleaned
    return f"{cleaned}{extension}"


class PackagingService:
    def __init__(self, context: AppContext) -> None:
        self.context = context
        self.artifacts = ArtifactService(context)

    def build(self, plan_id: str) -> PackageResult:
        with self.context.db.session() as session:
            plan = session.get(WorkPlan, plan_id)
            if plan is None:
                raise PackageNotFoundError("Plan not found")
            steps = list(
                session.scalars(
                    select(PlanStep)
                    .where(PlanStep.plan_id == plan.id)
                    .order_by(PlanStep.position)
                ).all()
            )
            criteria = list(
                session.scalars(
                    select(RubricCriterion)
                    .where(RubricCriterion.plan_id == plan.id)
                    .order_by(RubricCriterion.position)
                ).all()
            )
            step_rows = [
                {
                    "position": step.position + 1,
                    "title": step.title,
                    "status": step.status,
                    "output": step.output,
                    "verification": step.verification,
                }
                for step in steps
            ]
            rubric_rows = [
                {
                    "criterion": criterion.text,
                    "status": criterion.status,
                    "evidence": criterion.evidence,
                    "step": (
                        criterion.step_position + 1
                        if criterion.step_position is not None
                        else None
                    ),
                }
                for criterion in criteria
            ]
            unresolved = [
                criterion.text
                for criterion in criteria
                if criterion.status in {"unverified", "needs_review"}
            ]
            artifact_ids: list[str] = []
            for step in steps:
                # Only a finished step's evidence is shippable; a failed or
                # skipped step may still hold a draft from an earlier attempt.
                if step.status != "done":
                    continue
                verification = step.verification or {}
                artifact_id = str(verification.get("artifact_id") or "")
                if artifact_id and artifact_id not in artifact_ids:
                    artifact_ids.append(artifact_id)
            artifacts = [
                artifact
                for artifact in (
                    session.get(Artifact, artifact_id) for artifact_id in artifact_ids
                )
                if artifact is not None and artifact.deleted_at is None
            ]
            plan_title = plan.title
            plan_goal = plan.goal
            assignment_id = plan.assignment_id

        if not artifacts:
            raise PackageError(
                "There are no verified files to package yet. Produce and "
                "verify at least one deliverable first."
            )

        registry = self.artifacts.registry
        files: list[dict] = []
        entries: list[tuple[str, bytes]] = []
        # Compared case-insensitively: macOS and Windows extraction treats
        # "Report.docx" and "report.docx" as one path. The fixed entries are
        # reserved so a user file can never shadow the README or manifest.
        used: set[str] = {name.casefold() for name in RESERVED_NAMES}
        for artifact in artifacts:
            try:
                path = self.artifacts.path_for(artifact)
            except (FileNotFoundError, PermissionError) as exc:
                raise PackageError(str(exc)) from exc
            data = path.read_bytes()
            try:
                extension = registry.get(artifact.format).extension
            except KeyError:
                extension = f".{artifact.format}"
            name = _safe_name(artifact.title, extension)
            stem = name[: -len(extension)]
            candidate = name
            counter = 2
            while candidate.casefold() in used:
                candidate = f"{stem} ({counter}){extension}"
                counter += 1
            name = candidate
            used.add(name.casefold())
            files.append(
                {
                    "name": name,
                    "title": artifact.title,
                    "format": artifact.format,
                    "sha256": artifact.checksum_sha256
                    or hashlib.sha256(data).hexdigest(),
                    "size_bytes": len(data),
                    "validation_ok": bool(
                        (artifact.validation_json or {}).get("ok", True)
                    ),
                }
            )
            entries.append((name, data))

        manifest = {
            "title": plan_title,
            "goal": plan_goal,
            "assignment_id": assignment_id,
            # When this package was built, not when the plan last changed.
            "created_at": datetime.now(UTC).isoformat(),
            "steps": step_rows,
            "rubric": rubric_rows,
            "unresolved": unresolved,
            "files": files,
        }

        readme_lines = [
            f"# {plan_title}",
            "",
            "Submission package.",
            "",
            "## Contents",
        ]
        readme_lines.extend(f"- {item['name']} ({item['format']})" for item in files)
        if unresolved:
            readme_lines.extend(["", "## Unresolved items"])
            readme_lines.extend(f"- {item}" for item in unresolved)
        readme = "\n".join(readme_lines) + "\n"

        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("README.md", readme)
            archive.writestr(
                "manifest.json",
                json.dumps(manifest, indent=2, ensure_ascii=False) + "\n",
            )
            for name, data in entries:
                archive.writestr(name, data)
        package_data = buffer.getvalue()
        if len(package_data) > MAX_PACKAGE_BYTES:
            raise PackageError("The package would be larger than 100 MB")

        artifact = self.artifacts.create_from_bytes(
            format="zip",
            title=f"{plan_title} package",
            data=package_data,
            assignment_id=assignment_id,
        )
        return PackageResult(artifact=artifact, manifest=manifest)
