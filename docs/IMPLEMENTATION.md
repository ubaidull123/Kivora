# Kivora — Implementation

This document supersedes the cloud-specific parts of
`cogstone-planning-pack/planning/`. The product vision is unchanged: a calm,
student-first workspace. The delivery model is now local-first.

## 1. What Kivora is

Kivora is a Windows desktop application with the same web UI available in a
local browser. A student can:

- organize courses, assignments, and notes;
- see what is due next;
- turn a note or a request into a real downloadable file;
- optionally connect an OpenAI-compatible AI provider.

There is no cloud account, no server to operate, and no telemetry. Data lives in
one folder on the device.

## 2. Stack

| Layer | Choice | Notes |
| --- | --- | --- |
| Desktop shell | **pywebview 6** | Windows WebView2; macOS WebKit |
| Backend | **Python 3.12 + FastAPI + Uvicorn** | Local HTTP on `127.0.0.1` |
| AI | **LangChain Core + `langchain-openai`** | Any OpenAI-compatible endpoint |
| Database | **SQLite + SQLAlchemy 2 + Alembic** | Single file, WAL mode |
| Search | **SQLite FTS5** | Notes, assignments, courses |
| Frontend | **React 19 + Vite + TypeScript + Tailwind 4** | Same UI in desktop and browser |
| Data fetching | **TanStack Query** | IPC is plain local HTTP |
| Documents | `python-docx`, `python-pptx`, `openpyxl`, `reportlab`, `pypdf`, `nbformat` | Real files, structural validation |
| Secrets | `keyring` | Windows Credential Manager / macOS Keychain |
| Packaging | **PyInstaller + Inno Setup** | Per-user NSIS-style installer |
| Tests | pytest + Playwright + axe-core (planned) | Browser and API |
| CI | GitHub Actions | Linux checks, Windows installer |

Node is development-only. Production does not require Node or a Python install.

## 3. Architecture

```
┌─────────────────────────────────────────────────────────────┐
│ pywebview window                 browser (optional)         │
│        │                                  │                 │
│        └──────────── HTTP 127.0.0.1 ──────┘                 │
│                           │                                 │
│                    FastAPI (Python)                         │
│      ┌────────────────────┼─────────────────────┐           │
│      │                    │                     │           │
│  SQLite + FTS5     artifact engine        LangChain        │
│  SQLAlchemy        (docx/pdf/...)         (optional AI)     │
│      │                    │                     │           │
│      └──────────── local data folder ──────────┘           │
│         config.json, kivora.db, artifacts/,                 │
│         attachments/, backups/, logs/                       │
└─────────────────────────────────────────────────────────────┘
```

No queue, no Redis, no Postgres, no worker process. Document generation is fast
enough to run inline; if a future format becomes slow, it can be moved to a
background task without changing the API.

### Request path

`session-free local request → Pydantic validation → service → SQLAlchemy → response`

The app binds to `127.0.0.1` only. There is no login because there is one local
user. The security boundary is the OS user account.

### Artifact path

`request → deterministic planner (or AI plan) → adapter → validator → atomic write → Artifact row → download`

The LLM never writes binary bytes. It returns a validated `Plan`; Python
libraries render the file. A file is only marked `ready` after its structure is
validated.

## 4. Repository layout

```
Kivora/
├── src/kivora/
│   ├── __main__.py              # desktop / --web / --headless launcher
│   ├── desktop.py               # pywebview window
│   ├── api/                     # FastAPI app + routes
│   ├── core/                    # paths, config, DB, logging, secrets
│   ├── models/                  # SQLAlchemy models
│   ├── schemas.py               # Pydantic request/response schemas
│   ├── services/                # artifacts, agents, settings, diagnostics
│   ├── ai/                      # LangChain provider, structured output, redaction
│   └── artifacts/               # plan types, registry, orchestrator, adapters
├── web/                         # React + Vite frontend
├── alembic/                     # migrations + FTS5 triggers
├── tests/                       # pytest + Playwright E2E
├── scripts/dev.py               # one-command dev launcher
├── installer/kivora.iss         # Inno Setup
├── kivora.spec                  # PyInstaller
├── .github/workflows/ci.yml
├── pyproject.toml
├── package.json
└── docs/
```

## 5. Data folder

`platformdirs.user_data_dir("Kivora")`:

