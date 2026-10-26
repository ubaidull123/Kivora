# KIVORA — Agent Runtime, Workspace Intelligence & Artifact Studio

**Status:** implementation contract for OpenCode; NOT a claim of existing functionality.
**Goal:** a reliable, genuinely capable agent that can converse, inspect context, plan, act, verify, and leave professional deliverables.
**Priority:** P0 = functional and safe launch behavior; P1 = next iteration; P2 = optional expansion.
**Critical rule:** inspect actual repository, tests, configuration and current migrations before touching code. Refactor incrementally, keep user data, and record architectural deviations in a decision log. Do not rebuild a parallel framework.

## 0. Current observed defects and constraints

The screenshot shows an oversized empty agent pane, duplicated page/container headings, a large central empty-state region, a cramped bottom composer, disconnected history column and excessive unused space. This is an impression from one screenshot, not proof of all UI states. The prior runtime audit indicates a single Deep Agents harness with basic file/search/artifact tools, checkpoints and approval controls, but no trusted execution runner or rich artifact inspection; verify these claims against code. There has also been a generic “Agent failed unexpectedly” result. Root-cause that using logs before extending features.

**Do not** claim Claude/ChatGPT parity, complete ability to work on arbitrary host files, flawless assignments, security guarantees from a prompt, or artifact visual quality merely because files parse.

## 1. Nonnegotiable architecture

```mermaid
flowchart TB
    UI[Agent UI: Ask / Work] --> API[FastAPI API / Auth / SSE]
    API --> CONV[Conversation and Job Service]
    CONV --> RUN[Single Deep Agents Runtime]
    RUN --> LG[LangGraph Checkpointer + Interrupts]
    RUN --> POL[Permission / Budget Policy]
    RUN --> SK[Progressively Loaded Skills]
    RUN --> TOOLS[Typed Tool Registry]
    TOOLS --> WS[Workspace Domain APIs]
    TOOLS --> FS[Scoped Filesystem Adapter]
    TOOLS --> DOC[Artifact Studio]
    TOOLS --> EXEC[Isolated Execution Gateway]
    TOOLS --> PLUG[Approved Plugins / MCP]
    WS --> DB[(SQLite Application DB)]
    DOC --> STORE[Managed Artifacts]
    CONV --> DB
    LG --> CKPT[(Durable Checkpoints)]
    API --> EVT[(Durable Event Journal)]
```

**Enforce these module ownership boundaries.**

- `agent/runtime.py`: sole constructor/wrapper for Deep Agents and its LangGraph execution; no alternative custom autonomous loop.
- `agent/session_service.py`: conversation/thread/run lifecycle, idempotent run creation, cancellation/retry, state reconciliation.
- `agent/model_registry.py`: 1–5 pinned user-facing models, provider endpoint + key + name + model IDs, capability checks, keyring; no advanced model parameters in normal settings.
- `agent/tool_registry.py`: allowlisted typed tools, input validation, result receipts; no direct ORM in prompts/tools.
- `agent/policy.py`: per-tool/path/capability grants, approval interrupts, default-deny external access, quotas, audit.
- `agent/backends.py`: virtual agent scratch + mapped persistent managed artifacts + explicit external file grants; no confused paths.
- `agent/skills/`: versioned skill manifests and instructions; progressive discovery, not entire catalogs in each prompt.
- `agent/memory.py`: workspace wiki, retrieval, short/long-term memory management and deletion.
- `agent/event_adapter.py`: normalize real Deep Agents/LangGraph streams to stable UI events; never fabricate progress.
- `agent/execution/`: sandbox interface, OS implementation capabilities and isolation checks, default disabled on unsupported systems.
- `artifacts/`: format-specific generation, parsing, rendering, independent QA and versioned delivery.
- `api/agent/`: thin endpoints only; no agent business logic.
- `ui/agent/`: chat UI, timeline, tasks, files, approvals and search.

Adapt actual paths to repository conventions, but preserve ownership. No second agent runtime. No tool may write files or databases around policy and domain services.

## 2. Ask / Work semantics

**Ask**: default read-only contextual assistant. Answer normal subject questions directly; retrieve permitted course/notes/file sections only when helpful. Stream text, cite origin, distinguish sources from model knowledge. Cannot modify notes, files, grades, settings or run shell commands. Should not spawn subagents for normal Q&A.

