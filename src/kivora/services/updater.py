"""In-app Windows updates.

The packaged app installs updates itself: it downloads the release installer,
checks it against the published SHA-256, then hands off to a detached helper
that waits for Kivora to exit, runs the installer silently and starts the new
version. The user clicks once and comes back on the new build.

Only Windows is supported: macOS/Linux installs are managed by ``uv`` and do
not use an installer.
"""

from __future__ import annotations

import hashlib
import logging
import os
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote, urlparse

from kivora.core.paths import is_frozen

logger = logging.getLogger(__name__)

# The repository is private, so api.github.com answers 404 to clients without a
# token. The landing site proxies the release through its server-side token and
# is the only endpoint every installed app can read.
DEFAULT_RELEASE_URL = "https://kivora.ubaidullahsaeed.me/api/download?format=json"
RELEASE_PAGE_URL = "https://kivora.ubaidullahsaeed.me/"
RELEASE_URL_ENV = "KIVORA_UPDATE_URL"
DOWNLOAD_HOSTS = frozenset(
    {
        "github.com",
        "api.github.com",
        "objects.githubusercontent.com",
        "release-assets.githubusercontent.com",
    }
)
CONNECT_TIMEOUT = 15.0
READ_TIMEOUT = 600.0
EXIT_DELAY_SECONDS = 1.8


class UpdateUnsupported(RuntimeError):
    """This build or platform cannot install its own updates."""


class UpdateError(RuntimeError):
    """The update could not be downloaded or verified."""


@dataclass(frozen=True)
class UpdateRelease:
    version: str
    installer: UpdateAsset
    checksums: UpdateAsset | None


@dataclass(frozen=True)
class UpdateAsset:
    name: str
    url: str


def self_update_supported(platform: str | None = None, frozen: bool | None = None) -> bool:
    """True only where Kivora owns an installer to run (Windows packaged app)."""
    current_platform = sys.platform if platform is None else platform
    current_frozen = is_frozen() if frozen is None else frozen
    return current_platform == "win32" and current_frozen


def version_tuple(value: str) -> tuple[int, ...]:
    parts: list[int] = []
    for piece in value.strip().lstrip("vV").split("."):
        digits = "".join(ch for ch in piece if ch.isdigit())
        if not digits:
            break
        parts.append(int(digits))
    return tuple(parts)


def _release_url(override: str | None = None) -> str:
    return override or os.environ.get(RELEASE_URL_ENV) or DEFAULT_RELEASE_URL


def asset_base(metadata_url: str) -> str:
    """The download endpoint that mirrors the metadata endpoint."""
    parsed = urlparse(metadata_url)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"


def _is_trusted(url: str, base: str) -> bool:
    """Only HTTPS downloads from GitHub or the configured update service."""
    parsed = urlparse(url)
    if parsed.scheme != "https":
        return False
    host = (parsed.hostname or "").lower()
    trusted = set(DOWNLOAD_HOSTS)
    base_host = (urlparse(base).hostname or "").lower()
    if base_host:
        trusted.add(base_host)
    return host in trusted


def select_assets(payload: dict, metadata_url: str | None = None) -> UpdateRelease:
    """Pick the Windows installer and its checksum file from a release."""
    tag = str(payload.get("tag_name") or payload.get("version") or "").strip()
    version = tag.lstrip("vV")
    if not version:
        raise UpdateError("The release did not report a version.")

    assets = payload.get("assets")
    if not isinstance(assets, list):
        raise UpdateError("The release did not list any files.")

    base = asset_base(_release_url(metadata_url))
    installer: UpdateAsset | None = None
    checksums: UpdateAsset | None = None
    for item in assets:
        if not isinstance(item, dict):
            continue
        name = str(item.get("name") or "").strip()
        if not name:
            continue
        # GitHub's API gives a direct URL; the landing proxy gives a name only.
        direct = str(item.get("browser_download_url") or "").strip()
        url = direct if direct else f"{base}?asset={quote(name, safe='')}"
        if not _is_trusted(url, base):
            continue
        lowered = name.lower()
        if (
            installer is None
            and lowered.endswith(".exe")
            and "setup" in lowered
            and lowered.startswith("kivora")
        ):
            installer = UpdateAsset(name=name, url=url)
        elif checksums is None and lowered == "sha256sums.txt":
            checksums = UpdateAsset(name=name, url=url)

    if installer is None:
        raise UpdateError("This release has no Windows installer to install.")
    return UpdateRelease(version=version, installer=installer, checksums=checksums)


