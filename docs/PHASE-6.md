# Phase 6 — Release candidate and Windows validation

Status: **release candidate** (2026-10-21, commit `daa9444`). Automated release
checks are in place; the manual Windows GUI pass and certificate signing are
still pending.

## What shipped

- **CLI shell completions** — `kivora --completions bash|zsh|fish|powershell`
  prints a standalone completion script without starting the app.
- **Current GitHub Actions** — checkout, setup-node, upload-artifact,
  pnpm/action-setup, and setup-uv were upgraded off the Node 20 majors.
- **Installer smoke test in CI** — the Windows job now performs a silent
  per-user install, launches the installed app headlessly, creates an artifact,
  stops it, runs the uninstaller, and checks that the executable is removed.
- **Checksums** — the Windows installer job writes `SHA256SUMS.txt` alongside
  the installer and uploads both.
- **Optional signing hooks** — `scripts/sign_windows.ps1` signs the app and
  installer when `WINDOWS_SIGNING_PFX`/`WINDOWS_SIGNING_PASSWORD` are set.
  `scripts/sign_macos.sh` supports Developer ID signing when
  `CODESIGN_IDENTITY` is set.
- **Release documentation** — [`RELEASE_NOTES.md`](../RELEASE_NOTES.md) and
  [`RELEASE.md`](RELEASE.md) cover installation, the manual Windows matrix,
  signing, checksums, tagging, upgrade, rollback, and the release record.
- **Status messaging** — the app and docs identify this build as a release
  candidate rather than a finished Windows release.

## Verification

```bash
uv run ruff check src tests scripts hatch_build.py
uv run pyright
uv run python scripts/secret_scan.py
uv run pytest -o addopts="" -q
pnpm --dir web lint
pnpm --dir web typecheck
pnpm --dir web build
uv run python scripts/check_bundle_size.py
KIVORA_E2E_URL=http://127.0.0.1:4317 uv run pytest tests/e2e -q
pnpm build
uv build --wheel
```

Local verification for this candidate:

```text
ruff / pyright                          passed
pytest                                 128 passed, 17 E2E skipped
Browser E2E                            17 passed
Packaged-app E2E                       17 passed, zero tracebacks
secret scan                            passed
main bundle                            193.6 kB / 250 kB
completion scripts                     bash, zsh, fish, PowerShell
macOS ad-hoc signing                   verified with codesign
Wheel / PyInstaller bundle             built with UI, assets, and migration 0004
```

GitHub Actions run
[`39619277921`](https://github.com/ubaidull123/Kivora/actions/runs/39619277921)
is green. The Windows job built the installer, ran the packaged smoke test,
silently installed it, launched the installed app, created an artifact, ran the
uninstaller, checked removal, wrote `SHA256SUMS.txt`, and uploaded the artifact.
The Node 20 deprecation annotations are gone; only the Ubuntu 26 runner-label
notice remains.

The Windows CI job is the automated release gate for the installer. It cannot
replace the manual GUI pass on physical hardware.

## Remaining release blockers

- **B-040** — manual GUI pass on a real Windows 10/11 machine. This Mac can only
  build and run headless/API/Playwright checks; it cannot validate the Windows
  pywebview/WebView2 experience.
- **B-041** — Windows installer signing needs a code-signing certificate.
  The CI hook is implemented but has no certificate.
- **B-042** — macOS Developer ID signing and notarization need a certificate.
  The local signing script is implemented; the default build remains ad-hoc.
- **B-043** — auto-update is intentionally deferred; release upgrades are manual.

## Release process

Use [`RELEASE.md`](RELEASE.md). A release is not marked **Done** until:

- the automated CI/installer job is green;
- the manual Windows matrix passes;
- signatures are verified where certificates are available;
- checksums and release notes are attached;
- the rollback drill has been recorded.

## Next

Complete the manual Windows QA and certificate signing, then tag and publish the
release. Any issues found in the manual pass should be opened as `Fix Phase 6`
backlog entries and fixed before the tag.
