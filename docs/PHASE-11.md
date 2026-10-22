# Phase 11 — Find and organize

Status: **complete** (2026-10-22, commit `c77d10d`).

## Scope

| ID | Item | Priority |
| --- | --- | --- |
| B-032 | Note tags/labels | P2 |
| B-033 | Server-paged search beyond the client cap | P2 |
| B-034 | Approximate search fallback when FTS finds nothing | P2 |

## Note tags

- Notes carry up to 8 tags, each at most 24 characters. Tags are trimmed,
  whitespace-normalized, deduplicated case-insensitively, and stored in the
  `notes.tags` JSON column (migration `0007_note_tags`).
- The note editor shows tag chips with add/remove controls and autosaves tag
  changes with the note. Notes list rows show up to three tags, and the Notes
  page can filter by any tag in the loaded set.
- Tags are included in note create/update API payloads, note summaries/full
  notes, and JSON/ZIP exports. JSON import validates tag count and lengths.

## Search paging

- `GET /api/search` now accepts `offset` and returns additive `total`, `offset`,
  `limit`, and `fallback` fields.
- The Search page requests one 15-result page at a time from the server instead
  of slicing a capped client array. Filters and search terms are preserved while
  paging.

## Approximate fallback

- If FTS5 returns no matches, the backend runs a bounded substring fallback over
  note titles/bodies, assignment titles/descriptions, and course names/codes/
  terms/descriptions.
- Fallback snippets highlight the matched substring and the UI shows a calm
  “approximate substring matches” notice.
- LIKE patterns escape `!`, `%`, and `_` so input remains literal.

## Verification

```text
Backend tests                         140 passed, 33 E2E skipped
Browser E2E                           33 passed
Packaged-app E2E                      33 passed
Axe WCAG 2.0/2.1 A + AA               0 violations, light and dark
Main bundle                           within the 250 kB gzip budget
```

Screenshots:

- [`screenshots/note-tags-desktop.png`](screenshots/note-tags-desktop.png)
- [`screenshots/note-tags-mobile.png`](screenshots/note-tags-mobile.png)
- [`screenshots/note-tags-dark.png`](screenshots/note-tags-dark.png)
- [`screenshots/notes-tags-desktop.png`](screenshots/notes-tags-desktop.png)
- [`screenshots/search-fallback-desktop.png`](screenshots/search-fallback-desktop.png)
- [`screenshots/search-fallback-mobile.png`](screenshots/search-fallback-mobile.png)

GitHub Actions run
[`39795252340`](https://github.com/ubaidull123/Kivora/actions/runs/39795252340)
completed green across Web, Browser, Windows installer, and Python jobs.

## Limits

- Tags are not yet indexed by FTS5; tag text is not a search field (B-064).
- FTS results are capped at 200 per type, so `total` is exact up to 600
  combined matches (B-065).
- Notes-page tag filtering operates over the latest 200 notes loaded by the
  page (B-066).
