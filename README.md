# Kivora

Kivora is a local-first student workspace. It runs as a Windows desktop app with
the same web UI available in a browser on the local machine. Courses hold
assignments and notes, and notes or requests can become real downloadable files.

There is no cloud account, no external database, and no telemetry. Data lives in
one app-data folder, backed by SQLite.

## Status

**Release candidate — Phase 18 complete.** Courses, assignments, checklists, notes with
autosave, FTS5 search, attachments, the home dashboard, Upcoming, and Calendar
are working alongside the full artifact set: DOCX, PDF, PPTX, XLSX, CSV, JSON,
Jupyter notebooks, Python/JS/TS/SQL, ZIP, Mermaid SVG, and static SVG.

An approved work plan can now be produced in one click: the Agent creates each
declared deliverable, documents are completed with validation evidence,
notebooks are executed in the browser sandbox, and the verified files arrive in
a neutral ZIP package with a manifest. The plan is the approval scope, so no
second approval is needed for a file the plan already declared.

The shell now collapses to an icon rail (remembered between visits), segmented
controls are legible in both themes, and the Agent is always on once a provider
is configured. OpenRouter works with a live model list instead of a retired
preset, and the Files library has categories, search, and sorting.

Everything can be exported as JSON, CSV, or a ZIP with files; imports are
validated before writing; local backups can be restored; and the whole workspace
can be reset behind a typed confirmation. AI is optional and off by default:
summaries, assignment breakdowns, and artifact planning use an
OpenAI-compatible provider with deterministic fallbacks, editable quotas, and a
local `AgentRun` audit trail.

Hardening includes CSP/security headers, a CI secret scan, an axe-core WCAG A/AA
gate, a bundle-size budget, and a bundled Unicode PDF font. The Windows CI job
installs, launches, and uninstalls the real installer and emits a checksum
manifest.

The interface uses a restrained semantic theme system, a stable compact shell,
explicit pagination, responsive mobile navigation, and a persistent Agent
workspace. Ask mode answers with selected workspace context; Work mode shows a
plan and uses real built-in tools to search the workspace, update a note,
break down an assignment, or create a validated file. Conversations survive
restart, stream typed events, and can be searched, renamed, archived, retried,
and cancelled. One to five pinned chat models share the existing provider
connection. Notes hold multiple previewable attachments, courses support
persisted manual ordering, and the calendar has a week view with drag and
keyboard rescheduling. See [`docs/PHASE-14.5.md`](docs/PHASE-14.5.md).

The release candidate is ready for automated checks. A manual Windows GUI pass
and code-signing certificates remain before the 0.1.0 tag; see
[`docs/RELEASE.md`](docs/RELEASE.md).

See:

- [`docs/IMPLEMENTATION.md`](docs/IMPLEMENTATION.md) — architecture and build plan
- [`docs/PHASE-0.md`](docs/PHASE-0.md) — foundation and AI connection work
- [`docs/PHASE-1.md`](docs/PHASE-1.md) — courses, assignments, dashboard, calendar
- [`docs/PHASE-2.md`](docs/PHASE-2.md) — notes, autosave, search, attachments
- [`docs/PHASE-3.md`](docs/PHASE-3.md) — Office, notebook, code, ZIP, and SVG formats
- [`docs/PHASE-4.md`](docs/PHASE-4.md) — AI summaries, breakdowns, Creator, quotas, and audit runs
- [`docs/PHASE-5.md`](docs/PHASE-5.md) — export/import, backup/restore, reset, hardening, and accessibility
- [`docs/PHASE-6.md`](docs/PHASE-6.md) — release candidate, installer validation, and remaining release blockers
- [`docs/PHASE-7.md`](docs/PHASE-7.md) — premium UI/UX redesign, themes, pagination, assistant, and screenshot QA
- [`docs/PHASE-8.md`](docs/PHASE-8.md) — multiple attachments, text previews, and manual assignment order
- [`docs/PHASE-9.md`](docs/PHASE-9.md) — calendar week planning, rescheduling, and Activity filters
- [`docs/PHASE-10.md`](docs/PHASE-10.md) — summary history, stale markers, Breakdown deduplication, streamed assistant tasks
- [`docs/PHASE-11.md`](docs/PHASE-11.md) — note tags, server-paged search, substring fallback
- [`docs/PHASE-12.md`](docs/PHASE-12.md) — portable JSON with files and summary history
- [`docs/PHASE-13.md`](docs/PHASE-13.md) — backup retention and automatic safety snapshots
- [`docs/PHASE-14.5.md`](docs/PHASE-14.5.md) — persistent streaming Agent workspace, Ask/Work modes, pinned models
- [`docs/PHASE-15.md`](docs/PHASE-15.md) — assignment agent capability: file ingestion, structured plans, sandboxed execution, vertical slice
- [`docs/PHASE-16.md`](docs/PHASE-16.md) — premium UX and visual redesign: tokens, hierarchy, Activity/Settings/Assistant
- [`docs/PHASE-17.md`](docs/PHASE-17.md) — Assignment Studio: one approval, one-click multi-file packages, plan-scoped runs, review gates
- [`docs/PHASE-18.md`](docs/PHASE-18.md) — visible controls, retractable sidebar, always-on Agent, OpenRouter models, Files categories
- [`docs/agent/execution-sandbox.md`](docs/agent/execution-sandbox.md) — the execution sandbox assessment and decision (D-24)
- [`docs/agent/architecture.md`](docs/agent/architecture.md), [`tool-registry.md`](docs/agent/tool-registry.md), [`benchmark-suite.md`](docs/agent/benchmark-suite.md), [`security-evidence.md`](docs/agent/security-evidence.md), [`requirements-evidence.md`](docs/agent/requirements-evidence.md) — the Phase 15 evidence pack
- [`RELEASE_NOTES.md`](RELEASE_NOTES.md) — what is in 0.1.0 and what is known
- [`docs/RELEASE.md`](docs/RELEASE.md) — the release, Windows QA, signing, and rollback runbook
- [`docs/BACKLOG.md`](docs/BACKLOG.md) — every deferred item, the phase-based work rule, and debugging/upgrade ownership
- [`docs/DECISIONS.md`](docs/DECISIONS.md) — locked decisions
- [`docs/API.md`](docs/API.md), [`docs/ARTIFACTS.md`](docs/ARTIFACTS.md), [`docs/AI.md`](docs/AI.md)
- [`docs/BUILD.md`](docs/BUILD.md) — dev, bundle, and Windows installer

