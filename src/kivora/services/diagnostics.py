from __future__ import annotations

import shutil

from kivora import __version__
from kivora.core import secrets
from kivora.core.context import AppContext
from kivora.schemas import DiagnosticsOut


def _folder_bytes(path) -> int:  # noqa: ANN001
    if not path.exists():
        return 0
    return sum(item.stat().st_size for item in path.rglob("*") if item.is_file())


def diagnostics(context: AppContext) -> DiagnosticsOut:
    root = context.paths.root
    usage = shutil.disk_usage(root)
    database_bytes = context.paths.database.stat().st_size if context.paths.database.exists() else 0
    return DiagnosticsOut(
        data_dir=str(root),
        database_bytes=database_bytes,
        artifacts_bytes=_folder_bytes(context.paths.artifacts),
        disk_free_bytes=usage.free,
        keyring_available=secrets.available(),
        version=__version__,
    )