```
Windows: %LOCALAPPDATA%\Kivora\
macOS:   ~/Library/Application Support/Kivora/
Linux:   ~/.local/share/kivora/
```

Contents:

```
config.json      profile, theme, locale, AI provider/model (no secret)
kivora.db        SQLite + FTS5
artifacts/       generated files, named by ULID
attachments/     note attachments (Phase 2)
backups/         validated local backup archives
logs/            rotating local logs
```

Development uses `.kivora-data/` in the repo by default. The packaged app uses
the OS folder. `--data-dir` switches to portable mode.

## 6. Data model

Core tables: `profiles`, `courses`, `assignments`, `checklist_items`, `notes`,
`attachments`, `artifacts`, `agent_runs`, `capability_runs`, `app_settings`,
`chat_conversations`, `chat_messages`, `chat_runs`.

Key rules:

- IDs are ULIDs, generated in application code.
- Timestamps are stored as UTC and returned timezone-aware.
- Soft delete uses `deleted_at`.
- Notes use a `version` integer for optimistic concurrency.
- Artifacts store a relative path; user filenames never become paths.
- FTS5 virtual tables are maintained by SQLite triggers.

The full schema is in `src/kivora/models/entities.py`; migrations are in
`alembic/versions/`.

## 7. API surface

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | DB, data folder, keyring status |
| GET | `/api/config` | profile + AI settings (no secret) |
| PUT | `/api/config` | update profile / AI settings |
| PUT | `/api/config/ai-key` | store a key in the OS credential store |
| DELETE | `/api/config/ai-key` | remove the key |
| GET | `/api/ai/providers` | provider presets |
| POST | `/api/ai/test` | LangChain connection test |
| POST | `/api/agents/summarize` | note → 3-bullet summary with source version/history |
| POST | `/api/agents/breakdown` | assignment → 3–7 checklist steps |
| POST | `/api/agents/create` | prompt/source → AI plan → validated artifact |
| POST | `/api/agents/tasks` | start streamed legacy task |
| GET | `/api/agents/tasks/{id}/events` | SSE progress and final result |
| POST | `/api/agents/tasks/{id}/cancel` | server-side task cancellation |
| GET/POST | `/api/agent/conversations` | list/search or create Agent conversations |
| GET/PATCH/DELETE | `/api/agent/conversations/{id}` | detail / rename/archive / soft delete |
| POST | `/api/agent/conversations/{id}/messages` | start Ask/Work reply |
| POST | `/api/agent/conversations/{id}/messages/{messageId}/retry` | retry a saved reply |
| GET | `/api/agent/runs/{id}` | run state and receipts |
| GET | `/api/agent/runs/{id}/events` | typed SSE with sequence replay |
| POST | `/api/agent/runs/{id}/cancel` | request cancellation |
| GET | `/api/agent/capabilities` | built-in Agent tools and permissions |
| GET/POST | `/api/courses` | list / create courses |
| GET/PATCH/DELETE | `/api/courses/{id}` | detail / update / soft delete |
| GET/POST | `/api/assignments` | list / create assignments |
| GET/PATCH/DELETE | `/api/assignments/{id}` | detail / update / soft delete |
| PATCH | `/api/assignments/{id}/status` | todo / doing / done |
| POST | `/api/assignments/{id}/checklist` | add a checklist item |
| PATCH/DELETE | `/api/assignments/{id}/checklist/{itemId}` | toggle/edit/delete |
| GET | `/api/dashboard` | today, next days, recent notes, counts |
| GET | `/api/upcoming` | day-grouped deadlines |
| GET | `/api/calendar` | month view |
| GET/POST | `/api/notes` | list / create notes |
| GET/PATCH/DELETE | `/api/notes/{id}` | detail / autosave / delete |
| POST/GET/DELETE | `/api/notes/{id}/attachment` | upload / first metadata / delete all (compatibility) |
| GET | `/api/notes/{id}/attachments` | list every attachment |
| DELETE | `/api/attachments/{id}` | remove one attachment |
| GET | `/api/attachments/{id}/blob` | stream attachment |
| GET | `/api/search` | FTS5 across notes, assignments, courses; paged with substring fallback |
| GET | `/api/artifacts/formats` | supported formats |
| GET | `/api/artifacts` | list artifacts |
| POST | `/api/artifacts` | generate + validate + store |
| GET | `/api/artifacts/{id}` | metadata |
| GET | `/api/artifacts/{id}/download` | download (`?inline=1` for preview) |
| DELETE | `/api/artifacts/{id}` | soft-delete an artifact and its file |
| GET | `/api/audit` | agent-run history + recent artifacts |
| GET | `/api/data/summary` | counts + backup list |
| GET | `/api/data/export/{json,csv,zip}` | export workspace data |
| POST | `/api/data/import` | validate and import JSON/CSV |
| GET/POST | `/api/data/backups` | list / create local backups |
| GET | `/api/data/backups/{name}` | download a backup |
| POST | `/api/data/restore` | restore a validated backup |
| POST | `/api/data/reset` | typed full reset |
| GET | `/api/diagnostics` | sizes and disk space |
| POST | `/api/diagnostics/open-data-dir` | open the folder in the OS |

