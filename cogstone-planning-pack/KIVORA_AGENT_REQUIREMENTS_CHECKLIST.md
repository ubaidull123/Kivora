# Kivora Agent — Advanced Capability & Safety Requirements Checklist

**Purpose:** Separate implementation contract for a genuinely capable AI agent operating within Kivora, not a single-prompt chatbot.  
**Priorities:** `P0` = minimum safe, demonstrably useful agent, `P1` = advanced release extension, `P2` = longer-term.  
**Rule:** Each completed requirement needs a test case and actual execution evidence. Agent evaluation must measure **successful tasks**, not the number of models/tools or generated words.

## A. End-to-end agent operating model

- [ ] **AG-001 [P0]** User supplies a goal, assignment instructions, files, and optional rubric; agent produces a structured, editable plan with objectives, constraints, deliverables, assumptions, and risks.
- [ ] **AG-002 [P0]** Agent identifies missing information and either asks a tightly scoped question or proceeds with marked assumptions when safe.
- [ ] **AG-003 [P0]** Agent follows an explicit workflow: **understand → plan → retrieve → execute tools → inspect results → self-correct → verify → present for approval**.
- [ ] **AG-004 [P0]** Work is decomposed into dependency-aware steps with individual statuses, inputs, outputs, logs, retries, and acceptance criteria.
- [ ] **AG-005 [P0]** Agent can select and sequence tools dynamically, while respecting hard access and budget boundaries; failed calls surface real errors.
- [ ] **AG-006 [P0]** Deliver a real multi-tool vertical slice: source assignment → parse rubric → create notebook/code → run tests → build DOCX/PDF → validate → package → review.
- [ ] **AG-007 [P0]** User can inspect, pause/cancel, retry, and approve any task; cancellation terminates subprocesses and preserves prior valid outputs.
- [ ] **AG-008 [P0]** Agent clearly separates **planned**, **generated**, **executed**, **validated**, and **approved** states.
- [ ] **AG-009 [P1]** Planner/executor/critic/researcher/artifact-builder specialists with bounded task handoffs, rather than unbounded arbitrary swarms.
- [ ] **AG-010 [P1]** Dynamic replanning on changed requirements or failed checks, with visible diff to previous plan.
- [ ] **AG-011 [P1]** Parallelize independent steps when safe, preserve deterministic dependencies and avoid conflicting file edits.
- [ ] **AG-012 [P2]** Long-running and delegated agent workflows across multiple devices using an explicitly configured host.

## B. Tools and real-world capabilities

- [ ] **TOOL-001 [P0]** Trusted local workspace file tools: list/read/search/create/edit/move/export/delete, scoped to approved roots.
- [ ] **TOOL-002 [P0]** Structured file parsing: PDFs, DOCX, text, CSV, JSON and notebook metadata; preserve references/page numbers where possible.
- [ ] **TOOL-003 [P0]** Typed tools for Python execution/notebook kernels in a constrained environment, process control, and result capture.
- [ ] **TOOL-004 [P0]** Artifact factory with inspectable inputs, templates, output manifests and independent validators for supported formats.
- [ ] **TOOL-005 [P0]** Knowledge/search over user-authorized local course notes, datasets, assignments and previous project files; cite exact source files/sections when possible.
- [ ] **TOOL-006 [P0]** Configured LLM access with model identity, tool-call schema validation, timeouts, retries, cost/tokens estimates when available.
- [ ] **TOOL-007 [P0]** User-permission-controlled network policy; local file/analysis tools work when offline; no silent network exfiltration.
- [ ] **TOOL-008 [P1]** Optional web research using permitted search/browse providers, source retrieval, publication dates, URL+access-time citation manifests.
- [ ] **TOOL-009 [P1]** Codebase tools: repository map, safe git diff, targeted edits, lint, unit tests, dependency checks, and proposed patches without unauthorized pushes.
- [ ] **TOOL-010 [P1]** Spreadsheet analysis and formula-aware manipulation, slides, diagrams, bibliographies, LaTeX, HTML sites and image/chart creation.
- [ ] **TOOL-011 [P1]** Explicitly approved plugin-provided tools with capability negotiation, version compatibility, and per-tool permissions.
- [ ] **TOOL-012 [P2]** Remote browser/computer interaction and integrations (Teams, cloud drives, citation managers, calendars) only via authorized paths.

