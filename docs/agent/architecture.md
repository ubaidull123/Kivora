# Kivora Agent Architecture (Rebuild Master Spec)

This document describes the rebuilt AI Agent architecture in Kivora, governed by `cogstone-planning-pack/KIVORA_AGENT_REBUILD_MASTER_SPEC.md`. Kivora is an offline-first, single-user academic & engineering AI workspace orchestrating durable, verified real work using **Deep Agents** and **LangGraph**.

## Architectural Principles

1. **One Unified Runtime**: Powered by Deep Agents (`create_deep_agent`), LangGraph checkpoints (`SqliteSaver`), and structured middleware (`TodoListMiddleware`).
2. **Strict Scoping**: All filesystem operations are mediated by `PermissionPolicy` and `ScopedFilesystemBackend` (no raw OS or un-scoped access).
3. **Verified Deliverables**: Deliverables are produced by format-specific generators (`ArtifactStudio`), verified with deterministic parsers, and inspected through `VisualQAPipeline`.
4. **Resilient Diagnostics**: Provider outages and rate limits are classified into typed `AgentFailure` records with actionable resolution advice.
5. **Zero Data Loss**: Database migrations preserve all existing user data across courses, notes, assignments, chat runs, tool receipts, grants, and memories.

## System Surfaces

| Surface | Description | Module Location |
|---|---|---|
| **Ask Mode** | Read-only contextual Q&A over courses, notes, and attachments via workspace search; zero write tools. | `src/kivora/services/chat.py` |
| **Work Mode** | Full Deep Agents loop with LangGraph checkpointer, progressive skills, scoped filesystem tools, and human-in-the-loop approvals for side effects. | `src/kivora/agent/runtime.py`, `src/kivora/agent/config.py` |
| **Plan Studio** | Structured execution plans with dependency steps, bounded retry budgets, rubric tracking, and verified artifact packaging. | `src/kivora/services/plans.py`, `src/kivora/services/packaging.py` |
| **Execution Gateway** | Safe sandbox gateway for Python test suites, calculations, and data workflows with capability detection and probe prevention. | `src/kivora/agent/execution/gateway.py` |
| **Artifact Studio** | Format-specific artifact generation (PDF, DOCX, PPTX, XLSX, IPYNB) with structural validation and visual quality assurance. | `src/kivora/artifacts/studio.py`, `src/kivora/artifacts/visual_qa.py` |
| **Learning Hub** | Citation-verified flashcards, quizzes, SM-2 spaced repetition scheduling, and failure-isolated trusted plugins. | `src/kivora/agent/learning/service.py`, `src/kivora/agent/learning/plugins.py` |

## Work-Mode Execution Lifecycle

```
User Message (with optional client_request_id for idempotency)
   │
   ▼
ChatRun (queued → running) ──► Replay journal (run_events) via SSE
   │
   ▼
Deep Agent Loop (LangGraph thread: kivora-agent-{conv_id}-{run_id})
   │
   ├─► Workspace Knowledge: workspace_overview, search_knowledge, get_assignment
   ├─► Scoped Filesystem: list_workspace_files, read_file, write_file (gated)
   ├─► Execution: execute_code (gated, sandboxed)
   ├─► Artifacts: create_artifact (gated, studio-rendered, visual QA)
   ├─► Learning: generate_flashcards, generate_quiz (source-cited)
   └─► Structured Plans: create_plan, get_plan, update_plan_step
   │
   ▼
Awaiting Approval (interrupt_on write tools) ──► approve/reject ──► resume thread
   │
   ▼
Completed (message_final, tool_receipts) | Failed (AgentFailure) | Cancelled
```

## Progressive Skills & Subagent Architecture

The agent loads capabilities on demand rather than bloating the system prompt. Eight first-party skills reside in `src/kivora/agent/skills/`:
- `academic-paper`: Multipage research drafting with formulas and citations.
- `slides-presentation`: 8-12 slide presentation decks with diverse layouts and presenter notes.
- `data-analysis`: CSV processing, statistics, and verifiable Jupyter notebooks.
- `spreadsheet-modeling`: Multi-sheet financial/engineering workbooks with active Excel formulas.
- `study-prep`: Citation-backed flashcard decks and quizzes with SM-2 spaced repetition.
- `assignment-breakdown`: Rubric extraction and dependency-aware step planning.
- `web-research`: Synthesizes uploaded materials and notes without external leaks.
- `code-sandbox`: Safe computation and testing via the execution gateway.

Subagents (`src/kivora/agent/subagents.py`) inherit strictly equal or narrower permissions from the root agent (`inherit_policy`).

## Database Schema & Migrations

- `0012_agent_run_journal.py`:
  - `run_events`: Replayable event journal storing sequence numbers, event types (`run_started`, `tool_call_start`, `tool_call_end`, `message_delta`, `message_final`), and payloads.
  - `tool_receipts`: Idempotent tool execution receipts capturing tool names, call hashes, side-effect classifications, and timestamps.
  - `chat_runs.client_request_id`: Client-supplied idempotency key preventing duplicate runs on UI double clicks or network retries.
- `0013_workspace_intelligence_grants.py`:
  - `permission_grants`: Explicit permission records for host paths and scopes (`READ`, `WRITE`).
  - `source_refs`: Fine-grained source citations tracking target IDs, pages, and section identifiers.
  - `agent_memories`: Durable persistent user preferences, project facts, and working guidelines.

## Execution Security & Threat Model

- **SecurityProbeDetector** (`src/kivora/agent/execution/security.py`):
  - Traps directory traversal (`..`, Windows backslash variations).
  - Traps sensitive host paths (`/etc/passwd`, `~/.ssh`, `id_rsa`, `.env`, AWS credentials).
  - Traps network requests when `network_enabled=False` (`socket`, `requests`, `urllib`, `httpx`).
  - Traps environment probing (`os.environ[...]`).
- **Environment Scrubbing**: Execution environments are scrubbed of all host secrets and credentials.
- **Fail-Closed Sandbox**: On hosts lacking container virtualization (e.g. Darwin without Docker), `UnavailableRunner` safely refuses code execution, returning a typed status rather than risking host compromise.

## Verification & Deliverable Quality

- **Structural Validation**: Every generated document is validated by opening and parsing it with real library parsers (`python-docx`, `python-pptx`, `openpyxl`, `nbformat`, `pypdf`).
- **Visual QA Pipeline**: Renders or scans layouts for blank pages, font size floors (minimum 10 pt), empty slides, or text truncation.
- **15-Scenario Evaluation Harness**: Complete benchmark suite (`scripts/run_benchmarks.py`) exercising every specification requirement with 100% pass rate.
