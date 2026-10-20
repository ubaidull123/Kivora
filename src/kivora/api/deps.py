from __future__ import annotations

from fastapi import Depends, Request

from kivora.core.context import AppContext
from kivora.services.artifacts import ArtifactService


def get_context(request: Request) -> AppContext:
    return request.app.state.context


def get_artifact_service(context: AppContext = Depends(get_context)) -> ArtifactService:
    return ArtifactService(context)