The original planning pack remains in `cogstone-planning-pack/` for product
context. The cloud-specific implementation choices there are superseded by
`docs/IMPLEMENTATION.md`.

## Requirements

- Windows 10/11, macOS, or Linux
- Node.js 22+ (24 LTS recommended), pnpm 10+ for the web build
- [uv](https://docs.astral.sh/uv/) for the Python runtime and CLI install
- Python 3.12 (uv can install it)

Everything runs locally. There is no cloud account, no hosted database, and no
required external service. AI is optional and uses whatever provider the user
configures.

## Install from source (CLI)

```bash
./scripts/install.sh        # macOS / Linux
.\scripts\install.ps1       # Windows PowerShell
```

Then run:

```bash
kivora
```

Kivora asks whether to open the **desktop window** or the **browser**. You can
skip the prompt with:

```bash
kivora --desktop
kivora --web
kivora --headless   # for scripts/diagnostics; no window or browser
```

Other options: `--data-dir <path>`, `--port <port>`, `--host <address>`,
`--no-browser`, `--debug`, `--version`.

Shell completions are built in:

```bash
kivora --completions bash
kivora --completions zsh
kivora --completions fish
kivora --completions powershell
```

The install script builds the web UI, installs the Python package into the uv
tool environment, and exposes the `kivora` command. If the command is not on
your PATH, run `uv tool update-shell`.

A prebuilt Windows installer remains available from the GitHub Actions
artifacts for machines that do not have Python, Node, or pnpm.

## Develop

```bash
pnpm bootstrap    # pnpm install + uv sync + Playwright Chromium
pnpm dev          # FastAPI + Vite + pywebview window
pnpm dev:web      # FastAPI + Vite + browser at http://127.0.0.1:5173
pnpm dev:headless # services only, for CI/smoke tests
uv run kivora     # the installed-style CLI from the source tree
uv run kivora --completions zsh   # print a shell completion script
```

`pnpm dev` is the one command that starts everything. The browser UI and the
desktop window share the same React app and API.

Development data lives in `.kivora-data/` (git-ignored). The packaged app uses
the standard OS folder:

```
Windows: %LOCALAPPDATA%\Kivora\
macOS:   ~/Library/Application Support/Kivora/
Linux:   ~/.local/share/kivora/
```

Contents: `config.json`, `settings.json`, `kivora.db`, `artifacts/`,
`attachments/`, `backups/`, `logs/`. API keys live in the OS credential store
through `keyring`, never in the config or database.

`settings.json` holds Kivora's own limits and is safe to edit by hand:
`chat_per_minute`, `agent_tool_call_limit`, `agent_wall_seconds`, and
`agent_recursion_limit`. It is created with defaults on first run; restart
Kivora to apply edits. Provider settings (base URL, model, key) stay in the
Settings page and the provider's own console.

Use `--data-dir <path>` for portable mode.

## Checks

```bash
pnpm test          # pytest
pnpm lint          # ruff + ESLint
pnpm typecheck     # pyright + tsc
uv run python scripts/secret_scan.py
pnpm --dir web build && uv run python scripts/check_bundle_size.py
KIVORA_E2E_URL=http://127.0.0.1:4317 uv run pytest tests/e2e -q
```

## Build

```bash
pnpm build        # frontend build + PyInstaller bundle
```

The Windows installer is built in GitHub Actions on `windows-latest` with Inno
Setup. See [`docs/BUILD.md`](docs/BUILD.md).

## Project layout

```
src/kivora/     Python backend, artifact engine, AI provider, desktop launcher
web/            React + Vite + Tailwind UI
alembic/        SQLite migrations and FTS5 triggers
tests/          pytest and Playwright
docs/           canonical implementation docs
installer/      Inno Setup script
```
