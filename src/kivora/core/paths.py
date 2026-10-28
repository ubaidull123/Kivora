from __future__ import annotations

import locale
import logging
import ntpath
import os
import shutil
import sys
import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from platformdirs import user_data_dir

logger = logging.getLogger(__name__)

APP_NAME = "Kivora"
# Earlier builds shipped with a person's name as the "author", which on
# Windows became a folder inside every user's AppData. New installs use one
# clean folder; this name is kept only so existing data can be moved across.
LEGACY_APP_AUTHOR = "Ubaidullah Saeed"

DATA_DIR_ENV = "KIVORA_DATA_DIR"
WORKSPACE_POINTER_FILE = "workspace_path.txt"
CONFIG_FILE = "config.json"


def default_root() -> Path:
    """Return the per-user data directory for the current OS.

    `appauthor=False` keeps the path to one folder on every platform:
    ``%LOCALAPPDATA%\\Kivora``, ``~/Library/Application Support/Kivora``,
    ``~/.local/share/Kivora``.
    """
    return Path(user_data_dir(APP_NAME, appauthor=False))


def legacy_root() -> Path | None:
    """The author-scoped data folder older builds used, when it differs."""
    try:
        candidate = Path(user_data_dir(APP_NAME, LEGACY_APP_AUTHOR))
    except Exception:  # pragma: no cover - platform dependent
        return None
    if candidate == default_root():
        return None
    return candidate


def is_frozen() -> bool:
    """True when running from a PyInstaller bundle rather than source."""
    return bool(getattr(sys, "frozen", False))


def default_install_dir() -> Path:
    """Return the default per-user application installation directory."""
    if is_frozen():
        # The packaged app knows where it actually lives; this is the folder
        # the installer chose, which may not be our guess.
        return Path(sys.executable).resolve().parent
    return _platform_install_dir(sys.platform, Path.home(), os.environ)


def windows_data_dir(environ: Mapping[str, str], home_dir: str) -> str:
    """The per-user data folder on Windows: ``%LOCALAPPDATA%\\Kivora``.

    Built with ``ntpath`` so it is exactly right on Windows and can still be
    asserted from another platform.
    """
    base = environ.get("LOCALAPPDATA") or ntpath.join(home_dir, "AppData", "Local")
    return ntpath.join(base, APP_NAME)


def windows_install_dir(environ: Mapping[str, str], home_dir: str) -> str:
    """The default per-user install folder on Windows."""
    base = environ.get("LOCALAPPDATA") or ntpath.join(home_dir, "AppData", "Local")
    return ntpath.join(base, "Programs", APP_NAME)


def _platform_install_dir(
    platform: str, home: Path, environ: Mapping[str, str]
) -> Path:
    # Kept as a parameter so the branches are not narrowed away while type
    # checking on a single machine.
    if platform == "win32":
        return Path(windows_install_dir(environ, str(home)))
    if platform == "darwin":
        return (home / "Applications" / APP_NAME).resolve()
    return (home / ".local" / "share" / APP_NAME).resolve()


def copy_missing_tree(
    source: Path, destination: Path, *, skip: set[str] | None = None
) -> bool:
    """Copy a folder tree without overwriting anything already at the target.

    Returns True when at least one file was carried across. Files that are
    open or locked elsewhere are skipped: moving the workspace must never fail
    because a log file is busy. Windows antivirus can hold a freshly closed
    file for a moment, so each copy is retried briefly.
    """
    copied = False
    ignored = skip or set()
    try:
        entries = list(source.iterdir())
    except OSError:
        return False
    for entry in entries:
        if entry.name in ignored:
            continue
        target = destination / entry.name
        try:
            if entry.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                copied = copy_missing_tree(entry, target, skip=skip) or copied
            elif not target.exists():
                _copy_file_with_retry(entry, target)
                copied = True
        except OSError as exc:  # a locked log file must not block the move
            logger.warning("Could not carry %s to %s: %s", entry, target, exc)
    return copied


def _copy_file_with_retry(source: Path, target: Path, attempts: int = 3) -> None:
    for attempt in range(attempts):
        try:
            shutil.copy2(source, target)
            return
        except PermissionError:
            if attempt == attempts - 1:
                raise
            time.sleep(0.2)


def migrate_legacy_root() -> Path:
    """Move data out of the old author-scoped folder, once.

    Safe to call on every start: it does nothing when the new folder already
    holds a config, when the platform never produced two folders, or when the
    legacy folder does not exist. If the copy fails (another instance holds the
    database, antivirus lock), the app keeps using the old folder so the user
    still sees their data.
    """
    current = default_root()
    legacy = legacy_root()
    if legacy is None or not legacy.is_dir():
        return current
    if (current / CONFIG_FILE).is_file():
        return current
    try:
        current.mkdir(parents=True, exist_ok=True)
        copy_missing_tree(legacy, current)
        logger.info("Moved Kivora data from %s to %s", legacy, current)
    except OSError as exc:  # pragma: no cover - filesystem dependent
        logger.warning("Could not move Kivora data from %s: %s", legacy, exc)
    if (legacy / CONFIG_FILE).is_file() and not (current / CONFIG_FILE).is_file():
        logger.warning(
            "Keeping the old data folder %s: the new one could not be filled",
            legacy,
        )
        return legacy
    return current


def _read_pointer(path: Path) -> str:
    """Read a workspace pointer written by the installer or the setup wizard.

    Inno Setup's SaveStringToFile may emit ANSI, UTF-8 or UTF-8-with-BOM
    depending on the characters in the path, so try each in turn.
    """
    encodings = ("utf-8-sig", locale.getpreferredencoding(False) or "utf-8", "latin-1")
    for encoding in dict.fromkeys(encodings):
        try:
            raw = path.read_text(encoding=encoding)
        except (OSError, UnicodeDecodeError):
            continue
        cleaned = raw.strip().strip('"').strip()
        # A relative path would resolve against the app's working directory;
        # ignore it rather than scatter data somewhere unexpected.
        if cleaned and Path(cleaned).expanduser().is_absolute():
            return cleaned
    return ""


def resolve_root(data_dir: str | Path | None = None) -> Path:
    """Resolve the data root without creating it."""
    raw = data_dir or os.environ.get(DATA_DIR_ENV)
    if raw:
        return Path(raw).expanduser().resolve()
    base = migrate_legacy_root()
    for candidate in (base, legacy_root()):
        if candidate is None:
            continue
        pointer = candidate / WORKSPACE_POINTER_FILE
        if pointer.is_file():
            configured = _read_pointer(pointer)
            if configured:
                return Path(configured).expanduser().resolve()
    return base.resolve()


@dataclass(frozen=True)
class AppPaths:
    """Every path Kivora owns. One folder, no external services."""

    root: Path

    @property
    def config(self) -> Path:
        return self.root / CONFIG_FILE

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


def is_kivora_workspace(path: Path) -> bool:
    """True when this folder already holds a Kivora data root."""
    return (path / CONFIG_FILE).is_file() or (path / "kivora.db").is_file()
