# Kivora — Deferred Work and Backlog

This is the single place for work that was intentionally deferred. Every phase
closes with a **Limits** section; every item from those sections is copied here
with an ID. When an item is resolved, mark it **Done** and add the commit hash.

## Phase records

| Phase | What shipped | Limits recorded in |
| --- | --- | --- |
| 0 | Foundation, local DB, six formats, AI settings, desktop shell | [`PHASE-0.md`](PHASE-0.md) §Known gaps |
| 1 | Courses, assignments, checklist, dashboard, upcoming, calendar | [`PHASE-1.md`](PHASE-1.md) §Decisions and limits |
| 2 | Notes, autosave, FTS5 search, attachments | [`PHASE-2.md`](PHASE-2.md) §Limits and deferrals |
| 3 | PPTX, XLSX, `.ipynb`, code, ZIP, Mermaid/SVG | [`PHASE-3.md`](PHASE-3.md) §Limits |
| 4 | LangChain Summarizer, Breakdown, Creator, quotas, audit runs (commit `4032990`) | [`PHASE-4.md`](PHASE-4.md) §Limits |
| 5 | Export/import, backup/restore, reset, hardening, a11y, audit viewer (commit `f9902a3`) | [`PHASE-5.md`](PHASE-5.md) §Limits |
| 6 | Release candidate: installer smoke/checksums, signing hooks, completions, release runbook (code `daa9444`) | [`PHASE-6.md`](PHASE-6.md) §Remaining release blockers |
| 7 | Premium UI/UX redesign, themes, pagination, assistant workspace, responsive QA (commit `018af78`) | [`PHASE-7.md`](PHASE-7.md) §Limits |
| 8 | Multiple attachments, text previews, course-scoped manual assignment order (commit `bebd113`) | [`PHASE-8.md`](PHASE-8.md) §Limits |
| 9 | Calendar week view with rescheduling and Activity filters (commit `8cd617a`) | [`PHASE-9.md`](PHASE-9.md) §Limits |
| 10 | Summary history/stale markers, Breakdown dedupe, streamed assistant tasks (commit `40823b7`) | [`PHASE-10.md`](PHASE-10.md) §Limits |
| 11 | Note tags, server-paged search, and substring fallback (commit `c77d10d`) | [`PHASE-11.md`](PHASE-11.md) §Limits |
| 12 | Portable JSON with attachment/artifact binaries and summary history (commit `5d405eb`) | [`PHASE-12.md`](PHASE-12.md) §Limits |
| 13 | Backup retention, automatic startup safety snapshots, and delete (commit `2a9d94c`) | [`PHASE-13.md`](PHASE-13.md) §Limits |
| 14.5 | Persistent streaming Agent workspace, Ask/Work modes, and pinned chat models | [`PHASE-14.5.md`](PHASE-14.5.md) §Limits |
| 15 | Assignment agent capability: ingestion, structured plans, sandboxed execution, vertical slice | [`PHASE-15.md`](PHASE-15.md) §Limits |
| 16 | Premium UX and visual redesign: tokens, flat hierarchy, Activity/Settings/Assistant, QA screenshots (commit `dac44da`) | [`PHASE-16.md`](PHASE-16.md) §Limits |
| 17 | Assignment Studio: one approval, one click, multi-file submission packages, plan-scoped runs, evidence and review gates, neutral ZIP manifest (commit `96c05f2`) | [`PHASE-17.md`](PHASE-17.md) §Limits and decisions |
| 18 | Retractable sidebar, visible segmented controls, always-on Agent, OpenRouter live models, generous limits, Files categories/search/sort (commit `879bc95`) | [`PHASE-18.md`](PHASE-18.md) §Limits and decisions |

## Phase-based work rule

All debugging, fixes, and feature upgrades are **phase-scoped**. Nothing is
implemented as an ad-hoc change with no phase and no backlog entry.

### Phase ownership