def fetch_release(override: str | None = None) -> dict:
    import httpx

    with httpx.Client(
        timeout=httpx.Timeout(CONNECT_TIMEOUT, read=READ_TIMEOUT),
        follow_redirects=True,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": "Kivora-Updater",
        },
    ) as client:
        try:
            response = client.get(_release_url(override))
        except Exception as exc:  # noqa: BLE001 - network failures are user facing
            raise UpdateError("Could not reach the update service.") from exc
    if response.status_code != 200:
        raise UpdateError("The update service did not return a release.")
    payload = response.json()
    if not isinstance(payload, dict):
        raise UpdateError("The update service returned an unexpected response.")
    return payload


def download_asset(asset: UpdateAsset, destination: Path) -> Path:
    """Download to disk. Python's download carries no Zone.Identifier, so
    Windows does not attach SmartScreen's mark of the web."""
    import httpx

    destination.parent.mkdir(parents=True, exist_ok=True)
    with httpx.Client(
        timeout=httpx.Timeout(CONNECT_TIMEOUT, read=READ_TIMEOUT),
        follow_redirects=True,
        headers={"User-Agent": "Kivora-Updater"},
    ) as client:
        try:
            with client.stream("GET", asset.url) as response:
                if response.status_code != 200:
                    raise UpdateError(f"Could not download {asset.name}.")
                with destination.open("wb") as handle:
                    for chunk in response.iter_bytes():
                        handle.write(chunk)
        except UpdateError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise UpdateError(f"Could not download {asset.name}.") from exc
    return destination


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def expected_checksum(sums_text: str, filename: str) -> str | None:
    for line in sums_text.splitlines():
        parts = line.strip().split()
        if len(parts) >= 2 and parts[-1].lstrip("*") == filename:
            return parts[0].lower()
    return None


def verify_checksum(installer: Path, sums_text: str | None) -> None:
    """Refuse to run an installer that does not match the published hash."""
    if not sums_text:
        raise UpdateError("The release did not publish a checksum; refusing to update.")
    expected = expected_checksum(sums_text, installer.name)
    if not expected:
        raise UpdateError("The release checksum does not cover this installer.")
    actual = sha256_of(installer)
    if actual != expected:
        raise UpdateError("The downloaded installer did not match its checksum.")


def _ps(value: str) -> str:
    # Inside a single-quoted PowerShell string a quote is doubled.
    return value.replace("'", "''")


