from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse

from kivora.api.deps import get_artifact_service
from kivora.artifacts.types import ArtifactValidationError, UnsupportedFormatError
from kivora.models import Artifact
from kivora.schemas import ArtifactOut, CreateArtifactRequest, FormatOut
from kivora.services.artifacts import ArtifactService

router = APIRouter()


def _artifact_out(artifact: Artifact) -> ArtifactOut:
    return ArtifactOut(
        id=artifact.id,
        title=artifact.title,
        format=artifact.format,
        mime=artifact.mime,
        size_bytes=artifact.size_bytes,
        status=artifact.status,
        created_at=artifact.created_at,
        download_url=f"/api/artifacts/{artifact.id}/download",
        validation=artifact.validation_json or {},
        assignment_id=artifact.assignment_id,
    )


def _safe_filename(title: str, extension: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._ -]+", "", title).strip().replace(" ", "-")
    cleaned = cleaned[:120] or "kivora-artifact"
    if not extension.startswith("."):
        extension = "." + extension
    return f"{cleaned}{extension}"


@router.get("/artifacts/formats", response_model=list[FormatOut])
def list_formats(
    service: ArtifactService = Depends(get_artifact_service),
) -> list[FormatOut]:
    return [
        FormatOut(
            format=spec.format,
            label=spec.label,
            extension=spec.extension,
            mime=spec.mime,
            preview=spec.preview,
        )
        for spec in service.registry.specs()
    ]


@router.get("/artifacts", response_model=list[ArtifactOut])
def list_artifacts(
    limit: int = Query(default=50, ge=1, le=500),
    service: ArtifactService = Depends(get_artifact_service),
) -> list[ArtifactOut]:
    return [_artifact_out(item) for item in service.list(limit=limit)]


@router.post("/artifacts", response_model=ArtifactOut, status_code=status.HTTP_201_CREATED)
def create_artifact(
    request: CreateArtifactRequest,
    service: ArtifactService = Depends(get_artifact_service),
) -> ArtifactOut:
    try:
        artifact = service.create(request)
    except UnsupportedFormatError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "unknown_format", "message": str(exc)},
        ) from exc
    except ArtifactValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": "validation_failed", "message": str(exc), "errors": exc.errors},
        ) from exc
    return _artifact_out(artifact)


@router.get("/artifacts/{artifact_id}", response_model=ArtifactOut)
def get_artifact(
    artifact_id: str,
    service: ArtifactService = Depends(get_artifact_service),
) -> ArtifactOut:
    artifact = service.get(artifact_id)
    if artifact is None or artifact.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Artifact not found")
    return _artifact_out(artifact)


@router.delete("/artifacts/{artifact_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_artifact(
    artifact_id: str,
    service: ArtifactService = Depends(get_artifact_service),
) -> None:
    if not service.delete(artifact_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Artifact not found")


@router.get("/artifacts/{artifact_id}/download")
def download_artifact(
    artifact_id: str,
    inline: bool = Query(default=False),
    service: ArtifactService = Depends(get_artifact_service),
) -> FileResponse:
    artifact = service.get(artifact_id)
    if artifact is None or artifact.deleted_at is not None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Artifact not found")
    try:
        path = service.path_for(artifact)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Artifact file is missing") from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Invalid artifact path") from exc

    extension = path.suffix
    return FileResponse(
        path,
        media_type=artifact.mime,
        filename=_safe_filename(artifact.title, extension),
        content_disposition_type="inline" if inline else "attachment",
    )