**Work**: Deep Agents harness with plan → targeted retrieval → action → observation → repair → independent validation → succinct result. Tools available by policy, per-directory grants and explicit approvals. For small work, do not force unnecessary planning overhead. For complex work, maintain editable structured plan with dependencies, status, estimates and verification criteria. Permit subagents only for independent bounded tasks, with inherited or narrower permissions and budgets.

Both modes use the **same conversation persistence**, but a message records its mode/model, and switching modes cannot retroactively authorize previous requests.

## 3. Durable session and event contract

Use application DB for canonical `conversation`, `message`, `run`, `run_step`, `tool_receipt`, `artifact`, `permission_grant`, `source_ref`, `skill_usage`, `run_event` records; LangGraph's checkpointer stores graph state keyed to stable thread IDs. Define migrations; preserve previous sessions and IDs. **Do not pretend a graph checkpoint is equivalent to a searchable user-facing conversation archive.**

Required run states: `queued`, `planning`, `running`, `awaiting_approval`, `cancelling`, `cancelled`, `failed`, `completed`, `interrupted`. State transitions must be validated; any resumed run should reconcile incomplete pending tool receipts and avoid duplicate writes (idempotency keys).

Streaming via SSE or WebSocket must be ordered and resumable with monotonically increasing `event_id` per run; reconnect with `Last-Event-ID` or equivalent; emit typed events: `message_delta`, `message_final`, `plan_updated`, `tool_started`, `tool_progress`, `tool_finished`, `tool_failed`, `approval_required`, `artifact_added`, `validation_result`, `usage_updated`, `run_finished`, `run_error`. Include stable `run_id`, `step_id`, timestamp and safe summary. Don't expose hidden reasoning or raw secrets.

- Persist messages before sending final acknowledgement. On restart, conversations, scroll position if feasible, tool history and pending approvals must be discoverable.
- Retry should clearly mean **retry failed step** vs **new attempt**. Do not duplicate side effects.
- Cancellation must stop queued tool work and child processes where allowed, then persist final status.
- When a provider returns invalid tool calls, auth errors, rate limits, token/context errors or tool exceptions, present actionable messages and diagnostics code, preserving partial output.
- Preserve the actual Python exception traceback in redacted local diagnostics. A generic UI error is acceptable as a fallback, not the only available evidence.

## 4. Filesystem and broad workspace access

Define three separate mount namespaces:

1. `/workspace` — Kivora-managed notes, assignments, assets and generated artifacts exposed via domain APIs. Never grant raw DB access.
2. `/scratch` — agent private temporary working area, bounded and disposable; checkpoints track material outputs separately.
3. `/external/<grant-id>` — directories chosen by the user using an OS file/folder picker, scoped READ or READ_WRITE and revocable; approvals for external writes, deletes and sensitive operations.

Canonicalize symlinks/paths, check TOCTOU risks, avoid writing through escaping links, protect hidden secrets, apply size limits and reject access outside grants. Virtual `read_file` and `write_file` must have clearly documented persistence semantics. The agent can **request** outside-workspace access; it cannot infer authorization from a prompt. No all-disk default access.

Offer tools with constrained schemas: `workspace_search`, `list_items`, `get_note`, `get_assignment`, `read_artifact`, `list_files`, `read_file`, `write_file`, `edit_file`, `move_file`, `diff_file`, `create_artifact`, `inspect_artifact`, `validate_artifact`, `request_folder_access`, `run_in_sandbox`, `run_notebook`, `run_tests`, `search_knowledge`, plus optional research tools. Tool names must reflect actual implemented behavior; do not invent registered stubs.

## 5. Workspace wiki / knowledge index

The agent needs a reliable, searchable **workspace map**, not magical memory. Build a generated knowledge catalog from canonical DB and user-approved documents:

- Course → assignment → files → notes → artifacts relationships, metadata, deadlines, tags, owners and stable IDs.
- Parsed source chunks with `source_id`, path, page/section/cell, extraction timestamp, file content hash, parent assignment/course and permission scope.
- A concise `workspace_overview` tool describing available data and paths, limited to accessible content. Avoid putting the entire catalog in each model prompt.
- Keyword/SQLite FTS search first (P0); semantic index optional (P1). Reindex on version change; remove stale/deleted chunks and honor privacy.
- Exact source links/citations in answers. Generated facts and original source facts must be marked distinctly.
- User-controlled durable memories only for repeat-use preferences and confirmed project/course facts, with inspect/edit/delete actions. Do not store every conversation as an unfiltered 'memory'.
- Summarize long chat context, but preserve references to canonical source and essential plan/rubric state.