| Phase | Status | Backlog range | Scope |
| --- | --- | --- | --- |
| 0 | Done | B-001 source | Foundation, local DB, first six formats, AI settings, desktop shell |
| 1 | Done | B-036–B-039 source | Courses, assignments, checklist, dashboard, upcoming, calendar |
| 2 | Done | B-028–B-035 source | Notes, autosave, search, attachments |
| 3 | Done | B-021–B-027 source | Office, notebook, code, ZIP, SVG, Mermaid |
| 4 | Done | B-001–B-010 | LangChain agents, quotas, audit runs, redaction |
| 5 | Done | B-011–B-021, B-027, B-035–B-036, B-046, B-051 | Export/import, backup/restore, hardening, a11y, academic polish |
| 6 | Release candidate | B-040–B-045 | Windows QA, signing, installer, release runbook |
| 7 | Done | B-057 | Premium UI/UX redesign |
| 8 | Done | B-030, B-031, B-037 | Multiple attachments, text previews, assignment ordering |
| 9 | Done | B-039, B-056 | Calendar week planning and audit filters |
| 10 | Done | B-047, B-050, B-058 | AI summary history, dedupe, and streaming |
| 11 | Done | B-032, B-033, B-034 | Note tags, search pagination, fuzzy fallback |
| 12 | Done | B-055, B-063 | Portable JSON and summary history |
| 13 | Done | B-052 | Backup retention and safety |
| 14.5 | Done | B-069–B-072, B-079 | Agent workspace refinement |
| 15 | Done | B-080–B-092, B-094–B-097 | Assignment agent capability |
| 16 | Done | B-098 | Premium UX and visual redesign |

### Debugging on a completed phase

1. Open a `FIX-PN-NN` entry in this file (or reuse the relevant `B-NNN`).
2. Reproduce with a failing test **before** changing behavior.
3. Fix the smallest cause; do not mix in unrelated phase work.
4. Re-run that phase's tests **and** the current phase's full gate.
5. Commit as `Fix Phase N: <summary>` and update the backlog/phase doc.
6. If the bug changes a known limitation, update the phase's **Limits** section
   and this file in the same commit.

### Feature upgrades

1. Add a `B-NNN` entry first, with a target phase and priority.
2. Implement it only in that phase's work window.
3. If an upgrade requires changing a locked decision, record it in
   [`DECISIONS.md`](DECISIONS.md) before coding.
4. New scope is never added silently to a phase; the phase plan and backlog are
   updated together.

### Phase exit criteria

A phase is complete only when:

- its automated tests pass;
- the packaged-app E2E suite passes;
- GitHub Actions is green;
- the phase document and this backlog are updated;
- no new non-goal has crept into the product.

## Rules

1. **Every phase must update this file.** A phase is not closed until its
   limits are represented here.
2. New deferred work gets the next `B-NNN` ID. Do not reuse IDs.
3. When work is done: set `Status` to **Done**, add the commit, and leave the
   row in place (the history is useful).
4. Items marked **Non-goal** are not planned work. Do not start them without an
   explicit product decision recorded in [`DECISIONS.md`](DECISIONS.md).
5. Priorities: **P0** = required for the next release, **P1** = next minor,
   **P2** = later polish, **P3** = maintenance.

## Work by phase

### Phase 4 — AI layer (complete)

