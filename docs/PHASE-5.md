# Phase 5 — Data rights and hardening

Status: **complete** (2026-10-21, commit `f9902a3`).

## What shipped

Phase 5 makes the local workspace portable and safer to operate.

### Data export

- **JSON export** — profile/config (no secrets), courses, assignments with
  checklists, notes, artifact metadata, and recent `AgentRun` records.
- **Assignments CSV** — a spreadsheet-friendly file with course, title,
  description, due date, status, priority, and checklist columns.
- **ZIP export** — the JSON, assignments CSV, non-secret config, README, and the
  actual artifact and attachment files. API keys are never included.

### Import

- **Cogstone-style / Kivora JSON** — accepts top-level `courses`,
  `assignments`, and `notes`, plus nested course assignments/notes and a
  `{ "data": ... }` wrapper.
- **Assignments CSV** — accepts the Cogstone-style
  `courseName,title,dueAt,priority,status,description` columns as well as the
  richer Kivora export headers. Course rows are created or reused by name/code.
- Validation reports row-level errors and writes **nothing** when any row is
  invalid. Unknown note links become warnings and are left unset.
- Imports are capped at 20 MB.

### Backup, restore, reset

- **Local backups** include a consistent SQLite snapshot, artifacts,
  attachments, the JSON export, and the non-secret config. They are stored under
  `backups/` and are downloadable from Settings.
- **Restore** validates the ZIP, manifest, SQLite integrity, table set, and path
  safety before replacing anything. It automatically creates a safety backup
  first. The UI reloads after a successful restore.
- **Reset** requires typing `DELETE ALL DATA`; it removes the database,
  artifacts, attachments, backups, config, and the stored AI key, then recreates
  an empty workspace.

### Hardening and quality gates

- Security headers on every response: CSP, `nosniff`, `SAMEORIGIN`,
  `no-referrer`, and a restrictive permissions policy.
- `scripts/secret_scan.py` fails CI on tracked provider keys or private keys.
- `scripts/check_bundle_size.py` enforces a **250 kB gzipped** main-bundle
  budget.
- The Playwright axe-core test checks the ten primary screens against WCAG 2 A
  and AA rules; the current suite has zero violations.
- Typed destructive confirmations now protect courses, notes, assignments,
  artifacts, backup restore, and workspace reset.
- `DELETE /api/artifacts/{id}` and the Artifacts page remove the row and file.
- The new **Activity** page shows `AgentRun` history and recent artifacts without
  exposing prompt bodies.

### Carry-over fixes

- The PDF renderer now ships **Noto Sans** (regular, bold, italic) and renders
  Latin, Greek, and Cyrillic content. The font is included in the wheel and
  PyInstaller bundle.
- JPEG attachment coverage was added.
- Active course names and assignment titles are protected by partial unique
  indexes at the SQLite layer.
- AI quotas are editable in Settings instead of hardcoded.
- Prompt-injection coverage now includes closing-tag attempts and model attempts
  to change the requested artifact format.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/data/summary` | counts + local backup list |
| GET | `/api/data/export/json` | full JSON export |
| GET | `/api/data/export/csv` | assignments CSV |
| GET | `/api/data/export/zip` | ZIP with data and files |
| POST | `/api/data/import?dry_run=false` | JSON or CSV upload |
| GET/POST | `/api/data/backups` | list / create a local backup |
| GET | `/api/data/backups/{name}` | download a backup |
| POST | `/api/data/restore` | restore a validated backup ZIP |
| POST | `/api/data/reset` | typed workspace reset |
| DELETE | `/api/artifacts/{id}` | soft-delete an artifact and its file |
| GET | `/api/audit` | agent runs + recent artifacts |

Errors keep the existing `detail.code` shape. Import errors add
`detail.errors: [{row, message}]`. Restore and reset use
`invalid_backup`, `reset_confirmation_required`, and `invalid_import`.

## Verification

```bash
uv run ruff check src tests scripts hatch_build.py   # passed
uv run pyright                                       # 0 errors
uv run pytest -o addopts="" -q                       # 123 passed, 17 E2E skipped
uv run python scripts/secret_scan.py                 # passed
uv run python scripts/check_bundle_size.py           # 193.6 kB / 250 kB

KIVORA_E2E_URL=http://127.0.0.1:4317 uv run pytest tests/e2e -q
# 17 passed, including axe-core across ten screens

pnpm --dir web lint
pnpm --dir web typecheck
pnpm --dir web build
# green

pnpm build
# PyInstaller bundle built with the UI, migrations, and Noto Sans assets

Packaged Kivora headless + full E2E suite
# 17 passed, zero tracebacks in the packaged log

uv build --wheel
# wheel contains kivora/assets/NotoSans-*.ttf, the UI, and migration 0004
```

GitHub Actions run
[`39611206498`](https://github.com/ubaidull123/Kivora/actions/runs/39611206498)
is green: Python checks, Web checks, Browser tests, and the Windows installer
build/smoke test all passed. The Node 20 deprecation annotations are the known
B-044 maintenance item, not failures.

## Limits

> Tracked in [`BACKLOG.md`](BACKLOG.md).

- Backups are manual; there is no schedule or automatic retention policy (B-052).
- Backup/restore replaces the whole local database; the UI reloads and there is
  no per-record merge UI (B-053).
- Noto Sans covers Latin, Greek, and Cyrillic; CJK, Arabic, and other large
  scripts still need additional fonts (B-054).
- JSON import restores text data only. Artifact/attachment binaries travel in the
  ZIP export and full backup, not in the JSON import (B-055).
- The audit viewer shows the latest 100 runs and artifacts with no filters or
  pagination (B-056). **Resolved in Phase 9.**
- The bundle budget checks the main route; lazy Mermaid and KaTeX chunks remain
  intentionally large and are loaded on demand.
- CSP allows jsDelivr so the local API docs can load Swagger assets; the app
  itself only loads local scripts and styles.
- Axe covers WCAG A/AA on primary screens, not AAA or every possible state.
- Reset and restore are destructive by design and rely on the typed
  confirmation; there is no undo outside the pre-restore safety backup.

## Next: Phase 6

1. Windows GUI QA on a real Windows 10/11 machine.
2. Installer signing and SmartScreen guidance.
3. macOS signing and a release checklist.
4. Final CLI/PS1 smoke and release notes.