A wiki summary is evidence-linked and regenerable. Never let freeform agent-generated wiki pages silently override canonical application records.

## 6. Skills are workflows, tools are capabilities

Define a typed skill manifest: `id`, `version`, `description`, `when_to_use`, `required_tools`, `read_scopes`, `write_scopes`, `dependencies`, `steps`, `validation`, `limits`, and `output_types`. Implement progressive loading with a discovery tool (`list_skills` / `load_skill`) or SDK-supported skill middleware. The agent chooses a relevant skill by task, and must be able to continue without one.

Initial curated **first-party** skills:

- `course-tutor`: explain at course level, source citations, knowledge checks, diagrams where useful.
- `flashcards`: atomized, source-grounded Q/A; answer validation; review tracking.
- `quiz-builder`: difficulty distribution, answer key, explanations, source references.
- `academic-report`: rubric → source map → structured sections → DOCX/PDF → render QA.
- `data-analysis`: CSV/XLSX → reproducible analysis → notebook → numerical validation.
- `presentation`: outline → slide design selection → editable PPTX → render QA.
- `coding-project`: inspect repo → plan changes → edit → tests → diff summary.
- `research`: source retrieval (only if approved provider available), source ledger, verifiable citations.

Skills may reference libraries and renderer dependencies; **skill text alone does not create tools or permissions**. Do not enable unreviewed third-party skill scripts. Treat skills as untrusted instructions with separate trust/approval policy.

Plugins/MCP (P1): plugin registry, permission manifest, per-plugin grants, health checks, configuration, revoke, version compatibility and failure isolation. Start first-party only. Never hand unrestricted filesystem or credentials to plugins.

## 7. Professional artifact pipeline: quality is a system property

**NEVER** use one small generic `Plan`/JSON schema as the only way to create every format. That encourages the low-quality outputs the owner is seeing. Use structured intermediate representations **per format** and specialized renderers.

Pipeline:

`user goal + source → requirements/rubric → content evidence → outline + design plan → format-specific structured model → deterministic renderer → actual file → independent parser validation → render preview → visual inspection → targeted repair → user review → versioned save`.

Quality requirements:

- **DOCX**: real paragraph/heading styles, spacing, proper page breaks, tables, captions, consistent headers/footers, source references, optional cover/TOC. Reopen and render sample pages; detect clipping/overflow.
- **PDF**: produce from a controlled renderer (e.g., Typst or tested DOCX converter), verify selectable text when appropriate, fonts and page dimensions, inspect rendered page images; no fake references.
- **PPTX**: a slide content plan + master/layouts, readable density, editable charts/shapes, consistent theme; render every slide, reject overflow/overlap, enforce varied layouts where appropriate.
- **XLSX**: cell types, real formulas where required, formats, sheet navigation, header/frozen rows and tables; reload and check formulas/values separately (generators may not calculate formulas).
- **IPYNB**: valid notebook structure, appropriate markdown/code organization, dependency info; run in approved isolated environment where supported and capture outputs; never manufacture executed results.
- **Code**: multiple-file project generation with manifest, formatting, lint and tests; save diffs and logs.
- **Flashcards/quizzes/diagrams**: linked to source concepts, validated answers, meaningful visual explanations, accessible visuals and revision tracking.

Define `ArtifactManifest`: original request, course/assignment, generator/skill version, source hashes, output hashes, files, validation checks and results, preview paths, revision lineage, explicit limitations. Preserve old valid versions on regeneration.

**Visual QA** is compulsory for every claimed polished format: render actual pages/slides, inspect layout with measurable signals (font-size floor, overflow, orphan/widow and blank-page checks, chart legibility) plus model-assisted visual critique when available, rerender affected parts, cap repair attempts, and report remaining defects. A visual reviewer cannot replace structural tests.

Remove arbitrary tiny generation ceilings (six slides, eight blocks, six notebook cells) as global policy. Replace with per-job soft budgets, user limits and safe resource caps. The UI must never claim high-quality full reports while silently producing tiny template snippets.

## 8. Execution and host security

Use an `ExecutionGateway` abstraction. There is **no** unconditional shell access to the host computer. Execution backends must enforce path mounts, CPU/memory/time limits, process cleanup, network disabled unless approved, no host secrets, and per-run output limits. Prefer a supported container/VM-backed runner when available. A virtualenv, shell subprocess or Python `exec` alone is not a strong sandbox. Document OS support and disable execution with an actionable reason when strong isolation is unavailable.