| ID | Area | Item | Why deferred | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-001 | AI | Wire the Summarizer agent: 3 bullets stored on the note | Phase 4 | Phase 4 | P0 | Done — `4032990` |
| B-002 | AI | Wire the Breakdown agent: 3–7 checklist items from a brief | Phase 4 | Phase 4 | P0 | Done — `4032990` |
| B-003 | AI | Wire the Creator agent: prompt + source → structured plan → generator | Phase 4 | Phase 4 | P0 | Done — `4032990` |
| B-004 | AI | Per-user quotas and daily request/token caps | Phase 4 | Phase 4 | P0 | Done — `4032990` |
| B-005 | AI | Persist `AgentRun` records (prompt hash, model, tokens, duration, outcome) | Phase 4 | Phase 4 | P0 | Done — `4032990` |
| B-006 | AI | Redaction tests for prompts and provider errors | Phase 4 | Phase 4 | P0 | Done — `4032990` |
| B-007 | AI | Prompt-injection tests across note/assignment sources | Phase 4 | Phase 4 | P0 | Done — `4032990` |
| B-008 | AI | Deterministic fallback when the provider is off, down, or malformed | Phase 4 | Phase 4 | P0 | Done — `4032990` |
| B-009 | AI | Richer ZIP contents produced by the Creator (multi-file plans) | Phase 4 | Phase 4 | P1 | Done — `4032990` |
| B-010 | AI | Native Anthropic/Gemini adapters (currently OpenAI-compatible only) | Not needed for v1 | Later | P2 | Open |

### AI follow-ups

| ID | Area | Item | Why deferred | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-046 | AI | Editable quota settings (per-minute, daily request, daily token cap) | Phase 4 uses safe hardcoded defaults | Phase 5 | P1 | Done — `f9902a3` |
| B-047 | AI | Summary history and a stale-summary marker after note edits | The current summary is a single saved field | Phase 10 | P2 | Done — `40823b7` |
| B-048 | AI | Background queue for long Creator/provider calls | Inline calls are acceptable for local files | Later | P2 | Open |
| B-049 | AI | AI-generated Mermaid source rendered locally | The browser renderer remains the safest path | Later | P2 | Open |
| B-050 | AI | De-duplicate checklist steps when Breakdown is run repeatedly | Appending is predictable for v1 | Phase 10 | P2 | Done — `40823b7` |
| B-051 | AI | Adversarial prompt-injection evaluation suite | Current tests cover note, assignment, and Creator sources | Phase 5 | P1 | Done — `f9902a3` |

### Phase 5 — Data rights and hardening (complete)

| ID | Area | Item | Why deferred | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-011 | Data | Account/data export as JSON and ZIP | Phase 5 | Phase 5 | P0 | Done — `f9902a3` |
| B-012 | Data | Import Cogstone-style JSON and assignments CSV | Phase 5 | Phase 5 | P0 | Done — `f9902a3` |
| B-013 | Data | Backup and restore UI (SQLite + artifacts + attachments) | Phase 5 | Phase 5 | P0 | Done — `f9902a3` |
| B-014 | Data | Reset app data with typed confirmation | Phase 5 | Phase 5 | P0 | Done — `f9902a3` |
| B-015 | Security | CSP, headers, and secret scan in CI | Phase 5 | Phase 5 | P0 | Done — `f9902a3` |
| B-016 | Security | Attachment virus scanning | No good open-source Node/Python option in scope | Later | P2 | Open |
| B-017 | UX | Typed destructive confirmations (course/note/assignment/artifact) | Phase 5 | Phase 5 | P1 | Done — `f9902a3` |
| B-018 | UX | Audit/activity log viewer | Phase 5 | Phase 5 | P2 | Done — `f9902a3` |
| B-019 | QA | axe-core accessibility gate on all primary screens | Phase 5 | Phase 5 | P0 | Done — `f9902a3` |
| B-020 | QA | Bundle-size CI gate | Phase 5 | Phase 5 | P1 | Done — `f9902a3` |

### Phase 5 follow-ups

| ID | Area | Item | Why deferred | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-052 | Backups | Backup schedule, retention policy, and automatic cleanup | Manual backups are predictable for v1 | Phase 13 | P2 | Done — `2a9d94c` |
| B-053 | Backups | Per-record restore/merge preview instead of whole-workspace replace | Whole-database restore is simpler and safer | Later | P2 | Open |
| B-054 | PDF | CJK/Arabic font coverage on top of Noto Sans | Font assets are large; Latin/Greek/Cyrillic cover the common case | Later | P1 | Open |
| B-055 | Import | Restore artifact and attachment binaries from JSON (not just ZIP/backup) | Binaries already travel in ZIP/backup | Phase 12 | P2 | Done — `5d405eb` |
| B-056 | Audit | Filters and pagination in the Activity viewer | Latest 100 runs are enough for v1 | Phase 9 | P2 | Done — `8cd617a` |

