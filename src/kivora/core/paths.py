from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from platformdirs import user_data_dir

APP_NAME = "Kivora"
APP_AUTHOR = "Ubaidullah Saeed"
DATA_DIR_ENV = "KIVORA_DATA_DIR"


def default_root() -> Path:
    """Return the per-user data directory for the current OS."""
    return Path(user_data_dir(APP_NAME, APP_AUTHOR))


def resolve_root(data_dir: str | Path | None = None) -> Path:
    """Resolve the data root without creating it."""
    raw = data_dir or os.environ.get(DATA_DIR_ENV)
    root = Path(raw).expanduser() if raw else default_root()
    return root.resolve()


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