Permit approvals to be scoped to tool, path, operation and lifetime (once / session / remembered). Always ask before deleting external data, installing dependencies, using network, pushing code, spending material API credits, or modifying external folders. Record approvals and denials; revocation should take effect before subsequent tools.

## 9. UI rebuild from the provided screenshot

Do not merely swap fonts/colors. Design a tight **application shell** with predictable regions:

- Primary navigation rail (existing app) remains small and stable.
- Agent workspace: compact collapsible history panel (roughly 220–280 px; collapses on small screens), large content canvas, visible header with title + model/mode, and action menu.
- No redundant giant “Agent” heading inside active sessions; empty state is short and useful (suggested actions or recently used work), not a huge centered logo and paragraph.
- Composer anchored at bottom, grows up to a sensible max height, supports drag/drop and attachment chips; model selector, Ask/Work control, context selector and Send/Stop are aligned and consistent. Never hide main controls under long scroll.
- Messages use a readable max width, good Markdown/code/table/math support, inline citations/file refs, copy, retry/edit, and accessible streamed response rendering.
- Work tasks show collapsible timeline with current step, tool name, plan progress, approvals, outputs, diffs and verification, not raw stack traces or an empty 'thinking' indicator.
- Artifact cards have preview, open in linked course/assignment, download, version and validation status.
- History is searchable, paginated/virtualized, titleable, archivable and persistent. Avoid long nested scrollbars; use one main content scroll plus independent bounded history if necessary.
- Light/dark palettes are subdued warm neutral with muted sage accents. No glowing purple/blue gradients, oversized “AI” badges or giant cards. Follow semantic design tokens and measure WCAG contrast.
- On phone, hide left rail/history into navigation drawer; content and composer get screen width; status and approval actions are still usable.
- Avoid imitating copyrighted brand assets/unique visuals from Claude/ChatGPT; achieve comparable usability with Kivora's own identity.

**Screenshot-driven acceptance:** capture the actual running app at 1440×900, 1280×800, 768×1024 and 390×844 in light/dark, empty/active/long chat, tool stream, approval and error states. Fix clipping, excessive empty space, inconsistencies, sticky composer bugs and contrast failures based on the renders—not assumptions.

## 10. Model settings — simple front end, robust backend

Normal settings must show only:

- Provider/display name
- Endpoint URL (optional default for known providers)
- API key/token stored in system credential manager (or secure fallback with documented limitations)
- Choose from detected/entered model IDs; pin **one through five** to the chat dropdown; none should be forced beyond one configured model
- Test connection; show which models support tool calling, streaming and images if determinable

Do not show temperature, top_p, max tokens, recursion limits, backend IDs or graph configuration to ordinary students. Internal safe defaults/policies remain configurable for developers, but not exposed in normal setup. If chosen model lacks reliable tool calling, Ask can still work while Work is disabled or its limitation is explicit.

## 11. Error handling and resilience

Create a categorized error system: `provider_auth`, `provider_rate_limit`, `model_not_tool_capable`, `tool_validation`, `tool_permission_denied`, `tool_timeout`, `sandbox_unavailable`, `artifact_generation`, `artifact_validation`, `checkpoint_corrupt`, `session_not_found`, `network_error`, `cancelled`, `unknown`. Every failure has safe user text, actionable next step, internal trace ID, recoverable flag, and actual redacted diagnostic log. No generic failure is acceptable as the only diagnostic outcome.

Test UI stream disconnect, refresh midway, app shutdown/relaunch, duplicate submits, repeated retry, model switch, crashed subagent, invalid tool JSON, malformed input files, full disk, broken provider key, tool timeout, interrupted approvals, and concurrent file edits. Restore state where safe and never claim a failed output passed.

## 12. Staged implementation: hard gates, not a giant rewrite

### Gate 0 — Inventory and make the crash reproducible
- Map source modules, DB schema, tools, SDK versions, routes, UI components; read real stack traces and add a regression test for current failed run.
- Write ADR on architecture boundaries and unresolved platform limitations.
- PASS only with a reproduced failure, fixed root cause, and a verifiable test or precise blocker.

### Gate 1 — Unified chat sessions and real streams
- Canonical conversation/message/run/event store, SDK-backed checkpoints, safe resume/reconnect, typed tool events, Ask/Work semantics, model switching.
- PASS: two runs in one conversation, refresh while streaming, restart, resume/approve, cancel, and inspect correct history/receipts.

