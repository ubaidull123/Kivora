from __future__ import annotations

import os

from fastapi import APIRouter, Depends

from kivora import __version__
from kivora.api.deps import get_context
from kivora.core import secrets
from kivora.core.context import AppContext
from kivora.schemas import HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
def health(context: AppContext = Depends(get_context)) -> HealthResponse:
    checks: dict[str, str] = {}
    try:
        checks["database"] = "ok" if context.db.health() else "error"
    except Exception:  # noqa: BLE001
        checks["database"] = "error"

    checks["data_dir"] = "ok" if os.access(context.paths.root, os.W_OK) else "error"
    checks["keyring"] = "ok" if secrets.available() else "unavailable"

    status = "ok" if checks["database"] == "ok" and checks["data_dir"] == "ok" else "degraded"
    return HealthResponse(status=status, version=__version__, checks=checks)
