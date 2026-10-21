# Phase 8 — Notes and planning depth

Status: **complete** (2026-10-21, commit `bebd113`).

## Scope

Phase 8 completes three deferred workspace-depth items:

| ID | Item | Priority |
| --- | --- | --- |
| B-030 | Multiple attachments per note | P1 |
| B-031 | Inline text-file attachment preview | P2 |
| B-037 | Drag-and-drop assignment ordering | P1 |

## Multiple attachments

- A note can hold up to 12 files; each file keeps its own download, preview, and
  delete controls. Deleting a note removes every attachment and stored file.
- `GET /api/notes/{id}` returns both a new `attachments` list and the first-file
  `attachment` compatibility field. `GET /api/notes/{id}/attachments`,
  `DELETE /api/attachments/{id}`, and the legacy note-level upload/download/
  delete routes cover old and new clients.
- The SQLite migration rebuilds `attachments` without the old anonymous
  `UNIQUE(note_id)` constraint. The upgrade path from the Phase 7 schema is
  covered by a migration test.
- JSON and ZIP exports include every attachment; the backup path already holds
  the complete attachments directory. JSON import still does not restore
  binaries (B-055).

## Text previews

- TXT and Markdown attachments expand with a read-only preview. Markdown is
  rendered; TXT is shown with preserved whitespace and natural page scrolling.
- Previews are lazy in the sense that they are mounted only inside the closed
  native disclosure and capped at 20,000 characters, so a large text file cannot
  stall the editor. The full file remains downloadable.
- PDF and image previews stay inside per-file disclosures; multiple files no
  longer force one large page section.

## Manual assignment order

- Course detail has an explicit **Manual order** sort. The default remains due
  date everywhere else.
- Rows expose a drag handle plus keyboard-accessible Up/Down buttons. The order
  is saved with `PUT /api/assignments/order`; the endpoint requires every active
  assignment in the course exactly once and updates positions transactionally.
- The UI updates optimistically, rolls back on error, and persists across reload.
- Page-boundary movement works through the arrow controls; the main global
  Assignments page remains due-date sorted.

## Verification

```text
Backend tests                         131 passed, 26 E2E skipped
Browser E2E                           26 passed
Packaged-app E2E                      26 passed
Axe WCAG 2.0/2.1 A + AA               0 violations, light and dark
Primary screens                       0 horizontal overflow at 1440/834/390
Migration 0004 → 0005                 old attachment preserved; second added
Main bundle                           within the 250 kB gzip budget
```

GitHub Actions run
[`39653098070`](https://github.com/ubaidull123/Kivora/actions/runs/39653098070)
is green across Python, Web, Browser, and Windows installer jobs. The Windows
job built, installed, launched, and uninstalled the app; the browser job passed
the full 26-test suite.

The new screens were also checked visually at desktop, tablet, and mobile widths
in both themes. Screenshots:

- [`screenshots/note-attachments-desktop.png`](screenshots/note-attachments-desktop.png)
- [`screenshots/note-attachments-mobile.png`](screenshots/note-attachments-mobile.png)
- [`screenshots/note-attachments-dark.png`](screenshots/note-attachments-dark.png)
- [`screenshots/course-order-desktop.png`](screenshots/course-order-desktop.png)
- [`screenshots/course-order-mobile.png`](screenshots/course-order-mobile.png)
- [`screenshots/course-order-dark.png`](screenshots/course-order-dark.png)

## Limits

- JSON import does not restore attachment binaries; use a full backup (B-055).
- The main Assignments page has no global manual order; manual ordering is scoped
  to a course (B-059).
- Text previews stop at 20,000 characters; larger files are download-only
  (B-060).
- Office and ZIP attachments remain download-only; inline conversion is already
  tracked as B-023.
- The migration downgrade retains only the oldest attachment per note, because
  the old schema cannot represent multiple files.