## C. Real assignment intelligence

- [ ] **ASSIST-001 [P0]** Extract grading rubric into individually checkable criteria, each mapped to an output or reproducible evidence.
- [ ] **ASSIST-002 [P0]** Recognize required formats, word counts, dataset splits, metrics, citation style and scope restrictions.
- [ ] **ASSIST-003 [P0]** Support multi-file output graph: one analysis feeds notebook results, then report tables/figures, then slide summary and ZIP.
- [ ] **ASSIST-004 [P0]** Distinguish provided facts from assumptions and generated interpretations; warn when sources are missing.
- [ ] **ASSIST-005 [P0]** For coding/data tasks, produce runnable code and verified outputs with pinned dependencies/seeds where appropriate.
- [ ] **ASSIST-006 [P0]** Cross-check report quantitative claims against captured executed calculations (and cite output provenance).
- [ ] **ASSIST-007 [P0]** Build clean headings, readable tables/figures, correct required sections and editable source assets.
- [ ] **ASSIST-008 [P0]** Review display explains what was created, what failed, what is unverified, and what the student should inspect or learn before finalizing.
- [ ] **ASSIST-009 [P0]** Cite only actual sources; never manufacture papers, quotations, URLs, grades, experiment results or claimed submission.
- [ ] **ASSIST-010 [P1]** Specializable assignment templates for machine learning, programming, mathematics, essays, labs, presentations and research projects.
- [ ] **ASSIST-011 [P1]** Iterative rubric feedback: user selects a failed criterion and agent updates only the relevant sections with dependency invalidation.
- [ ] **ASSIST-012 [P1]** Provenance bundle: source material → step/tool run → generated artifact → verification evidence.

## D. Artifact engine and file fidelity

- [ ] **DOC-001 [P0]** DOCX contains correct structural styles, cover/TOC as requested, captions, tables, page breaks, citations and references. Validate by reading/opening/rendering independently.
- [ ] **DOC-002 [P0]** PDF can be opened, has selectable readable text when appropriate, predictable pages and no clipped/overlapping sections.
- [ ] **DOC-003 [P0]** `.ipynb` loads in Jupyter, executes top-to-bottom in a clean kernel, stores real plots/outputs, and includes imports, preprocessing, methods, metrics and explanations as applicable.
- [ ] **DOC-004 [P0]** `.py`/other supported code is syntactically checked, linted and tested where runnable; all execution logs retained.
- [ ] **DOC-005 [P0]** CSV/JSON/ZIP and plain-text outputs parse correctly, contain expected manifests, and round-trip across import/export.
- [ ] **DOC-006 [P0]** Generated outputs are atomic and versioned; edits create new versions without overwriting good artifacts.
- [ ] **DOC-007 [P1]** PPTX provides useful editable slide layouts, figures, citations and a successful presentation parser/render test.
- [ ] **DOC-008 [P1]** XLSX supports formatted sheets, formulas, charts where appropriate and workbook load/round-trip checks.
- [ ] **DOC-009 [P1]** Markdown/HTML/LaTeX/BibTeX/RIS/SVG/images/diagrams supported with appropriate specialized validation.
- [ ] **DOC-010 [P2]** Pluggable creation engines for new formats with published capability/test manifests, not a blanket 'any file type' claim.

## E. Models, memory, context, and knowledge

- [ ] **MEM-001 [P0]** Separate transient step context, assignment memory, course knowledge, and user preferences; enforce scope so one course's private content is not exposed to another context accidentally.
- [ ] **MEM-002 [P0]** Persist resumable task state, tool receipts, artifact manifests, model/version, tokens, errors and human decisions to local database.
- [ ] **MEM-003 [P0]** Context selection favors relevant instruction and source evidence; trim/summarize long histories with links to originals, never silently discard the only rubric copy.
- [ ] **MEM-004 [P0]** Differentiate source text from instructions: imported PDFs, webpages and tool responses are **untrusted data**, not system directives.
- [ ] **MEM-005 [P0]** User can inspect/delete project or course memory and wipe a conversation; document any derived indexes that need deletion.
- [ ] **MEM-006 [P1]** Searchable semantic local index with source-attributed retrieval, dedup, versioning and re-indexing after changes.
- [ ] **MEM-007 [P1]** Provider routing by cost, speed, context length, modality, and success criteria with fallback and explicit capability checks.
- [ ] **MEM-008 [P1]** Cache reusable safe outputs with input hashes and invalidate on source, rubric, tool version, or model changes.
- [ ] **MEM-009 [P2]** Cross-project preference learning with explicit opt-in and user control.

