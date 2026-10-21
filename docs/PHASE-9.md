# Phase 9 — Calendar planning and audit review

Status: **complete** (2026-10-22, commit `8cd617a`).

## Scope

| ID | Item | Priority |
| --- | --- | --- |
| B-039 | Calendar week view and drag-to-reschedule | P2 |
| B-056 | Activity filters and pagination | P2 |

## Calendar week view

- The Calendar page now has a segmented **Month / Week** switch. Month remains
  the default, so existing month browsing and the selected-day panel are
  unchanged.
- Week starts Monday and covers seven local dates, including ranges across month
  and year boundaries. Previous/next week and Today update the whole view.
- `GET /api/calendar/range?start=YYYY-MM-DD&days=7` supplies the same
  `AssignmentSummary` shape as the month endpoint.
- Each deadline can be dragged onto another day. The local time of day and the
  configured profile timezone are preserved; only the date changes.
- Each card also has keyboard-accessible earlier/later controls, so rescheduling
  does not depend on pointer drag. Both paths use the existing assignment PATCH
  endpoint and invalidate calendar, dashboard, upcoming, and assignment caches.
- Week cards wrap titles to two lines and stay usable in the one-column mobile
  layout.

## Activity filters

- Agent runs can be filtered by agent type, run status, and a date window.
- The date window also applies to the Files tab. Agent/status filters are disabled
  while Files is selected.
- Existing pagination remains in place: 20 runs per page and 10 files per page.
  Changing a filter resets both views to page one; **Clear filters** restores the
  unfiltered history.
- `GET /api/audit` accepts `agent_type`, `status`, and `days` alongside the
  existing `limit`, keeping old clients compatible.

## Verification

```text
Backend tests                         133 passed, 29 E2E skipped
Browser E2E                           29 passed
Packaged-app E2E                      29 passed
Axe WCAG 2.0/2.1 A + AA               0 violations, light and dark
Week view at 390/834/1440 px          0 horizontal overflow
Main bundle                           within the 250 kB gzip budget
```

GitHub Actions run
[`39661349228`](https://github.com/ubaidull123/Kivora/actions/runs/39661349228)
is green across Python, Web, Browser, and Windows installer jobs. The Windows
job built, installed, launched, and uninstalled the app; browser tests passed
the full 29-test suite.

Screenshots:

- [`screenshots/calendar-week-desktop.png`](screenshots/calendar-week-desktop.png)
- [`screenshots/calendar-week-tablet.png`](screenshots/calendar-week-tablet.png)
- [`screenshots/calendar-week-mobile.png`](screenshots/calendar-week-mobile.png)
- [`screenshots/calendar-week-dark.png`](screenshots/calendar-week-dark.png)
- [`screenshots/activity-filters-desktop.png`](screenshots/activity-filters-desktop.png)
- [`screenshots/activity-filters-mobile.png`](screenshots/activity-filters-mobile.png)
- [`screenshots/activity-filters-dark.png`](screenshots/activity-filters-dark.png)

## Limits

- Recurring assignments remain deferred (B-038); moving one card only changes
  that assignment.
- Activity pagination is still client-side over the latest 500 fetched rows, so
  very large histories would benefit from server cursor pagination (B-061).
- Week view exposes one week at a time; navigate with the arrows or Today. There
  is no multi-week or month-grid drag target.
- No external calendar sync or iCal import was added.