### Artifact engine follow-ups

| ID | Area | Item | Why deferred | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-021 | PDF | Bundle a Unicode font for non-Latin notes | Helvetica is fine for v1 demos | Phase 5 | P1 | Done — `f9902a3` |
| B-022 | TypeScript | Compiler-grade TypeScript validation (not just balanced delimiters) | Would require bundling Node/tsc | Later | P2 | Open |
| B-023 | Office | Inline preview for DOCX/PPTX/XLSX | Needs LibreOffice/headless conversion | Later | P2 | Open |
| B-024 | Code/notebooks | Sandboxed execution | Explicitly out of scope for v1 | v1.1 | P2 | Open |
| B-025 | Mermaid | Create diagrams without a browser renderer (e.g., server-side) | Browser rendering keeps the app small and safe | Later | P3 | Open |
| B-026 | SVG | Richer static SVG layouts/themes | Current generator is intentionally simple | Later | P3 | Open |
| B-027 | Artifacts | Artifact deletion UI/API | Not needed for the current flows | Phase 5 | P2 | Done — `f9902a3` |

### Notes, search, attachments

| ID | Area | Item | Why deferred | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-028 | Notes | 5-second autosave ceiling (800 ms debounce exists) | Manual save covers the gap | Later | P2 | Open |
| B-029 | Notes | Full offline sync queue (localStorage draft + online retry exists) | Electron/local-first queue is not needed yet | Later | P2 | Open |
| B-030 | Notes | Multiple attachments per note | P0 keeps one file per note | Phase 8 | P1 | Done — `bebd113` |
| B-031 | Notes | Inline text-file attachment preview | PDF/image previews cover the common case | Phase 8 | P2 | Done — `bebd113` |
| B-032 | Notes | Note tags/labels | Courses already provide structure | Phase 11 | P2 | Done — `c77d10d` |
| B-033 | Search | Cursor pagination (current cap: 200 results) | Local workspace rarely exceeds this | Phase 11 | P2 | Done — `c77d10d` |
| B-034 | Search | Trigram/fuzzy fallback | FTS5 prefix search is sufficient for v1 | Phase 11 | P2 | Done — `c77d10d` |
| B-035 | Tests | JPEG attachment coverage (the upload path supports it) | PNG/PDF/TXT/MD are covered | Phase 5 | P2 | Done — `f9902a3` |

### Academic workspace follow-ups

| ID | Area | Item | Why deferred | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-036 | Courses | DB-level partial unique indexes (service-level checks exist) | Schema still settling | Phase 5 | P2 | Done — `f9902a3` |
| B-037 | Assignments | Drag-and-drop reordering | Positions are stored; UI is not built | Phase 8 | P1 | Done — `bebd113` |
| B-038 | Assignments | Recurring assignments | Not in the v1 job list | Later | P2 | Open |
| B-039 | Calendar | Week view and drag-to-reschedule | Month + list views are enough for v1 | Phase 9 | P2 | Done — `8cd617a` |

### Phase 14.5 follow-ups

| ID | Area | Item | Why deferred | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-073 | Agent | External MCP/plugin integration manager | Third-party plugin installation is a v1 non-goal; enabling it needs an explicit product decision | Later | P2 | Open — blocked by non-goal |
| B-074 | Agent | Multiple provider connections with per-connection credentials | The first release shares one provider connection and key across pinned models | Later | P2 | Open |
| B-075 | Agent | Chat attachment picking beyond note/course/assignment context | Workspace context covers the first vertical slice | Later | P2 | Open |
| B-076 | Agent | Provider model discovery in Settings | Manual model IDs are reliable across OpenAI-compatible endpoints | Later | P2 | Open |
| B-077 | Agent | Guaranteed upstream request abort | Local cancellation and truthfully persisted run states are implemented; provider HTTP behavior varies | Later | P2 | Open |
| B-078 | Agent | Conversations in portable JSON export | Full SQLite backups already preserve chat tables | Later | P3 | Open |

