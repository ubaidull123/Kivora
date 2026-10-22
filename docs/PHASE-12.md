# Phase 12 — Portable workspace

Status: **complete** (2026-10-22, commit `5d405eb`).

## Scope

| ID | Item | Priority |
| --- | --- | --- |
| B-055 | JSON export/import of attachment and artifact binaries | P2 |
| B-063 | Summary history in JSON export/import | P3 |

## Portable JSON

- `GET /api/data/export/json?include_files=1` embeds base64 file content for
  attachments and artifacts within an 8 MB raw-file budget. Anything beyond the
  budget is skipped and listed in `file_warnings`; ZIP remains the complete
  binary export.
- The Search/settings Data panel exposes **JSON with files** alongside the
  metadata-only JSON, CSV, and ZIP exports.
- Import validates base64, size, attachment type, artifact format, tags, and
  summary text before writing anything. Files are written only after validation;
  a failed commit removes newly written files.
- Import recreates attachments, artifact metadata and files, note→artifact links,
  and summary records. Existing metadata-only JSON imports still work.

## Summary history

- Note exports include a `summaries` array with summary text, source version,
  run id, and timestamp.
- Import recreates up to 20 summary records per note and sets the current
  summary version for the imported note.
- Full SQLite backups continue to preserve every history row.

## Verification

```text
Backend tests                         141 passed, 33 E2E skipped
Browser E2E                           33 passed
Packaged-app E2E                      33 passed
Axe WCAG 2.0/2.1 A + AA               0 violations, light and dark
Main bundle                           203.6 kB gzipped / 250 kB budget
```

Screenshots:

- [`screenshots/portable-json-desktop.png`](screenshots/portable-json-desktop.png)
- [`screenshots/portable-json-mobile.png`](screenshots/portable-json-mobile.png)
- [`screenshots/portable-json-dark.png`](screenshots/portable-json-dark.png)

GitHub Actions run
[`39807492487`](https://github.com/ubaidull123/Kivora/actions/runs/39807492487)
completed green across Python, Web, Browser, and Windows installer jobs.

## Limits

- JSON file embedding is capped at 8 MB raw; use ZIP for larger workspaces
  (B-067).
- Background backup scheduling and per-record restore remain separate backlog
  items (B-052, B-053).
- Portable JSON import is additive, not a whole-workspace replacement.
