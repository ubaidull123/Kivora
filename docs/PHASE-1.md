# Phase 1 — Academic workspace

Status: **complete** (2026-10-20).

## What shipped

- **Courses**
  - create, list, detail, edit, soft delete
  - code, term, color, description
  - duplicate-name protection
  - deleting a course soft-deletes its assignments and notes
  - assignment and open-assignment counts

- **Assignments**
  - create, list, detail, edit, soft delete
  - course link, due date/time, priority, status
  - checklist items with add, toggle, edit, delete
  - filters by course, status, and date range
  - duplicate-title protection within a course
  - past due dates are allowed
  - timezone stored with each assignment

- **Home dashboard**
  - today's deadlines
  - next seven days, grouped by day
  - recent notes
  - counts: active courses, active assignments, due this week
  - the existing artifact creation flow remains available

- **Upcoming**
  - today + the next seven days, grouped by day
  - per-day empty states
  - course color, priority, status, checklist progress

- **Calendar**
  - month grid with per-day deadline counts
  - previous/next/today navigation
  - selected-day side panel
  - empty-day state

- **Timezone behavior**
  - profile timezone is validated as IANA
  - dashboard, upcoming, and calendar group deadlines in the profile timezone
  - assignment input is interpreted in the profile timezone and stored as UTC
  - Settings includes "Use this device's timezone"

## API added

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/courses` | list active courses with counts |
| POST | `/api/courses` | create a course |
| GET | `/api/courses/{id}` | course detail |
| PATCH | `/api/courses/{id}` | update a course |
| DELETE | `/api/courses/{id}` | soft delete + hide children |
| GET | `/api/assignments` | list/filter assignments |
| POST | `/api/assignments` | create with optional checklist |
| GET | `/api/assignments/{id}` | detail with checklist |
| PATCH | `/api/assignments/{id}` | update |
| DELETE | `/api/assignments/{id}` | soft delete |
| PATCH | `/api/assignments/{id}/status` | set todo/doing/done |
| POST | `/api/assignments/{id}/checklist` | add item |
| PATCH | `/api/assignments/{id}/checklist/{itemId}` | edit/toggle |
| DELETE | `/api/assignments/{id}/checklist/{itemId}` | delete item |
| GET | `/api/dashboard` | home summary |
| GET | `/api/upcoming?days=8` | day-grouped deadlines |
| GET | `/api/calendar?month=YYYY-MM` | month view |

## UI added

- `/courses` and `/courses/:id`
- `/assignments` and `/assignments/:id`
- `/upcoming`
- `/calendar`
- Home dashboard sections for today, next seven days, and recent notes
- Sidebar navigation for all primary views

## Verification

```bash
uv run ruff check src tests scripts   # all passed
uv run pyright                         # 0 errors
uv run pytest -q                       # 57 passed, 6 E2E skipped

KIVORA_E2E_URL=http://127.0.0.1:5173 uv run pytest tests/e2e -q
# 6 passed

pnpm --dir web lint
pnpm --dir web typecheck
pnpm --dir web build
# green

pnpm build
# PyInstaller bundle built

Kivora packaged app + full E2E suite
# 6 passed, zero errors in the packaged log
# courses cleaned up after the run
```

## Decisions and limits

> Tracked in [`BACKLOG.md`](BACKLOG.md).

- Duplicate course names and duplicate assignment titles per course are
  enforced in the service layer. DB-level partial unique indexes are deferred
  until the schema stabilizes.
- Checklist positions and course/assignment positions are stored; drag-and-drop
  reordering is not built yet.
- The course "Notes" tab is a Phase 2 placeholder.
- Search, attachments, and the note editor remain Phase 2.
- Import/export, backup/restore, and typed destructive confirmations remain
  Phase 5.
- Recurring assignments are not in v1.

## Next: Phase 2

1. Notes CRUD with Markdown editor and autosave.
2. Note versions and optimistic concurrency.
3. FTS5 search UI across notes, assignments, and courses.
4. One attachment per note (PDF, PNG, JPEG, TXT, MD).
5. Recent notes on the home dashboard become clickable.
6. Note editor accessibility and autosave states.