### Phase 14.5 core work

| ID | Area | Item | Why | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-069 | Agent | Persistent conversations with streamed replies, stop, retry, and restart recovery | Core Agent workspace | Phase 14.5 | P0 | Done — `be746a1` |
| B-070 | Agent | Ask/Work modes with built-in workspace tools and visible activity | Real tool use without a generic chatbot | Phase 14.5 | P0 | Done — `be746a1` |
| B-071 | Agent | One to five pinned chat models in the existing provider connection | Simple model selection | Phase 14.5 | P0 | Done — `be746a1`; pin-resolution fix `9e659c7` |
| B-072 | Agent | Conversation search, rename, archive, and delete | Usable local history | Phase 14.5 | P1 | Done — `be746a1` |
| B-079 | Artifacts | Generated files carry no product or library branding: cleared metadata author/creator, neutral page footers, neutral fallback titles and body text, no branding in the Home Creator defaults, and no generator-library stamps (ReportLab comment, python-pptx template author, openpyxl app.xml) | Files for coursework should not advertise the app | Phase 14.5 | P1 | Done — `b70f351`, `b8d356d` |

### Phase 15 — Assignment agent capability

Source: `cogstone-planning-pack/KIVORA_AGENT_REQUIREMENTS_CHECKLIST.md`; scope
in [`PHASE-15.md`](PHASE-15.md). The phase exits on the Task 4 vertical slice.

| ID | Task | Item | Checklist IDs | Priority | Status |
| --- | --- | --- | --- | --- | --- |
| B-080 | 1 | Safe file readers (PDF, DOCX, TXT, MD, CSV, XLSX, ipynb, code) wired into attachments, courses, and generated artifacts; provenance, page/cell references, bounded extraction, chunking | TOOL-002, TOOL-005 | P0 | Done — `30cf91f` |
| B-081 | 1 | Attachment targets beyond notes (`course`, `assignment`) for assignment files and datasets | TOOL-002 | P0 | Done — `30cf91f` |
| B-082 | 1 | Ingestion robustness and security tests: malformed, large, extraction failures, injection vectors (PDF text, notebook cells, filenames) | SAFE-005 | P0 | Done — `30cf91f` |
| B-083 | 2 | Persistent validated schemas: plans, steps, dependencies, rubric criteria, expected outputs, acceptance criteria, verification results | AG-001, AG-004 | P0 | Done — `e409477` |
| B-084 | 2 | Plan lifecycle: status transitions, resume, cancellation, bounded retries, targeted replanning after failures | AG-003, AG-004, AG-007 | P0 | Done — `e409477` |
| B-085 | 2 | Plan review and edit before execution; plan state in the streaming UI | UIA-002, UIA-003 | P0 | Done — `0756a86` (streaming wiring completes with the slice, B-089) |
| B-086 | 3 | Sandbox platform assessment and decision (D-24); capability probe with an honest "execution unavailable" state | TOOL-003, SAFE-002 | P0 | Done — `ff6dc49` |
| B-087 | 3 | Constrained runner: filesystem, network, credential, CPU, memory, time, process-cleanup boundaries; no silent unrestricted fallback | TOOL-003, SAFE-002 | P0 | Done — `ff6dc49` |
| B-088 | 3 | Execution evidence: recorded outputs, exit codes, logs, validation results | ASSIST-005, EVAL-003 | P0 | Done — `ff6dc49` |
| B-089 | 4 | Vertical slice: automated e2e of the 9-step workflow on a synthetic ML assignment and dataset, with restart persistence | AG-006, K | P0 | Done — `4a79779` |
| B-090 | 5 | Benchmark fixtures and explicit scoring criteria (task success, execution correctness, artifact validity, rubric coverage, security compliance) | EVAL-001, EVAL-002 | P0 | Done — `4a79779` |
| B-091 | 5 | `docs/agent/` deliverables: architecture, tool registry, evaluation, security evidence, requirements ledger | J | P0 | Done — `4a79779` |
| B-092 | 5 | Regression pass over existing safety controls: rate limits, cancellation, crash recovery, quotas, injection defenses | H | P0 | Done — `4a79779` |
| B-094 | — | Multi-model benchmark comparisons and versioned regression baselines | EVAL-008 | P2 | Open |
| B-095 | — | Runtime numerical cross-check for arbitrary reports (beyond the slice assertion) | ASSIST-006 | P1 | Open |
| B-096 | — | Dedicated review screen summarizing created/failed/unverified output | ASSIST-008, UIA-002 | P1 | Open |
| B-097 | — | Artifact version lineage between successive versions | DOC-006 | P2 | Open |
| B-093 | — | User-adjustable limits in `settings.json` (chat rate, agent tool/wall/recursion budgets), clamped, malformed-safe, created with defaults | SAFE-011, UIA-004 | P0 | Done — `385724c` |