def helper_script(
    *, app_pid: int, installer: Path, install_dir: Path, log_path: Path | None = None
) -> str:
    """The detached helper that installs and relaunches Kivora.

    It waits for *every* Kivora process to close (an update launched from a
    second instance would otherwise fail on locked files), runs the installer
    silently, and **always** starts the app again — a failed install must not
    leave the user with no application at all. Every step is written to a log
    so a failed update can be explained instead of guessed at.
    """
    exe = install_dir / "Kivora.exe"
    log = log_path or (installer.parent / "apply-update.log")
    lines = [
        "$ErrorActionPreference = 'Stop'",
        f"$appPid = {int(app_pid)}",
        f"$log = '{_ps(str(log))}'",
        "function Write-Log([string]$m) { "
        "Add-Content -Path $log -Value ((Get-Date -Format o) + ' ' + $m) }",
        "try {",
        "  Write-Log 'waiting for Kivora to close'",
        "  $deadline = (Get-Date).AddSeconds(120)",
        "  while ((Get-Process -Name 'Kivora' -ErrorAction SilentlyContinue) -and "
        "((Get-Date) -lt $deadline)) { Start-Sleep -Milliseconds 500 }",
        "  Start-Sleep -Milliseconds 800",
        f"  $installer = '{_ps(str(installer))}'",
        f"  $installDir = '{_ps(str(install_dir))}'",
        f"  $exe = '{_ps(str(exe))}'",
        "  Write-Log ('installing ' + $installer)",
        # /DIR needs quoting for paths with spaces; [char]34 keeps the
        # PowerShell source free of nested quotes.
        "  $q = [char]34",
        "  $installArgs = @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "
        "'/SP-', '/CLOSEAPPLICATIONS', '/RESTARTAPPLICATIONS', '/LOG', "
        "('/DIR=' + $q + $installDir + $q))",
        "  $code = 1",
        "  for ($attempt = 1; $attempt -le 2; $attempt++) {",
        "    $proc = Start-Process -FilePath $installer "
        "-ArgumentList $installArgs -PassThru -Wait",
        "    $code = $proc.ExitCode",
        "    Write-Log ('installer attempt ' + $attempt + ' exit code ' + $code)",
        "    if ($code -eq 0) { break }",
        "    Start-Sleep -Seconds 3",
        "  }",
        "} catch {",
        "  Write-Log ('update failed: ' + $_.Exception.Message)",
        "} finally {",
        "  if (Test-Path -LiteralPath $exe) {",
        "    $installed = (Get-Item -LiteralPath $exe).VersionInfo.FileVersion",
        "    Write-Log ('starting ' + $exe + ' version ' + $installed)",
        "    Start-Process -FilePath $exe",
        "  } else {",
        "    Write-Log ('could not find ' + $exe)",
        "  }",
        "}",
        "",
    ]
    return "\n".join(lines)


def launch_helper(script: Path) -> None:
    """Start the detached helper that survives this process exiting."""
    return _launch_helper_on(sys.platform, script)


def _launch_helper_on(platform: str, script: Path) -> None:
    creationflags = 0
    if platform == "win32":
        # DETACHED_PROCESS | CREATE_NO_WINDOW
        creationflags = 0x00000008 | 0x08000000
    subprocess.Popen(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-WindowStyle",
            "Hidden",
            "-File",
            str(script),
        ],
        creationflags=creationflags,
        close_fds=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def schedule_exit(delay: float = EXIT_DELAY_SECONDS) -> None:
    """Quit after the response has had time to reach the window."""
    timer = threading.Timer(delay, os._exit, args=(0,))
    timer.daemon = True
    timer.start()


def install_update(
    *,
    current_version: str,
    platform: str | None = None,
    frozen: bool | None = None,
    release_url: str | None = None,
    exit_after: bool = True,
) -> UpdateRelease:
    """Download, verify and hand off to the installer helper."""
    if not self_update_supported(platform, frozen):
        raise UpdateUnsupported(
            "In-app updates are available in the Windows app. Use the download "
            "link to get the latest version."
        )

    release = select_assets(fetch_release(release_url), release_url)
    if version_tuple(release.version) <= version_tuple(current_version):
        raise UpdateError("Kivora is already up to date.")

    install_dir = Path(sys.executable).resolve().parent
    if not (install_dir / "Kivora.exe").is_file():
        # Never install into a folder that is not this running app: a moved or
        # unpacked copy would otherwise be "updated" somewhere else.
        raise UpdateError(
            "This copy of Kivora is not an installed app. Download the new "
            "version from the releases page instead."
        )

    workdir = Path(tempfile.mkdtemp(prefix="kivora-update-"))
    installer = download_asset(release.installer, workdir / release.installer.name)

    sums_text: str | None = None
    if release.checksums is not None:
        sums_path = download_asset(release.checksums, workdir / release.checksums.name)
        sums_text = sums_path.read_text(encoding="utf-8", errors="replace")
    verify_checksum(installer, sums_text)

    script = workdir / "apply-update.ps1"
    script.write_text(
        helper_script(
            app_pid=os.getpid(),
            installer=installer,
            install_dir=install_dir,
            log_path=script.with_suffix(".log"),
        ),
        encoding="utf-8-sig",
    )
    launch_helper(script)
    logger.info("Installing Kivora %s from %s", release.version, installer)
    if exit_after:
        schedule_exit()
    return release
