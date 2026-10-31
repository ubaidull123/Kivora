# In-app updates (Windows)

Kivora updates itself from GitHub Releases. This document covers how it works,
what has to be configured, and how to recover if an update fails.

## Why not `tauri-plugin-updater`

Kivora is not a Tauri application. The desktop shell is **pywebview** with a
**FastAPI** backend, bundled by **PyInstaller** and installed by **Inno Setup**
(`installer/kivora.iss`); the CLI ships as a wheel through `uv tool`. Tauri's
updater only exists inside the Tauri runtime and expects `tauri.conf.json`,
Tauri's own signature format and its NSIS updater artifacts — adopting it would
mean rewriting the desktop shell, not adding an updater.

The updater below is the same idea with the pieces this stack actually has:
release metadata from GitHub, a downloaded installer, a checksum, a detached
helper that waits for the app to exit, and a silent install.

## Architecture

The GitHub repository is **private**, so `api.github.com/.../releases/latest`
answers `404` to any client without a token. Installed apps therefore use the
landing site, which proxies the release with its server-side token:

- metadata: `https://kivora.ubaidullahsaeed.me/api/download?format=json`
- files: `https://kivora.ubaidullahsaeed.me/api/download?asset=<filename>`

(Kivora still accepts direct GitHub asset URLs when `KIVORA_UPDATE_URL` points
at the GitHub API, for development.)

```
Help → Check for updates
        │
        ▼
POST /api/updates/check     (services/settings.check_for_updates)
  landing proxy → version, release URL, self_update_supported
        │  update available + Windows packaged build
        ▼
POST /api/updates/install   (services/updater.install_update)
  1. re-read the release, refuse if not newer
  2. download Kivora-Setup-<ver>.exe and SHA256SUMS.txt to %TEMP%
  3. verify SHA-256 (refuse on mismatch or missing checksum)
  4. write apply-update.ps1
         wait for this PID to exit
         run installer /VERYSILENT /SUPPRESSMSGBOXES /NORESTART /DIR=<install dir>
         start <install dir>\Kivora.exe
  5. launch the helper detached, answer the request, exit after ~1.8 s
        │
        ▼
Kivora reopens on the new version
```

The user data folder (`%LOCALAPPDATA%\Kivora`, or a custom workspace) is never
touched: the installer only replaces program files. The workspace pointer,
SQLite database, artifacts, attachments, backups, preferences and keyring
credentials stay where they are.

## Code signing (recommended)

CI signs `Kivora.exe` and the installer when these repository secrets exist:

- `WINDOWS_SIGNING_PFX` — base64 PKCS#12 certificate
- `WINDOWS_SIGNING_PASSWORD`

Unsigned builds still work; users may see SmartScreen's "unrecognised app"
prompt once.

## Update integrity

- Every release publishes `SHA256SUMS.txt` next to the installer.
- The updater refuses to run an installer whose SHA-256 does not match, and
  refuses releases with no checksum at all.
- Downloads come from Python's HTTP client, not a browser, so Windows does not
  attach the mark-of-the-web; the installer runs without a SmartScreen block.
- Only `github.com` / `*.githubusercontent.com` download URLs are accepted.

## Checking and installing

- **Help & support → Check for updates.** Works without signing in; the check
  is a public GitHub API call.
- When an update is available the Windows app shows **Update now**; other
  platforms and source checkouts show **Download update** instead.
- `self_update_supported` in `POST /api/updates/check` says which one applies.

## Publishing a version

1. Bump the version in `pyproject.toml`, `src/kivora/__init__.py` and
   `installer/kivora.iss` (`MyAppVersion`).
2. `uv lock` (keeps `uv.lock` in sync).
3. Update `RELEASE_NOTES.md`.
4. Commit, merge to `master`.
5. Tag and push: `git tag -a v0.1.5 -m "Kivora 0.1.5" && git push origin v0.1.5`.

The `windows-installer` job builds `Kivora-Setup-<ver>.exe`, writes
`SHA256SUMS.txt`, and publishes both to the GitHub release. The landing page
(`/api/download?os=windows`) always redirects to the newest release.

## How the install step behaves (2.0.1+)

The helper that applies an update now:

1. **waits for every `Kivora.exe` process**, up to 120 seconds — waiting on one
   PID left a second instance holding the files, which is the most common cause
   of "the app closed and nothing changed";
2. runs the installer silently, **retrying once** if it exits non-zero (a file
   can still be locked for a moment after the process ends);
3. **always restarts Kivora**, even when the install failed, so a failed update
   never leaves the user without an app;
4. writes every step to `%TEMP%\kivora-update-*\apply-update.log`
   (installer attempt, exit code, and the launched version).

The installer itself no longer touches `workspace_path.txt` during a silent
run: the wizard never fills that page, and treating the empty value as "use the
default" silently moved a user's notes back to the default folder.

## Recovering a build older than 2.0.1

Those builds carry the old helper, so the fixes above do not reach them. One
manual install is needed:

1. Download `Kivora-Setup-<version>.exe` from the releases page.
2. Run it once; it upgrades in place and keeps the workspace folder.
3. From the next release on, in-app updates use the new helper.

## Recovery

If an update fails:

- The helper only starts the new executable when the installer exits `0`.
  Otherwise the old files are untouched and Kivora simply does not relaunch;
  start it from the Start Menu or Desktop shortcut.
- A half-downloaded installer is discarded: hashes are checked before launch.
- Manual recovery: download `Kivora-Setup-<ver>.exe` from the release page and
  run it. It upgrades in place; user data is not modified.
- Logs: `%LOCALAPPDATA%\Kivora\logs\kivora.log`.

## Limitations

- **Windows packaged app only.** macOS/Linux installs are updated by re-running
  the install script (`uv tool install --force --reinstall`).
- **No automatic rollback.** A bad release must be replaced by a newer tag; the
  installer cannot restore the previous version.
- **Installs older than 0.1.4** have no updater. They must run the 0.1.4+
  installer once by hand; from then on updates are in-app. Their data folder and
  install location are preserved because the installer keeps the same
  `AppId`.
- Updates are per-user; no elevation is involved.
