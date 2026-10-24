# Requirements → evidence ledger (Phase 15)

Maps the implemented subset of the agent checklist
(`cogstone-planning-pack/KIVORA_AGENT_REQUIREMENTS_CHECKLIST.md`) to code and
tests. IDs not listed here are not claimed.

| Checklist ID | Status | Evidence |
| --- | --- | --- |
| AG-001 | Shipped (P0) | Structured plans with goal, constraints, assumptions, risks, deliverables, steps: `services/plans.py`, `PlanCreate`; e2e plan extraction |
| AG-002 | Partial | Marked assumptions in plans; the agent does not ask clarifying questions mid-run |
| AG-003 | Partial | Explicit approve → run → verify workflow for plans; the Work loop remains prompt-guided |
| AG-004 | Shipped (P0) | Dependency-aware steps with statuses, acceptance criteria, outputs, attempts, verification: `plan_steps` + e2e |
| AG-005 | Shipped (P0) | Dynamic tool selection with hard budgets and real tool errors: `runtime.py`, `guard.py`, `test_chat.py` |
| AG-006 | Partial | The vertical slice (ingest → plan → execute → report → verify) runs end to end; it is one scenario, not a general pipeline |
| AG-007 | Shipped (P0) | Inspect (events), cancel, retry (step-level, bounded), approve: `chat.py`, `plans.py`, tests |
| AG-008 | Shipped (P0) | Planned/generated/executed/validated/approved separation via plan statuses, step verification, artifact validation: e2e |
| TOOL-002 | Shipped (P0) | Bounded readers for PDF/DOCX/XLSX/CSV/ipynb/text/code with provenance: `services/ingestion.py`, `test_ingestion.py` |
| TOOL-003 | Shipped (P0, sandboxed) | WASM sandbox execution with wall-clock and output caps; not an unrestricted kernel: `web/src/lib/sandbox/*`, `test_executions.py` |
| TOOL-004 | Shipped (P0) | Artifact factory with validators, checksums, and stored validation results: `artifacts/*`, `test_artifacts.py`, `test_report_rendering.py` |
| TOOL-005 | Partial | FTS5 workspace search + note/assignment reads; no section-level citations |
| TOOL-006 | Shipped (P0) | Provider identity, quotas, timeouts, retries=1, token accounting: `ai/provider.py`, `chat.py`, `test_config.py` |
| TOOL-007 | Shipped (P0) | Offline-first; the only network call is the configured provider; the sandbox has no network |
| TOOL-008/009 | Not implemented | Web research and codebase tools are out of scope |
| ASSIST-001 | Shipped (P0) | Rubric criteria extracted from plans and mapped to steps; reviewer marks met/unmet with evidence: `plans.py`, e2e |
| ASSIST-005 | Shipped (P0, pure-python) | Runnable code in the sandbox with captured outputs; package-level ML is not bundled |
| ASSIST-006 | Partial | The e2e asserts report numbers equal executed output; there is no runtime cross-checker for arbitrary reports |
| ASSIST-007 | Shipped (P0) | Validated document structure (headings/tables) via the artifact engine |
| ASSIST-008 | Partial | Artifact validation + step verification are displayed; there is no dedicated review screen yet |
| ASSIST-009 | Shipped (P0) | No fabricated citations rule in prompts; sources are untrusted data |
| DOC-001/002 | Shipped (P0) | DOCX/PDF generation + validators (`test_report_rendering.py`, `test_artifacts.py`) |
| DOC-003 | Shipped (P0, sandboxed) | Executed notebooks with real outputs (sequential cells in the sandbox, marked honestly) |
| DOC-005 | Shipped (P0) | CSV/JSON/ZIP validators + import/export round-trips |
| DOC-006 | Partial | Checksummed artifacts; version lineage between artifacts is not modelled |
| MEM-002 | Shipped (P0) | Runs, receipts, usage, errors, verification persisted locally |
| MEM-004 | Shipped (P0) | Untrusted-data framing + injection tests |
| MEM-005 | Shipped (P0) | Conversation delete, data reset, wipe |
| SAFE-002 | Shipped (P0) | Sandboxed execution, no host access: `docs/agent/execution-sandbox.md` |
| SAFE-003 | Shipped (P0) | Approval interrupts on every write |
| SAFE-004 | Shipped (P0) | Local-only, no auto-submission |
| SAFE-005 | Shipped (P0) | Injection tests: notes/assignments (B-051), files/notebooks/filenames (`test_ingestion.py`) |
| SAFE-006 | Shipped (P0) | Server-side validation of every tool argument (services + pydantic) |
| SAFE-007 | Shipped (P0) | Keyring-only secrets; keys never follow a host change; redaction tests |
| SAFE-009 | Shipped (P0) | All budgets table in `architecture.md` |
| SAFE-010 | Shipped (P0) | Cancellation and recovery never leave active runs; sandbox killed on timeout |
| SAFE-011 | Partial | Limits are user-adjustable in `settings.json`; no typed risk tiers |
| EVAL-003 | Shipped (P0) | Run IDs, tool calls, model, duration, hashes, outcomes recorded |
| EVAL-004 | Shipped (P0) | Interrupted resume, invalid schema, missing creds, quotas, provider outage tests |
| EVAL-005 | Shipped (P0) | Deterministic validators independent of the model |
| EVAL-006 | Partial | Validation and unresolved criteria are shown; no "needs review" score |
| UIA-001 | Shipped (P0) | Desktop and browser share one backend |
| UIA-003 | Shipped (P0) | Typed streaming events, no hidden reasoning |
| UIA-004 | Shipped (P0) | Model/provider, sandbox availability, limits, and stop are visible |
| UIA-005 | Shipped (P0) | Actionable error codes with retry |
| EVAL-001/002 | Partial | The vertical-slice benchmark with explicit criteria (`benchmark-suite.md`); not a broad suite |