Phase 2 adds notes, attachments, and search. Phase 4 adds the three agents above.

## 8. AI

Settings are dynamic:

- Presets: OpenAI, OpenRouter, Groq, Together, Ollama, LM Studio, Custom.
- Base URL + model + key are user-editable.
- The key is stored through `keyring`, never in `config.json` or SQLite.
- AI is off by default.
- `POST /api/ai/test` calls LangChain `ChatOpenAI` with a short prompt.

Redaction replaces emails, common API-key shapes, and long digit runs before a
prompt is sent or hashed. The connection test and the three Phase 4 agents share
the same provider settings.

### Agents

- **Summarizer** returns exactly three bullets and stores them on
  `notes.summary` with `notes.summary_version`; content versions are unchanged.
  Successful summaries also append to `note_summaries` (latest 20 retained).
- **Breakdown** returns 3–7 steps and appends only steps that are not already
  present in the assignment checklist (case/whitespace normalized).
- **Creator** returns a structured `Plan` for the requested format, then runs
  the same adapter/validator/write pipeline as the deterministic planner.
- **Agent chat** persists conversations/messages/runs. Ask mode streams a
  read-only answer with explicitly selected workspace context. Work mode asks
  the model for a one-action plan, executes one built-in tool (search, artifact,
  note summary, or assignment breakdown), and then streams a truthful summary.
  The same provider/key is shared by one to five pinned chat models.

`src/kivora/services/chat_runs.py` runs each chat in a local worker and stores
typed events for replay. Only one run may be active per conversation. At startup,
`ChatService.recover_interrupted_runs()` marks abandoned runs and partial
messages as interrupted. Chat tokens are included in the shared daily cap.
The API hides credentials and stores tool summaries/receipts, not raw provider
traces or hidden reasoning. External MCP/plugin installation remains deferred
(B-073).

`src/kivora/ai/structured.py` first tries LangChain structured output, then a
JSON-only prompt containing the Pydantic schema. This keeps OpenAI-compatible
providers that do not implement tool calling usable. The Creator is allowed up to
8,192 completion tokens for reasoning models; other agents use the configured
maximum. Per-minute/daily quotas and the shared daily token cap are editable in
Settings.

Prompts wrap user content in `<note>`, `<assignment>`, `<request>`, and
`<source>` delimiters and pin a system instruction that the content is data, not
instructions. Each call records an `AgentRun` with a redacted prompt hash, model,
tokens, duration, and outcome. Raw prompts are not stored or logged.

Quotas are hardcoded per local workspace: 5 summaries/minute, 3 breakdowns/minute,
2 Creates/minute and 20 Creates/day, with a shared 100,000-token daily cap.
Limits return `429` with `Retry-After`. Summarizer/Breakdown provider failures do
not mutate data; Creator failures use the deterministic planner.

See [`PHASE-4.md`](PHASE-4.md) and [`AI.md`](AI.md) for the full behavior.

## 9. Security

- Bind to `127.0.0.1`; no LAN exposure.
- No `nodeIntegration`/Electron surface; the desktop shell is pywebview.
- All request bodies are Pydantic-validated.
- SQL access is parameterized through SQLAlchemy.
- Artifact downloads resolve inside the artifacts folder; path traversal is
  rejected.
- Stored filenames are ULIDs; user titles are metadata only.
- HTML artifacts are sanitized with Bleach.
- Secrets live in the OS credential store.
- AI keys and raw prompts are never logged; `AgentRun` stores only a hash.
- Agent prompts treat note/assignment/source content as data, with redaction and
  structured output as defense in depth.