### Gate 2 — Workspace intelligence and filesystem grants
- Integrate real application records, imported files and generated artifacts; index document content; explain folder grants and test write outside grant is denied.
- PASS: agent answers a question from a local PDF with a page reference, reads course context, updates permitted note, and denies unauthorized external access.

### Gate 3 — Plans, skills and app tools
- Structured plan model and user approval. Install first-party skills progressively and typed application tools; verify subagent permission inheritance.
- PASS: create/edit plan, execute multi-step changes, show progress, fail/retry steps, preserve history and avoid double writes.

### Gate 4 — Execution runner
- Introduce sandbox capability detection, runner interface, artifact-safe file mounts, execution receipts, cancellation and hard limits.
- PASS: run a test notebook/code sample successfully on supported platform; malicious path/network/secret probe is denied. On unsupported systems show explicit unavailable state.

### Gate 5 — Artifact design and rendering studio
- Format-specific generators, curated design systems, real previews, independent structural/visual checks, feedback loop and versions.
- PASS: generated 6–10-page academic report (when content warrants), 8–12-slide presentation, multi-cell working notebook and spreadsheet; all validated and visually inspected with recorded evidence. Reject filler/empty pages.

### Gate 6 — Learning tools and plugins
- Course-grounded tutor, flashcards, quizzes, diagrams, revision storage. Integrate optional trusted MCP/plugin adapters behind permission boundary.
- PASS: produce verified quiz/flashcards from a PDF, cite sections, preserve learning progress, and disable/revoke plugin without breaking app.

### Gate 7 — Ship quality and evidence
- End-to-end suite, red-team permission tests, UI screenshot review, logs, backup/restore, update-safe migrations and packaging regression.
- PASS: clean-machine install and both supported launch modes; benchmark run evidence and clear unsupported-platform matrix.

**Never jump to Gate 5 if Gate 1's session reliability still fails.** No requirement is 'done' because a prompt or class was written; check real effects and artifacts.

## 13. Evaluation harness

Create fixtures for: ordinary course Q&A; read uploaded PDF page; extract assignment rubric; search across 20 notes; targeted edit and undo; deny external access; coding project with real tests; CSV analysis notebook execution; DOCX/PDF report with actual calculated numbers; PPTX with visual QA; quizzes/flashcards referencing sources; stream disconnect and resume; provider outage; sandbox failure; invalid plugin output. Benchmarks produce PASS/FAIL, latency, tool calls, cost/token estimate if available, evidence paths, and human-review notes. A second LLM's judgment does not replace executable checks.

## 14. Required OpenCode deliverables

- Architecture ADR and live module map.
- Updated, tested agent backend and UI; no mock-only endpoints marketed as implemented.
- DB migrations and data preservation notes.
- Tool and skill registry with schemas, permissions and examples.
- Source-index and memory retention/deletion design.
- Execution threat model + supported OS matrix.
- Artifact format matrix, actual sample files, structural and visual inspection evidence.
- Run-event schema, resume protocol and error catalogue.
- Automated tests, reproducible benchmark runner, UI screenshots, all failures clearly listed.
- One task-by-task ledger mapping requirement → changed modules → test command → observed result.

## 15. Specific direction to the coding agent

Implement this as a migration of the existing Kivora architecture using **one Deep Agents runtime and LangGraph execution state**. Do not create ad hoc alternate planning loops, directly give the model host `os`/`subprocess` access, store entire user documents in prompts forever, ship aesthetic mockups without working persistence, or conflate successful file generation with professional document quality. First close the failure/reliability gaps, then capability and rendering gaps. When a design choice is ambiguous, use the most conservative small implementation matching the specified interfaces and record the choice in ADR rather than inventing a new architecture.

### Official docs to consult against pinned dependency versions

- Deep Agents Python overview: https://docs.langchain.com/oss/python/deepagents/overview
- Deep Agents backends: https://docs.langchain.com/oss/python/deepagents/backends
- Deep Agents skills: https://docs.langchain.com/oss/python/deepagents/skills
- LangGraph persistence: https://docs.langchain.com/oss/python/langgraph/persistence
- LangGraph streaming: https://docs.langchain.com/oss/python/langgraph/streaming
- Human-in-the-loop: https://docs.langchain.com/oss/python/langchain/human-in-the-loop

Use the installed SDK's real APIs, not guessed signatures. If the pinned version differs from docs, document and test the chosen compatible approach.
