# Kivora — Decisions

These decisions supersede the cloud-specific entries in
`cogstone-planning-pack/planning/09_DECISIONS_AND_ASSUMPTIONS.md`. The product
name in that pack was "Cogstone"; the product is now **Kivora**.

| ID | Decision | Choice | Why | Replaced |
| --- | --- | --- | --- | --- |
| D-01 | Product name | **Kivora** | Matches the workspace and the owner's choice. | Cogstone |
| D-02 | Delivery model | **Local-first Windows desktop app + browser UI** | Privacy, offline use, zero hosting. | Cloud SaaS |
| D-03 | Desktop shell | **pywebview** | One Python runtime, small installer, browser mode is free. | Electron |
| D-04 | Backend | **Python 3.12 + FastAPI** | LangChain and document libraries are Python-first. | Next.js route handlers |
| D-05 | Database | **SQLite + SQLAlchemy 2 + Alembic** | One file, zero setup, FTS5 built in. | Postgres + Prisma |
| D-06 | AI framework | **LangChain Core + `langchain-openai`** | Provider abstraction and structured output. | Raw provider SDK |
| D-07 | AI configuration | **Dynamic OpenAI-compatible endpoint** | The user supplies base URL, key, and model. | Env-only provider |
| D-08 | Local identity | **Single local user** | No login, no sessions, no tenant model. | Email/password auth |
| D-09 | Storage | **One app-data folder** | OpenCode-style simplicity: one folder, one DB, one config. | Local files + S3 |
| D-10 | UI surfaces | **Desktop window + `127.0.0.1` browser** | Same React bundle; no separate web app. | Desktop only |
| D-11 | Packaging | **PyInstaller + Inno Setup** | Per-user installer, no Python/Node required. | electron-builder |
| D-12 | Windows QA | **GitHub Actions `windows-latest`** | Builds and smoke-tests the installer without a Windows dev machine. | Manual only |
| D-13 | Background work | **Inline generation; no queue** | Real files take 1–3 seconds. | Redis + BullMQ |
| D-14 | Supported formats | **MD, HTML, PDF, DOCX, CSV, JSON now; PPTX, XLSX, `.ipynb`, code, ZIP, SVG later** | Ship the highest-value files first. | 15–18 formats in six days |
| D-15 | Generated code | **Generate and validate; never execute** | Safe by construction. | Notebook execution |
| D-16 | Cloud services | **None required** | Works offline; optional AI is the only network call. | Vercel/Fly/Neon/R2 |
| D-17 | Secrets | **OS credential store via `keyring`** | DPAPI on Windows; Keychain on macOS. | Encrypted env vars |
| D-18 | Search | **SQLite FTS5** | No extra service; good enough for a personal workspace. | Postgres `tsvector` |
| D-19 | Dev data | **`.kivora-data/` in the repo** | Keeps test data out of the real profile. | AppData for dev |
| D-20 | Distribution | **Unsigned installer in v1** | Code signing can be added later; SmartScreen warning is documented. | Signed installer |
| D-21 | Backups | **Manual local ZIP snapshots; whole-workspace restore** | Simple, inspectable, and portable; no background scheduler in v1. | Scheduled cloud backup |
| D-22 | Import semantics | **All-or-nothing validation** | A bad row must never leave a half-imported workspace. | Best-effort row import |
| D-23 | App security headers | **Strict CSP with a Swagger-only inline exception** | Keeps the local app strict without breaking API docs. | No CSP |
| D-24 | Generated code execution | **Constrained execution in a real sandbox (WASM-primary); never in-process; execution disabled with an explanation where isolation cannot be guaranteed** | The Phase 15 vertical slice needs real executed outputs; in-process execution stays forbidden, and an ordinary subprocess, venv, or separate working directory is not treated as isolation. | D-15 "generate and validate; never execute" |
| D-25 | Attachment targets | **Attachments gain a target field (`note` default, `course`, `assignment`)** so assignment PDFs and datasets can be imported as first-class files | The Phase 15 slice imports assignment PDFs and datasets; note-only attachments cannot express that. | Notes-only attachments |
| D-26 | Structured plan extraction | **Rubric/plan extraction requires AI; manual plan creation and editing always available** | Extraction is model work with no honest deterministic equivalent; when AI is off, Kivora says so instead of faking a plan. | Deterministic fallback for plans |
| D-27 | User limits file | **`settings.json` in the data folder holds Kivora's own limits (chat rate, agent budgets) with clamped safe ranges; provider settings are not duplicated** | One simple, documented file for the limits Kivora enforces itself; provider-side knobs already live in the provider console and the Settings page. | Hardcoded limits |
| D-28 | Local API guard and sandbox boundary | **The API answers only loopback Hosts and refuses cross-site state changes; the WASM sandbox worker carries its own CSP with `connect-src 'none'`, and the main page policy never allows eval** | The app has no accounts, so its safety rests on being unreachable from other origins and on the sandbox having no network at all; a worker-scoped policy enforces that where the code actually runs. | Cookie-less trust in the loopback URL |

## Assumptions to validate

| ID | Assumption | Confidence | Validation |
| --- | --- | --- | --- |
| A-01 | The target machine is Windows 10/11 x64 with WebView2. | High | Installer run on a real Windows machine. |
| A-02 | PyInstaller can bundle LangChain, document libraries, and pywebview. | High | Phase 0 macOS bundle succeeded; Windows CI will confirm. |
| A-03 | OpenAI-compatible endpoints cover the owner's AI use cases. | High | Settings + connection test; add native adapters later if needed. |
| A-04 | `python-docx`, `python-pptx`, `openpyxl`, `reportlab`, `pypdf`, `nbformat` are sufficient for v1. | High | Structural tests per format. |
| A-05 | SQLite FTS5 handles a personal workspace (tens of thousands of rows). | High | Seed test in Phase 2. |
| A-06 | A single local user does not need authentication. | High | Owner confirmed. |
| A-07 | Inline generation is fast enough without a queue. | High | DOCX/PDF generation measured in Phase 0. |
