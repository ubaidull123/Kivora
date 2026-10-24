# Phase 15 — From tool-using assistant to capable work agent

Phase 15 makes Kivora complete a real, multi-step assignment workflow using
actual files, structured plans, approved tools, and independently verified
outputs. It is scoped by
`cogstone-planning-pack/KIVORA_AGENT_REQUIREMENTS_CHECKLIST.md` and measured by
successful tasks, not checklist percentages. Working components from Phases
0–14.5 are reused, not rebuilt.

## Objective

The phase exits when the Task 4 vertical slice runs end-to-end and green: an
imported machine-learning assignment and dataset produce a structured plan, an
executed notebook, a validated DOCX/PDF report built from captured results, and
a UI that shows real progress, failures, and unresolved issues — all
surviving an app restart.

## Scope

| ID | Checklist IDs | Item | Priority |
| --- | --- | --- | --- |
| B-080 | TOOL-002, TOOL-005 | Task 1: safe file readers (PDF, DOCX, TXT, MD, CSV, XLSX, ipynb, code) wired into attachments, courses, and generated artifacts; provenance, page/cell references, bounded extraction, chunking | P0 |
| B-081 | TOOL-002 | Attachment targets beyond notes (`course`, `assignment`) for assignment files and datasets (D-25) | P0 |
| B-082 | SAFE-005 | Ingestion robustness and security tests: malformed files, large inputs, extraction failures, injection vectors (PDF text, notebook cells, filenames) | P0 |
| B-083 | AG-001, AG-004 | Task 2: validated persistent schemas for plans, steps, dependencies, rubric criteria, expected outputs, acceptance criteria, and verification results | P0 |
| B-084 | AG-003, AG-004, AG-007 | Plan lifecycle: status transitions, resume, cancellation, bounded retries, targeted replanning after failures | P0 |
| B-085 | UIA-002, UIA-003 | Plan review and editing before execution; plan state in the streaming UI | P0 |
| B-086 | TOOL-003, SAFE-002 | Task 3: sandbox decision and platform assessment (D-24); capability probe with an honest "execution unavailable" state | P0 |
| B-087 | TOOL-003, SAFE-002 | Constrained runner: filesystem, network, credential, CPU, memory, time, and process-cleanup boundaries; no silent fallback to unrestricted execution | P0 |
| B-088 | ASSIST-005, EVAL-003 | Execution evidence: recorded outputs, exit codes, logs, and validation results | P0 |
| B-089 | AG-006, K | Task 4: the vertical slice as an automated e2e on a synthetic ML assignment and dataset | P0 |
| B-090 | EVAL-001, EVAL-002 | Task 5: benchmark fixtures and explicit scoring criteria | P0 |
| B-091 | J | `docs/agent/` deliverables: architecture, tool registry, evaluation, security evidence, requirements ledger | P0 |
| B-092 | H | Regression pass over existing safety controls: rate limits, cancellation, crash recovery, quotas, injection defenses | P0 |
| B-093 | SAFE-011, UIA-004 | User-adjustable limits in `settings.json`: chat rate, agent tool/wall/recursion budgets; clamped, malformed-safe, defaults written on first run | P0 |

Explicitly out of scope until the slice is delivered: public or third-party
plugins (EXT-005/006/009), broad automation, multi-agent delegation
(AG-009/AG-012), web research (TOOL-008), and codebase/git tools (TOOL-009).

## Repo-specific implementation map

| Concern | Existing component to reuse |
| --- | --- |
| File reading | `pypdf`, `python-docx`, `openpyxl`, `nbformat` (already bundled for generation), stdlib CSV/JSON |
| Attachments | `services/attachments.py`, `models/entities.py` attachment tables, `.kivora-data/attachments/` storage |
| Untrusted-data framing | `agent/prompts.py` redaction and framing, `ai/provider.py` redaction helpers |
| Durable job state | `ChatRun`/`ChatMessage`, `services/chat_runs.py`, LangGraph `SqliteSaver` checkpoints, `recover_interrupted_runs()` |
| Streaming | Typed SSE events in `services/chat.py`; plan events are added beside them |
| Budgets | `agent/guard.py` `ToolLoopGuard`, `agent/config.py` limits, quotas in `services/agents.py` |
| Validation | `artifacts/validators` per format, `artifacts/quality.py`, checksums in the orchestrator |
| Tests | `tests/test_chat.py`, `tests/test_artifacts.py`, `tests/e2e/test_phase145.py` patterns |

