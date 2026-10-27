# Kivora — Release Runbook

This is the checklist for cutting a Kivora release. Phase 6 is a release
candidate until the manual Windows GUI pass and any certificate signing are
complete.

## 1. Preconditions

- `master` is clean and pushed.
- Version is updated in `src/kivora/__init__.py` and
  `installer/kivora.iss` (they must match).
- CI is green on the release commit.
- The Cloudflare support Worker is deployed and the repository variables
  `KIVORA_SUPPORT_API_URL` and `KIVORA_TURNSTILE_SITE_KEY` are set.
- The Windows installer artifact and `SHA256SUMS.txt` were uploaded.
- A backup of the current release data has been taken for the upgrade test.

## 2. Local gate

```bash
pnpm bootstrap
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

Then run the packaged app against a temporary data folder and run the full E2E
suite:

```bash
dist/Kivora/Kivora --headless --data-dir /tmp/kivora-release-data --port 4399
KIVORA_E2E_URL=http://127.0.0.1:4399 uv run pytest tests/e2e -q
```

## 3. Certificates and signing

### Windows

Add repository secrets:

- `WINDOWS_SIGNING_PFX`: base64-encoded `.pfx` signing certificate.
- `WINDOWS_SIGNING_PASSWORD`: its password.

The Windows CI job signs `dist\Kivora\Kivora.exe` before building the installer,
then signs the installer. Without the secrets, signing is skipped and the job
still succeeds. Verify the result on Windows:

```powershell
Get-AuthenticodeSignature .\Kivora-Setup-0.1.0.exe | Format-List
```

A trusted signature should show `Status : Valid`.

### macOS

Build and sign locally:

```bash
pnpm build
CODESIGN_IDENTITY="Developer ID Application: ..." ./scripts/sign_macos.sh
spctl --assess --type execute --verbose=4 dist/Kivora.app
```

Without `CODESIGN_IDENTITY`, the script uses an ad-hoc signature. A Developer ID
certificate is required for Gatekeeper trust and notarization. Notarization is
not automated yet (B-042).

## 4. Manual Windows GUI matrix (B-040)

Run on a physical Windows 10/11 x64 machine, not only CI:

1. Install from the artifact with a standard user; confirm no admin prompt.
2. Record the SmartScreen behavior and whether the signature is valid.
3. Launch via Start Menu; confirm the desktop window opens.
4. Open browser mode from the CLI; confirm `127.0.0.1` access works.
5. Set profile name/timezone; confirm persistence after restart.
6. Store an AI key; run **Test connection**; enable AI and run one summary.
7. Create a course, assignment, checklist, note, attachment, and search result.
8. Create every artifact format. Open the Office/PDF files in their native apps.
9. Create a Mermaid diagram; confirm the browser-rendered SVG validates.
10. Export JSON/CSV/ZIP; import the ZIP data or a CSV into a fresh workspace.
11. Create a backup, delete data, restore the backup, and confirm the note and
    attachment return.
12. Reset the workspace with the typed phrase; confirm the key is cleared.
13. Confirm CSP/security headers do not break the UI, previews, or Mermaid.
14. Uninstall; confirm the app is removed and user data remains.
15. Reinstall and confirm the existing data opens.
16. Upgrade from the previous installer and repeat the core create/export flow.

Record results in the release issue/PR. Any data-loss or launch failure blocks
the release.

## 5. Tag and publish

1. Commit version/release-note updates.
2. Create and push a version tag:

   ```bash
   git tag v0.1.0
   git push origin v0.1.0
   ```

3. The tagged CI run checks Python, the web app, browser flows, and the Windows
   installer. It publishes a GitHub release with the installer, checksum, and
   generated release notes only after those checks pass.
4. Verify the release download and checksum on a clean Windows machine.
5. Keep the previous installer and a data backup available for rollback.

The workflow publishes Windows desktop installers. Kivora remains a local-first
desktop app; it is not deployed as a public web service because its API has no
accounts or per-student data isolation.

## 6. Rollback

Kivora has no auto-update. If a release is bad:

1. Stop the new version.
2. Restore the pre-upgrade backup from **Settings → Data & backups**.
3. Reinstall the previous installer.
4. Confirm the app launches and the restored data opens.
5. Mark the bad release clearly and publish a fixed build.

## 7. Release record

| Field | Value |
| --- | --- |
| Version | |
| Commit | |
| CI run | |
| Windows installer SHA-256 | |
| Signed (Windows) | yes / no / blocked |
| Signed (macOS) | yes / no / blocked |
| Manual Windows QA | pass / fail / blocked |
| Rollback tested | yes / no |
| Release date | |
