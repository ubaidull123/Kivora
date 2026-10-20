# Phase 0 — Foundation

Status: **complete** (2026-10-20).

## What shipped

- Python package, FastAPI app, and CLI entry point.
- One app-data folder with `config.json`, SQLite, artifacts, logs.
- Alembic migrations for the core schema plus FTS5 tables and triggers.
- Real artifact generation and validation for:
  - Markdown
  - HTML
  - JSON
  - CSV
  - DOCX
  - PDF
- Artifact download with path-traversal protection.
- React + Vite + Tailwind UI:
  - Home / create flow
  - Artifacts list
  - Settings (profile, AI provider, key, diagnostics)
- Dynamic AI provider settings and LangChain connection test.
- Secrets stored through `keyring`.
- pywebview desktop window plus browser mode.
- One-command development: `pnpm dev`.
- PyInstaller bundle (macOS verified) and Inno Setup script.
- GitHub Actions: Python checks, web checks, browser tests, Windows installer.

## Verification evidence

```bash
uv run pytest -q
# 24 passed, 2 skipped (E2E skipped without KIVORA_E2E_URL)

KIVORA_E2E_URL=http://127.0.0.1:5173 uv run pytest tests/e2e -q
# 2 passed

uv run ruff check src tests scripts
# All checks passed!

uv run pyright
# 0 errors

pnpm --dir web lint
pnpm --dir web typecheck
pnpm --dir web build
# built successfully

uv run pyinstaller kivora.spec --noconfirm
# bundle built

dist/Kivora/Kivora --headless --data-dir .packaged-data3 --port 4320
# /api/health -> 200
# / -> 200 text/html
# POST /api/artifacts (PDF) -> 201, validation.ok = true
```

The packaged macOS app was also launched through `open dist/Kivora.app`; the
local API responded on `127.0.0.1:4317`, and the app quit cleanly.

## Known gaps

- PPTX, XLSX, `.ipynb`, code, ZIP, Mermaid, and SVG adapters are not built yet.
- Courses, assignments, notes, search, attachments, and calendar are not built
  yet.
- The creator/summarizer/breakdown agents are not wired; only connection testing
  exists.
- No backup/restore, export/import, or app reset yet.
- No axe-core accessibility test yet.
- The Windows installer has not been built on this Mac; it is built in CI.
- The installer is unsigned, so Windows SmartScreen will warn.
- PDF generation uses Helvetica; a bundled Unicode font is needed for non-Latin
  notes.

## Next: Phase 1

1. Migration for the Phase 1 schema is already present (`courses`,
   `assignments`, `checklist_items`).
2. Add repositories and API routes:
   - `/api/courses` CRUD
   - `/api/assignments` CRUD + checklist
   - `/api/upcoming`
   - `/api/dashboard`
3. Add UI routes:
   - `/courses`, `/courses/[id]`
   - `/assignments`, `/assignments/[id]`
   - `/upcoming`, `/calendar`
4. Make the home screen show real deadlines and recent work.
5. Add domain tests and a Playwright vertical-slice test:
   sign up is not needed; create a course → assignment → see it on home.
