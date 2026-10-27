from __future__ import annotations

import os
import sys
from dataclasses import dataclass
from pathlib import Path

from platformdirs import user_data_dir

APP_NAME = "Kivora"
APP_AUTHOR = "Ubaidullah Saeed"
DATA_DIR_ENV = "KIVORA_DATA_DIR"
WORKSPACE_POINTER_FILE = "workspace_path.txt"


def default_root() -> Path:
    """Return the per-user data directory for the current OS."""
    return Path(user_data_dir(APP_NAME, APP_AUTHOR))


def default_install_dir() -> Path:
    """Return the default per-user application installation directory."""
    if sys.platform == "win32":
        local_app_data = os.environ.get("LOCALAPPDATA")
        base = Path(local_app_data) if local_app_data else (Path.home() / "AppData" / "Local")
        return (base / "Programs" / APP_NAME).resolve()
    if sys.platform == "darwin":
        return (Path.home() / "Applications" / APP_NAME).resolve()
    return (Path.home() / ".local" / "share" / APP_NAME).resolve()


def resolve_root(data_dir: str | Path | None = None) -> Path:
    """Resolve the data root without creating it."""
    raw = data_dir or os.environ.get(DATA_DIR_ENV)
    if raw:
        return Path(raw).expanduser().resolve()
    base = default_root()
    pointer = base / WORKSPACE_POINTER_FILE
    if pointer.is_file():
        try:
            configured = pointer.read_text(encoding="utf-8").strip()
            if configured:
                return Path(configured).expanduser().resolve()
        except OSError:
            pass
    return base.resolve()


@dataclass(frozen=True)
class AppPaths:
    """Every path Kivora owns. One folder, no external services."""

    root: Path

    @property
    def config(self) -> Path:
        return self.root / "config.json"

    @property
    def settings(self) -> Path:
        return self.root / "settings.json"

    @property
    def database(self) -> Path:
        return self.root / "kivora.db"

    @property
    def agent_checkpoints(self) -> Path:
        return self.root / "agent-checkpoints.sqlite3"

    @property
    def artifacts(self) -> Path:
        return self.root / "artifacts"

    @property
    def attachments(self) -> Path:
        return self.root / "attachments"

    @property
    def backups(self) -> Path:
        return self.root / "backups"

    @property
    def scratch(self) -> Path:
        return self.root / "scratch"

    @property
    def logs(self) -> Path:
        return self.root / "logs"

    @property
    def log_file(self) -> Path:
        return self.logs / "kivora.log"

    def ensure(self) -> AppPaths:
        for path in (
            self.root,
            self.artifacts,
            self.attachments,
            self.backups,
            self.logs,
            self.scratch,
        ):
            path.mkdir(parents=True, exist_ok=True)
        return self

    def is_inside(self, candidate: Path) -> bool:
        """True when a resolved path stays inside the data root."""
        try:
            candidate.resolve().relative_to(self.root.resolve())
            return True
        except ValueError:
            return False
