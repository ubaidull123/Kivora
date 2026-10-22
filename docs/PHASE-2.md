# Phase 2 — Notes, search, attachments

Status: **complete** (2026-10-20).

## What shipped

- **Notes**
  - create, list, detail, update, soft delete
  - Markdown body with Write/Preview tabs
  - course and assignment links (optional)
  - recent notes on the home dashboard are clickable
  - notes list with course filter and attachment indicator
  - course detail Notes tab and assignment detail Linked notes card

- **Autosave**
  - 800 ms debounce after the last edit
  - manual Save and ⌘S / Ctrl+S
  - optimistic concurrency via `version`
  - 409 conflict handling with a reload action
  - localStorage draft kept on save failure or offline
  - draft restore/discard banner on reopen
  - beforeunload warning while unsaved
  - autosave states announced with `aria-live="polite"`

- **Attachments**
  - one file per note, up to 10 MB
  - PDF, PNG, JPEG, TXT, and Markdown
  - MIME sniffing with `filetype`, no trust in the client MIME
  - ULID storage names, path containment checks
  - inline PDF/image preview
  - download and remove
  - note deletion removes the attachment row and file

- **Search**
  - FTS5 across notes, assignments, and courses
  - prefix matching, ranked by `bm25`
  - safe `[[marker]]` snippets rendered as React `<mark>` elements
  - filters for notes / assignments / courses
  - 200 ms debounce
  - global search field in the top bar
  - deleted rows never appear

## API added

| Method | Path | Purpose |
| --- | --- | --- |
| GET/POST | `/api/notes` | list (filters) / create |
| GET/PATCH/DELETE | `/api/notes/{id}` | detail / autosave / soft delete |
| POST | `/api/notes/{id}/attachment` | upload one file |
| GET/DELETE | `/api/notes/{id}/attachment` | metadata / remove |
| GET | `/api/attachments/{id}/blob` | stream (`?inline=1` for preview) |
| GET | `/api/search` | FTS5 search across three kinds |

`PATCH /api/notes/{id}` requires `version`. A stale version returns `409` with
`code: "stale_note"` and the server version/body.

## Verification

```bash
uv run ruff check src tests scripts   # all passed
uv run pyright                         # 0 errors
uv run pytest -q                       # 81 passed, 8 E2E skipped

KIVORA_E2E_URL=http://127.0.0.1:5173 uv run pytest tests/e2e -q
# 8 passed

pnpm --dir web lint
pnpm --dir web typecheck
pnpm --dir web build
# green (194 kB gzip main bundle)

pnpm build
# PyInstaller bundle built

Packaged app + full E2E suite
# 8 passed, zero errors in the packaged log
```

Browser coverage includes:

- create a note, edit the title and body, wait for autosave, reload, verify
  persistence;
- search for a unique body token, open the note from the result;
- open the note from the Home recent-notes list;
- upload a PDF, see the inline preview, remove the attachment.

## Limits and deferrals

> Tracked in [`BACKLOG.md`](BACKLOG.md).

- The plan called for an 800 ms debounce plus a 5 s ceiling. v1 implements the
  800 ms debounce and manual save; a hard ceiling can be added later.
- Offline edits are kept in localStorage and retried on the `online` event.
  A full background sync queue is not built.
- Search returns up to 200 results; cursor pagination is deferred.
- Attachments are not virus-scanned. The 10 MB cap, MIME sniff, allowlist, and
  `Content-Disposition` rules are in place.
- One file per note. **Resolved in Phase 8** (B-030).
- No inline text-file preview; text attachments download. **Resolved in Phase 8**
  (B-031).
- AI summarization shipped in Phase 4; tags shipped in Phase 11. Other note
  metadata remains later backlog work.

## Next: Phase 3

1. PPTX, XLSX, `.ipynb`, `.py`, `.js`, `.ts`, `.sql`, ZIP, Mermaid SVG, static SVG.
2. Structural validators for every format.
3. Create UI format picker for the full set.
4. Artifact previews and download links for Office files.
5. Tests for every format and a packaged-app smoke check.