### Phase 16 — Premium UX and visual redesign

| ID | Area | Item | Why | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-098 | UX | Design tokens and typography refresh, flat borderless hierarchy, Activity/Settings/Assistant redraw, shared components, light/dark QA screenshots | The interface was clean but generic: nested containers, flat hierarchy, weak identity | Phase 16 | P1 | Done — `dac44da` |

### Phase 17 — Assignment Studio

| ID | Area | Item | Why | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-099 | Studio | Server-side continuation when the browser closes (sandbox or evidence replay) | The producer is browser-bound because the sandbox is browser-side | Later | P2 | Open |
| B-100 | Sandbox | Science runtime pack (NumPy, pandas, matplotlib, scikit-learn) in the WASM sandbox | Coursework beyond the standard library needs the scientific stack | Phase 18 | P1 | Open |
| B-101 | Packages | Package version history and repackaging lineage | Each package is a new artifact; comparing versions is manual | Later | P2 | Open |
| B-102 | Studio | A provider rate-limit should wait and retry, not count as a failed step attempt | Repeated limits can exhaust a step's retries and block it | Phase 18 | P1 | Open |

### Phase 18 — Usability pass

| ID | Area | Item | Why | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-103 | UX | Retractable sidebar rail, persisted, with tooltips and accessible names | The fixed rail could not give the page more room | Phase 18 | P1 | Done |
| B-104 | UX | Visible segmented controls and a labelled theme switch in light mode | Quiet tracks were hard to read | Phase 18 | P1 | Done |
| B-105 | AI | OpenRouter preset model fixed and provider model discovery | The preset model was retired upstream, breaking the connection | Phase 18 | P0 | Done |
| B-106 | AI | Agent always on; enable/disable switch removed | A hidden toggle could hide every AI feature | Phase 18 | P0 | Done |
| B-107 | AI | Generous default limits with wider validation ranges | The old defaults interrupted normal use | Phase 18 | P1 | Done |
| B-108 | Files | Categories, search, sorting, copy links, skeleton | The Files page was a flat, cluttered list | Phase 18 | P1 | Done |
| B-109 | UX | ⌘K search, tooltips, toast download action | Basic keyboard and affordance gaps | Phase 18 | P2 | Done |
| B-110 | CI | Cache Playwright browsers and cap the browser job | A stalled download wasted 20 minutes | Phase 18 | P2 | Done |

### Phase 13 follow-ups

| ID | Area | Item | Why deferred | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-068 | Backups | Continuous scheduled backups while the app remains open | Startup snapshots are enough for v1; no background scheduler is needed yet | Later | P3 | Open |

### Phase 12 follow-ups

| ID | Area | Item | Why deferred | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-067 | Data | JSON exports above the embedded-file budget and scheduled backups | ZIP covers large workspaces; scheduling is separate from portable export | Later | P3 | Open |

### Phase 11 follow-ups

