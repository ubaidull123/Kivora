# Phase 13 — Backup retention and safety

Status: **complete** (2026-10-22, commit `2a9d94c`).

## Scope

| ID | Item | Priority |
| --- | --- | --- |
| B-052 | Backup schedule, retention policy, and automatic cleanup | P2 |

## Behavior

- A new setting, **Automatic safety backup**, creates at most one backup per
  24 hours when Kivora starts. It is off by default.
- Kivora keeps the newest 10 local backups and automatically removes older
  snapshots after a backup is created.
- Settings now lists backups with a delete action in addition to download and
  restore. Deleting a backup requires typed confirmation.
- Manual backups continue to work exactly as before.

Backup filenames now use the trailing six characters of the sortable ID. Before
this phase, backups created in the same second could reuse a name and silently
overwrite each other.

## Verification

```text
Backend tests                         144 passed, 34 E2E skipped
Browser E2E                           34 passed
Packaged-app E2E                      34 passed
Axe WCAG 2.0/2.1 A + AA               0 violations, light and dark
Main bundle                           204.0 kB gzipped / 250 kB budget
```

Screenshots:

- [`screenshots/backup-retention-desktop.png`](screenshots/backup-retention-desktop.png)
- [`screenshots/backup-retention-mobile.png`](screenshots/backup-retention-mobile.png)
- [`screenshots/backup-retention-dark.png`](screenshots/backup-retention-dark.png)

GitHub Actions run
[`39820545426`](https://github.com/ubaidull123/Kivora/actions/runs/39820545426)
completed green across Python, Web, Browser, and Windows installer jobs. The
docs-only completion run
[`39820758819`](https://github.com/ubaidull123/Kivora/actions/runs/39820758819)
also completed green.

## Limits

- The automatic schedule runs on application start; there is no continuous
  background scheduler while the window stays open (B-068).
- Retention defaults to the newest 10 backups and is not exposed as a Settings
  control yet.