- Responses carry CSP, `nosniff`, `SAMEORIGIN`, `no-referrer`, and permissions
  headers.
- `scripts/secret_scan.py` scans tracked files in CI; the browser suite runs an
  axe-core WCAG A/AA gate; the main bundle has a 250 kB gzipped budget.

## 10. Install and commands

For a local install, the user runs:

```bash
./scripts/install.sh        # macOS / Linux
.\scripts\install.ps1       # Windows PowerShell
kivora
```

`kivora` asks whether to open the desktop window or the browser. Flags:
`--desktop`, `--web`, `--headless`, `--data-dir`, `--port`, `--host`,
`--no-browser`, `--debug`, `--version`.

The install script builds the UI and runs `uv tool install . --force`. The
wheel includes the migrations (`kivora/alembic`) and the built UI
(`kivora/web`), so the installed command is self-contained.

Development commands:

```bash
pnpm bootstrap      # pnpm install + uv sync + Playwright Chromium
pnpm dev            # FastAPI + Vite + pywebview window
pnpm dev:web        # FastAPI + Vite + browser
pnpm dev:headless   # services only (CI)
pnpm test           # pytest
pnpm lint           # ruff + ESLint
pnpm typecheck      # pyright + tsc
pnpm build          # frontend + PyInstaller bundle
```

`pnpm dev` is the one command that starts the whole product. The desktop window
and browser use the same Vite server.

## 11. Windows release

1. GitHub Actions `windows-latest` runs `uv sync`, frontend build, PyInstaller,
   and Inno Setup.
2. The installer is uploaded as `kivora-windows-installer`.
3. The packaged app is smoke-tested headlessly: health, create a DOCX, validate,
   and serve the UI.
4. A real Windows 10/11 machine is still required for the final GUI and
   SmartScreen check.

The installer is per-user (`%LOCALAPPDATA%\Programs\Kivora`) and does not need
admin rights. User data is kept in `%LOCALAPPDATA%\Kivora`.

## 12. Build phases

| Phase | Scope | Status |
| --- | --- | --- |
| 0 | Shell, DB, one-command dev, DOCX/PDF/MD/HTML/CSV/JSON, AI settings | **Done** |
| 1 | Courses, assignments, checklist, home/upcoming/calendar | **Done** |
| 2 | Notes, autosave, FTS5 search UI, attachments | **Done** |
| 3 | PPTX, XLSX, `.ipynb`, code, ZIP, Mermaid/SVG | **Done** |
| 4 | LangChain summarizer, breakdown, creator planning, quotas, audit runs | **Done** |
| 5 | Export/import, backup/restore, reset, hardening, a11y, audit viewer | **Done** |
| 6 | Installer smoke/checksums, signing hooks, completions, release runbook | **Release candidate** |
| 7 | Semantic themes, shell redesign, pagination, AI assistant workspace, responsive QA | **Done** |
| 8 | Multiple attachments, text previews, course-scoped manual assignment order | **Done** |
| 9 | Calendar week view, drag/keyboard rescheduling, Activity filters | **Done** |
| 10 | Summary history/stale markers, Breakdown dedupe, streamed assistant cancellation | **Done** |
| 11 | Note tags, paged search, substring fallback | **Done** |
| 12 | Portable JSON files and summary history | **Done** |
| 13 | Backup retention and automatic safety snapshots | **Done** |
| 14.5 | Agent workspace refinement | **Done** |
| 15 | Assignment agent capability: ingestion, structured plans, sandbox execution, vertical slice | **Done** |
| 16 | Premium UX and visual redesign | **Done** |
| 17 | Assignment Studio: one approval, one-click multi-file packages, evidence and review gates | **Done** |
| 18 | Retractable shell, visible controls, always-on Agent, OpenRouter model discovery, Files categories | **Done** |

Every deferred item is tracked in [`BACKLOG.md`](BACKLOG.md). A phase is not
closed until its limits are represented there.

All debugging and feature upgrades are phase-scoped: they get a backlog ID,
are implemented in the owning phase, and must pass that phase’s tests plus the
current full gate. Completed-phase fixes are committed as
`Fix Phase N: ...`; upgrades are committed as `Phase N: ...`.

## 13. Non-goals for v1

- Cloud sync or shared workspaces.
- Mobile apps.
- Real-time collaboration.
- Executing generated code or notebook cells.
- LMS integrations.
- A public plugin marketplace.
- A general-purpose chatbot.