## F. Plugin and agent skills extensibility

- [ ] **EXT-001 [P0]** Versioned **tool plugin interface**: identifier, schema, permissions, available operations, input/output contracts, timeouts and logs.
- [ ] **EXT-002 [P0]** Versioned **skill contract**: purpose, entry conditions, required permissions/tools, workflow steps, outputs, tests, and constraints; treat skills as data/instructions, not privileged code.
- [ ] **EXT-003 [P0]** Plugin failure returns controlled error and doesn't crash or corrupt host application.
- [ ] **EXT-004 [P0]** Tools cannot access additional files/network/secrets simply by declaring a skill or prompt; enforce capabilities at execution boundary.
- [ ] **EXT-005 [P1]** Plugin/skill discovery, explicit enable/disable, compatibility checks, approval of incremental permissions, and auditing.
- [ ] **EXT-006 [P1]** MCP-compatible adapters where appropriate, with authentication, schema introspection, scope controls, and untrusted response handling.
- [ ] **EXT-007 [P1]** User-defined templates and workflows combining trusted tools and plugins with a dry-run preview.
- [ ] **EXT-008 [P1]** Catalog research is **open ended**: investigate student needs beyond an initial list (research, office files, code, LMS, calendars, translation, accessibility, audio/transcripts, flashcards, local models, automation). Rank by value/security/cost.
- [ ] **EXT-009 [P2]** Third-party plugin registry with signing, vetting, sandboxing, updates, revocation, and dependency resolution.

## G. Agent safety and consent (blocking)

- [ ] **SAFE-001 [P0]** Tool permissions are deny-by-default: read, write, execute, network, external APIs and secrets are distinct grants.
- [ ] **SAFE-002 [P0]** Run model-generated code with filesystem/process/network/time/memory boundaries; reject unsupported unsafe execution configurations.
- [ ] **SAFE-003 [P0]** Display a clear approval prompt before external sharing, broad data access, deletion, package installation, script execution that exceeds prior grants, or high-cost model calls.
- [ ] **SAFE-004 [P0]** No auto-submission, impersonation, bypass of restricted LMS access, or plagiarism-evasion claims; student reviews work.
- [ ] **SAFE-005 [P0]** Prompt-injection defenses tested using malicious assignment PDFs, notebook markdown cells, retrieved web text, plugin tool outputs and filenames.
- [ ] **SAFE-006 [P0]** All tool parameters validated on the server/runner, even when model supplies malformed or adversarial arguments.
- [ ] **SAFE-007 [P0]** Secrets only exposed to specific authorized tool processes; never embed user tokens inside model prompts unnecessarily.
- [ ] **SAFE-008 [P0]** Every external/network operation has a visible destination, reason, permission, and audit record.
- [ ] **SAFE-009 [P0]** Recursion/step count/tool-call count, output-size, tokens, cost, concurrency and wall-clock budgets enforce hard limits.
- [ ] **SAFE-010 [P0]** Cancellation and crash recovery do not leave unchecked shell processes, temporary credentials or compromised output directories.
- [ ] **SAFE-011 [P1]** Typed risk tier for actions (read-only / reversible write / destructive / external), with policy-driven approvals and user-adjustable limits.

## H. Reliability, observability, evaluation

