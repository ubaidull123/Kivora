# Phase 10 — AI review and streaming

Status: **complete** (2026-10-22, commit `40823b7`).

## Scope

| ID | Item | Priority |
| --- | --- | --- |
| B-047 | Summary history and stale-summary marker | P2 |
| B-050 | De-duplicate Breakdown checklist steps | P2 |
| B-058 | Streamed assistant tasks and server-side cancellation | P2 |

## Summary review

- `notes.summary_version` records the note version a summary was generated from.
- Each successful summary is stored in `note_summaries`; the latest 20 are kept.
- Note output includes `summary_stale` when the note has changed after the
  summary. The note editor shows a **Stale** badge, a regenerate action, and a
  collapsible history with each summary's source version.
- Summarizing no longer increments the note content version, so it cannot
  create a false autosave conflict.

## Breakdown quality

- Breakdown normalizes case and whitespace and skips checklist steps already
  present on the assignment.
- `sub_tasks` contains only newly added items; repeated runs can return an empty
  list without duplicating the checklist.
- Duplicate steps inside one generated response are also skipped.

## Streaming and cancellation

- The Assistant starts a task with `POST /api/agents/tasks` and consumes
  `GET /api/agents/tasks/{task_id}/events` as Server-Sent Events.
- Stage events cover preparing, provider wait, validation, and saving; the
  terminal event carries the same result shape as the synchronous endpoint.
- `POST /api/agents/tasks/{task_id}/cancel` marks the server task cancelled.
  Agent code checks cancellation before the provider call and again before
  saving; cancelled runs are recorded in `AgentRun` with status `cancelled` and
  no note, checklist, or artifact write is committed.
- The existing synchronous endpoints remain for the note editor and other
  clients.
- Assistant history still keeps completed, failed, and cancelled turns locally.

## Verification

```text
Backend tests                         137 passed, 30 E2E skipped
Browser E2E                           30 passed
Packaged-app E2E                      30 passed
Axe WCAG 2.0/2.1 A + AA               0 violations, light and dark
Main bundle                           within the 250 kB gzip budget
```

The summary-history/stale UI and streamed assistant flow are covered by browser
tests; cancellation is covered by a blocking-provider backend test. The local
packaged app passed all 30 browser tests. Main bundle: 202.7 kB gzipped.

Screenshots:

- [`screenshots/summary-history-desktop.png`](screenshots/summary-history-desktop.png)
- [`screenshots/summary-history-mobile.png`](screenshots/summary-history-mobile.png)
- [`screenshots/summary-history-dark.png`](screenshots/summary-history-dark.png)

GitHub Actions run
[`39785035338`](https://github.com/ubaidull123/Kivora/actions/runs/39785035338)
is green across Python, Web, Browser, and Windows installer jobs. The Windows
job built, installed, launched, and uninstalled the app; browser tests passed
the full 30-test suite.

## Limits

- Cancellation prevents local persistence and marks the run cancelled, but the
  provider's in-flight HTTP request may still finish upstream; true upstream
  abort/token streaming is tracked as B-062.
- The stream sends task progress and the final response, not every model token.
- Summary history is included in the SQLite backup but not in the portable JSON
  export (B-063).
- Summary history is capped at 20 records per note; the Assistant keeps 30 local
  turns.