## Architecture decisions

- **D-24.** Generated code runs only inside a real sandbox. In-process
  execution remains forbidden; a subprocess, virtual environment, or separate
  working directory is *not* treated as isolation. The primary runner is a
  WASM-based Python sandbox; where a target cannot guarantee the boundary,
  execution is disabled with a visible explanation — never silently
  substituted with unrestricted execution.
- **D-25.** Attachments gain a target field so assignment PDFs and datasets
  are first-class files rather than notes.
- **D-26.** Rubric/plan extraction requires AI; manual plan creation and
  editing is always available. Kivora never fabricates a plan when AI is off.
- **Plans are data, not prompts.** A plan is a validated, persistent,
  user-editable entity; the model proposes, the user approves, the service
  enforces.
- **Every claim is evidenced.** Executed outputs, exit codes, logs, validation
  results, and unresolved issues are recorded; the UI reports "needs review"
  rather than a false PASS.

## Security and limits

- Ingested file contents are untrusted data: bounded size, bounded extraction,
  chunked into the context, and never treated as instructions.
- Extraction runs the same redaction pipeline as other model inputs.
- The runner has deny-by-default filesystem, network, credential, CPU,
  memory, and wall-clock boundaries; cancellation terminates work and cleans
  scratch state.
- Existing budgets (tool calls, wall time, recursion, quotas, one active run
  per conversation) continue to apply to all new tools.

## Verification

```text
Backend tests                  240 passed, 38 E2E skipped
Browser E2E                    38 passed (incl. the Task 4 vertical slice)
Packaged-app E2E               38 passed (fresh data dir, real bundle)
Main bundle                    213.9 kB gzipped / 250 kB budget
Sandbox runtime                13 MB static assets (lazy, outside the bundle)
```

The Task 4 vertical slice (`tests/e2e/test_phase15.py`) runs the whole
acceptance scenario: upload a generated PDF brief and CSV dataset onto an
assignment, extract a structured plan with AI, review and approve it, have the
Work agent read the files and create the analysis notebook, execute it in the
WASM sandbox, record the backend-verified evidence, write the DOCX report,
assert that the report's MAE equals the executed notebook's output, complete
the reviewer step with evidence, and confirm the plan survives a page restart.
Scoring criteria: [`docs/agent/benchmark-suite.md`](agent/benchmark-suite.md).

GitHub Actions run
[`40094409678`](https://github.com/ubaidull123/Kivora/actions/runs/40094409678)
completed green across Python, Web, Browser, and Windows installer jobs.

## Fixes during the phase

- Structured extraction could receive a streaming context (the Work agent's
  token stream propagates through context vars into nested calls), which made
  `with_structured_output` return unparsed content and broke every nested
  creator/planner run. Structured calls now disable streaming and run without
  callbacks (`ai/structured.py`).
- The sandbox probe used `HEAD`, which the static file server answers with
  405; it now probes a small file with `GET`.
- WASM compilation was blocked by the strict CSP until the sandbox worker got
  its own policy (`sandbox_worker_csp`); the main page policy still has no
  `'unsafe-eval'`.
- The Phase 7 skip-link test flaked when Tab was pressed before hydration;
  it now waits for the app before the first Tab (no behavior weakened).

## Limits

Copied to the backlog as `B-094`–`B-097`.

- Multi-model benchmark comparisons and versioned regression baselines
  (`B-094`).
- A runtime numerical cross-check for arbitrary reports beyond the slice's
  assertion (`B-095`).
- A dedicated review screen summarizing what was created/failed/unverified
  (`B-096`).
- Artifact version lineage between successive versions (`B-097`).