| ID | Area | Item | Why deferred | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-064 | Search | Include note tags in the FTS index | Tags are currently organizational filters, not search text | Later | P3 | Open |
| B-065 | Search | Cursor pagination and exact totals beyond 600 matches | Per-type FTS queries are capped at 200 for local responsiveness | Later | P3 | Open |
| B-066 | Notes | Server-side tag filtering beyond the latest 200 notes | The Notes page filters the loaded local set | Later | P3 | Open |

### Phase 10 follow-ups

| ID | Area | Item | Why deferred | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-062 | AI | True upstream request abort and token-level streaming | The local task cancels and discards results, but an in-flight provider HTTP call may finish upstream | Later | P3 | Open |
| B-063 | Data | Include summary history in portable JSON export/import | Full SQLite backups already preserve the history | Phase 12 | P3 | Done — `5d405eb` |

### Phase 9 follow-ups

| ID | Area | Item | Why deferred | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-061 | Audit | Server-side cursor pagination for very large agent histories | Local histories are small and the current UI pages the latest 500 rows | Later | P3 | Open |

### Phase 8 follow-ups

| ID | Area | Item | Why deferred | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-059 | Assignments | Global manual ordering on the main Assignments page and cross-page drag | Manual order is scoped to a course; the main list remains due-date sorted | Later | P3 | Open |
| B-060 | Notes | Full-text attachment preview beyond the 20,000-character cap | Long text previews would load and render the entire file | Later | P3 | Open |

### Phase 7 — UI/UX redesign (complete)

| ID | Area | Item | Why deferred | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-057 | UX | Premium UI/UX redesign: semantic themes, stable shell, compact density, pagination, responsive layouts, AI assistant workspace, screenshot QA | Phase 7 | Phase 7 | P0 | Done — `018af78` |
| B-058 | AI/UX | Streaming assistant responses and server-side cancellation | Current synchronous task endpoints only cancel the client wait | Phase 10 | P2 | Done — `40823b7` |

### Release, packaging, and QA

| ID | Area | Item | Why deferred | Target | Priority | Status |
| --- | --- | --- | --- | --- | --- | --- |
| B-040 | Windows | Manual GUI test on a real Windows 10/11 machine | Automated installer/API smoke exists, but GUI/WebView2 needs physical Windows hardware | Release | P1 | Open — automated portion done |
| B-041 | Windows | Code-sign the installer to avoid SmartScreen warnings | Signing hook is implemented; no certificate is configured | Release | P2 | Open — needs certificate |
| B-042 | macOS | Code-sign the `.app` so Keychain access is trusted | Signing script is implemented; no Developer ID certificate/notarization | Release | P2 | Open — needs certificate |
| B-043 | Updates | Auto-update channel | Manual installer updates are enough for v1 | Later | P3 | Open |
| B-044 | CI | Upgrade GitHub Actions off Node 20 warnings | Non-failing deprecation notices | Phase 6 | P3 | Done — `daa9444` |
| B-045 | CLI | Shell completions for `kivora` | Core CLI works without them | Phase 6 | P3 | Done — `daa9444` |

## Explicit non-goals for v1

These are not backlog items. Changing any of them needs a new decision in
[`DECISIONS.md`](DECISIONS.md).

- Cloud sync or hosted accounts.
- Real-time collaboration or shared workspaces.
- Native iOS/Android apps.
- LMS/Teams/Classroom integrations.
- A public plugin marketplace or third-party plugin install.
- In-process execution of generated code or notebook cells.
- OCR of scanned PDFs.
- A full citation manager.
- End-to-end encryption.
- A general-purpose chatbot.
- Office macros / add-ins.
- A free public API.

## Maintenance checklist

When closing a phase:

- [ ] Copy every new limit into this file with a new `B-NNN`.
- [ ] Update the phase row in **Phase records**.
- [ ] Mark completed items **Done** with the commit hash.
- [ ] Re-check the non-goals: do not let them creep into a phase.
- [ ] Link the phase document from `README.md` and `IMPLEMENTATION.md`.
