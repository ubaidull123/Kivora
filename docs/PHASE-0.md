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
# 36 passed, 5 skipped (E2E skipped without KIVORA_E2E_URL)

KIVORA_E2E_URL=http://127.0.0.1:5173 uv run pytest tests/e2e -q
# 5 passed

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

# Packaged bundle + local OpenAI-compatible server
# POST /api/ai/test -> {ok: true, latency_ms: 424, model: "mock-model"}
# No Keychain access needed for a keyless custom provider
```

## AI connection hardening

The first Settings implementation had three concrete problems:

1. An out-of-range temperature caused an unhandled Pydantic `ValidationError`
   in `ConfigStore.update()`, producing a plain 500.
2. The test endpoint required AI to be enabled, so **Test connection** failed
   with "Enable AI" even when the user only wanted to test a key.
3. A stored OpenRouter key was being used with the OpenAI provider, producing
   a confusing 401.

Fixes:

- Invalid configuration now returns `422` with
  `detail.code = "invalid_config"` and field-level messages.
- The UI clamps temperature (0–2) and max tokens (1–128000) before saving.
- The test endpoint accepts the current form values, works before saving, and
  does not require the AI switch.
- The key prefix is recorded as a non-secret `key_hint`. If it does not match
  the selected provider, Settings shows a "Use OpenRouter" / "Use Groq" action,
  and the test response includes `suggested_provider`.
- Local/custom providers do not read the OS credential store when no key is
  provided, removing a long Keychain delay on macOS.
- Unexpected exceptions are logged and returned as JSON `500` with
  `detail.code = "internal_error"`.
- Secret-store failures return `400` with `detail.code = "secret_store_failed"`.

Verified against:

- the local mock OpenAI server (`scripts/mock_openai_server.py`);
- the real OpenRouter endpoint using `minimax/minimax-m3.1-flash:free`
  (`ok: true`, ~2.7 s);
- the PyInstaller bundle (`ok: true`, ~0.42 s, no Keychain warning).

The packaged macOS app was also launched through `open dist/Kivora.app`; the
local API responded on `127.0.0.1:4317`, and the app quit cleanly.

## Known gaps

> Tracked in [`BACKLOG.md`](BACKLOG.md).

- PPTX, XLSX, `.ipynb`, code, ZIP, Mermaid, and SVG adapters are not built yet.
- Courses, assignments, notes, search, attachments, and calendar are not built
  yet.
- The creator/summarizer/breakdown agents are not wired; only connection testing
  exists.
- On macOS, an unsigned packaged app may be denied Keychain access when reading
  a saved key. Windows Credential Manager is the target; signing the macOS app
  would resolve this locally.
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