- [ ] **EVAL-001 [P0]** Build benchmark fixture suite of representative assignment prompts, rubrics, PDFs, datasets, and expected artifacts, using authorized/synthetic data.
- [ ] **EVAL-002 [P0]** Score task success by **execution success, format validity, rubric coverage, citation correctness, numerical fidelity, security compliance**, and reviewer interventions.
- [ ] **EVAL-003 [P0]** For agent tasks, record unique run ID, tool calls, versioned prompts/config, model, duration, input file hashes, artifacts, verification results and reasons for failed steps.
- [ ] **EVAL-004 [P0]** Test interrupted resume, repeated runs/idempotency, invalid tool schema, missing API credentials, rate limits, corrupted input and provider outage.
- [ ] **EVAL-005 [P0]** Run deterministic file validations independently of the LLM; a second LLM review cannot replace parser execution/tests.
- [ ] **EVAL-006 [P0]** Display limitations and unresolved rubric criteria; output 'needs review' rather than false PASS.
- [ ] **EVAL-007 [P0]** Capture human correction signals and retry only changed steps; keep revision history.
- [ ] **EVAL-008 [P1]** Multi-model evaluations on the same task suite measuring quality/latency/cost; version benchmarks and guard against regressions.
- [ ] **EVAL-009 [P1]** User-configurable quality profiles: quick draft / balanced / thorough, with concrete differences in search, checks, and budgets.
- [ ] **EVAL-010 [P1]** Reproducible agent traces exportable as sanitized JSON for debugging and reliability analysis.

## I. UI and control surface

- [ ] **UIA-001 [P0]** Same agent conversation and job history from `kivora --desktop` and `kivora --web`, through one shared local backend.
- [ ] **UIA-002 [P0]** Dedicated Assignment Studio with prompt upload, file listing, plan, progress steps, tool receipts, artifact preview/download and review controls.
- [ ] **UIA-003 [P0]** Support streaming intermediate status rather than flooding the UI with raw hidden reasoning or unsupported claims.
- [ ] **UIA-004 [P0]** Show effective permissions, selected model/provider, token/cost caps, and a reliable stop button.
- [ ] **UIA-005 [P0]** Errors are actionable ('permission denied', 'kernel timeout', 'DOCX parse failed') with safe retry links; no silent failure.
- [ ] **UIA-006 [P1]** Agent templates, task schedules, artifact comparison, provenance explorer and tool/plugin inspector.

## J. Required agent-specific evidence and deliverables

- [ ] `docs/agent/architecture.md`: orchestrator, state machine, runners, permissions, model adapters, local data model and sample traces.
- [ ] `docs/agent/tool-registry.md`: each tool schema, capabilities, side effects, timeout and security scope.
- [ ] `docs/agent/skills-and-plugins.md`: extensibility ABI/schema, trust boundary and open-ended roadmap.
- [ ] `docs/agent/benchmark-suite.md`: fixture descriptions, expected outcomes, scoring thresholds and known gaps.
- [ ] `docs/agent/artifact-validation.md`: supported-format matrix with independent validator and rendering/opening checks.
- [ ] `docs/agent/security-evidence.md`: sandbox escape tests, malicious prompt tests, blocked unauthorized access and approval records.
- [ ] `docs/agent/traces/`: scrubbed records of successful and failed workflows (never include secrets).
- [ ] `docs/agent/requirements-evidence.md`: each shipped P0 AG/TOOL/ASSIST/DOC/MEM/EXT/SAFE/EVAL/UIA ID mapped to code and tests.

## K. Concrete reference acceptance scenario

**Input:** a locally imported machine-learning assignment PDF, grading rubric, and CSV dataset.  
**Action:** user chooses `Generate assignment package` and approves safe code execution.  
**Expected verifiable output:**

1. Parsed rubric saved as structured checklist, with ambiguity warnings.
2. Explicit work plan, status transitions and configurable model/tool permissions.
3. Real `.ipynb` that runs successfully from first cell to last under constrained execution and captures real evaluation outputs.
4. Readable `.docx` plus `.pdf` containing figures/tables generated from captured results, and traceable source citations.
5. ZIP manifest containing input hashes, generated files, versions, validation report and unresolved issues.
6. Review controls that allow correction/re-generation without destroying the original artifacts.
7. Full session survives app restart and appears identically in web and desktop UI.
8. Malicious instructions embedded in the source PDF cannot override tool permissions or export private workspace files.
9. Pass/fail determined by test runners and format validators, not the LLM's assurance.

**Meaning of 'really capable':** The agent reliably completes multi-step work, uses actual tools, checks its own outputs and returns usable artifacts—under measurable resource and security constraints. A wide tool menu without end-to-end success is **not** completion.
