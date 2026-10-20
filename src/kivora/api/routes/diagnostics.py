from __future__ import annotations

import os
import subprocess
import sys

from fastapi import APIRouter, Depends

from kivora.api.deps import get_context
from kivora.core.context import AppContext
from kivora.schemas import DiagnosticsOut
from kivora.services.diagnostics import diagnostics

router = APIRouter()


@router.get("/diagnostics", response_model=DiagnosticsOut)
def read_diagnostics(context: AppContext = Depends(get_context)) -> DiagnosticsOut:
    return diagnostics(context)


@router.post("/diagnostics/open-data-dir")
def open_data_dir(context: AppContext = Depends(get_context)) -> dict[str, bool]:
    path = str(context.paths.root)
    if sys.platform == "win32":
        os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])
    return {"ok": True}
