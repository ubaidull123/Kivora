"""Native folder picker for the setup wizard.

The browser mode (``kivora --web``) has no pywebview bridge, so the local
server raises the operating system's own folder dialog. Everything here is
best-effort: when no dialog exists the caller gets ``supported=False`` and the
wizard falls back to typing a path.
"""

from __future__ import annotations

import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

PICK_TIMEOUT_SECONDS = 300
# Keep the helper console window from flashing when the packaged (windowed)
# app spawns PowerShell.
CREATE_NO_WINDOW = 0x08000000
PICKER_TITLE = "Choose where Kivora stores your workspace"


class FolderPickerUnavailable(RuntimeError):
    """No native folder dialog exists on this platform."""


def _quote_applescript(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _quote_powershell(value: str) -> str:
    # Inside a single-quoted PowerShell string a quote is doubled.
    return value.replace("'", "''")


def _run(
    command: list[str], *, timeout: int = PICK_TIMEOUT_SECONDS
) -> subprocess.CompletedProcess[str]:
    # Read the platform through a helper so the branch is not narrowed away
    # while type checking on one machine.
    return _run_on(sys.platform, command, timeout)


def _run_on(
    platform: str, command: list[str], timeout: int
) -> subprocess.CompletedProcess[str]:
    options: dict = {}
    if platform == "win32":
        options["creationflags"] = CREATE_NO_WINDOW
    try:
        return subprocess.run(
            command,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
            **options,
        )
    except subprocess.TimeoutExpired as exc:
        raise FolderPickerUnavailable(
            "The folder dialog did not close in time. Try again."
        ) from exc
    except OSError as exc:
        raise FolderPickerUnavailable(str(exc)) from exc


def _pick_macos(initial: str) -> str | None:
    prompt = PICKER_TITLE
    location = (
        f' default location POSIX file "{_quote_applescript(initial)}"'
        if initial and Path(initial).is_dir()
        else ""
    )
    script = f'POSIX path of (choose folder with prompt "{prompt}"{location})'
    result = _run(["osascript", "-e", script])
    if result.returncode != 0:
        # AppleScript reports a user cancel as -128; anything else is an error.
        if "-128" in result.stderr or "User canceled" in result.stderr:
            return None
        raise FolderPickerUnavailable(result.stderr.strip() or "osascript failed")
    chosen = result.stdout.strip()
    return chosen or None


def _powershell_exe() -> str:
    found = shutil.which("powershell") or shutil.which("pwsh")
    if found:
        return found
    # Windows environment variables are case-insensitive.
    system_root = os.environ.get("SYSTEMROOT") or r"C:\Windows"
    return os.path.join(
        system_root, "System32", "WindowsPowerShell", "v1.0", "powershell.exe"
    )


def _windows_picker_script(initial: str) -> str:
    """PowerShell that shows the native folder dialog and prints the choice."""
    preselect = ""
    if initial:
        quoted = _quote_powershell(initial)
        preselect = (
            f"if (Test-Path -LiteralPath '{quoted}') "
            f"{{ $dialog.SelectedPath = '{quoted}' }}; "
        )
    return (
        "Add-Type -AssemblyName System.Windows.Forms; "
        "$dialog = New-Object System.Windows.Forms.FolderBrowserDialog; "
        f"$dialog.Description = '{PICKER_TITLE}'; "
        "$dialog.ShowNewFolderButton = $true; "
        f"{preselect}"
        "if ($dialog.ShowDialog() -eq 'OK') { Write-Output $dialog.SelectedPath }"
    )


def _pick_windows(initial: str) -> str | None:
    result = _run(
        [
            _powershell_exe(),
            "-NoProfile",
            "-STA",
            "-NonInteractive",
            "-WindowStyle",
            "Hidden",
            "-Command",
            _windows_picker_script(initial),
        ]
    )
    if result.returncode != 0:
        raise FolderPickerUnavailable(
            (result.stderr or result.stdout).strip() or "powershell failed"
        )
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    return lines[-1] if lines else None


def _pick_linux(initial: str) -> str | None:
    start = initial if initial and Path(initial).is_dir() else str(Path.home())
    if shutil.which("zenity"):
        result = _run(
            [
                "zenity",
                "--file-selection",
                "--directory",
                "--title=Choose where Kivora stores your workspace",
                f"--filename={start.rstrip(os.sep)}{os.sep}",
            ]
        )
        if result.returncode == 0:
            return result.stdout.strip() or None
        if result.returncode in (1, 5):  # cancelled
            return None
        raise FolderPickerUnavailable(result.stderr.strip() or "zenity failed")
    if shutil.which("kdialog"):
        result = _run(
            [
                "kdialog",
                "--getexistingdirectory",
                start,
                "--title",
                "Choose where Kivora stores your workspace",
            ]
        )
        if result.returncode == 0:
            return result.stdout.strip() or None
        return None
    raise FolderPickerUnavailable("Install zenity or kdialog to browse for a folder.")


def pick_folder(initial_dir: str | None = None) -> str | None:
    """Open the OS folder dialog and return the chosen absolute path.

    Returns None when the user cancelled. Raises FolderPickerUnavailable when
    the platform (or a missing helper program) offers no dialog.
    """
    return _pick_for(sys.platform, (initial_dir or "").strip())


def _pick_for(platform: str, initial: str) -> str | None:
    # Platform is a parameter so the branches are not narrowed away while type
    # checking on a single machine.
    if platform == "darwin":
        return _pick_macos(initial)
    if platform == "win32":
        return _pick_windows(initial)
    return _pick_linux(initial)
