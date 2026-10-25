# Tool registry (Phase 15)

Every tool is built in-process by the Work runtime (`agent/runtime.py`) and
validated by the service layer. There is no dynamic tool loading and no
third-party plugin path in 0.1.0 (the v1 non-goal is recorded in
`docs/DECISIONS.md`).

| Tool | Permission | Side effects | Approval | Bounds | Tests |
| --- | --- | --- | --- | --- | --- |
| `search_workspace(query, limit)` | read | none | no | limit 1–20; FTS5 + substring fallback | `test_chat.py::test_work_uses_deep_agents_tool_loop`, `test_search.py` |
| `read_note(note_id)` | read | none | no | body capped 12k chars, secrets redacted | `test_chat.py` (tool loop), `test_notes.py` |
| `get_assignment(assignment_id)` | read | none | no | redacted text | `test_chat.py` |
| `list_workspace_files()` | read | none | no | 100 entries per source type; names redacted | `test_ingestion.py` (tool surface) |
| `read_file(source_type, source_id)` | read | none | no | 24k chars, 20 s, zip-bomb cap; untrusted-data notice | `test_ingestion.py` |
| `create_artifact(request, format, …)` | write | creates a validated file | **yes** | formats from the registry; validator gates the write; `allow_fallback=False` | `test_chat.py::test_work_artifact_requires_approval_and_resumes`, `test_agent_tasks.py` |
| `summarize_note(note_id)` | write | updates a note summary | **yes** | 3 bullets; `allow_fallback=False` | `test_agents.py`, `test_chat.py` |
| `breakdown_assignment(assignment_id)` | write | appends checklist steps | **yes** | 3–7 steps, deduplicated | `test_agents.py`, `test_chat.py` |

## Approval contract

- Approval requests carry the full action arguments (up to 30k chars), so a
  person can read the whole document before approving it.
- Rejections are final for that attempt; the agent is told not to retry.
- The tool budget counts calls made before and after a resume.

## Task endpoints (not agent tools)

| Endpoint | Purpose | Quotas |
| --- | --- | --- |
| `POST /api/agents/summarize` | note summary | `summary_per_minute` |
| `POST /api/agents/breakdown` | checklist breakdown | `breakdown_per_minute` |
| `POST /api/agents/create` | artifact planning | `create_per_minute` / `create_per_day` |
| `POST /api/agents/plan/extract` | structured plan from brief + files | `plan_per_minute` |
| `POST /api/executions` | record an executed notebook (backend re-derives evidence) | — |

## Plan API

`/api/plans` with create/get/patch/delete, `PUT /steps` (targeted replanning),
`PATCH /steps/{id}`, `POST /transition`, `POST /steps/{id}/status`,
`POST /rubric/{id}`, and `POST /package`. The service owns the transition
matrix; illegal moves return 409, invalid content 422.

Steps may declare `deliverable_path` and `deliverable_format`. A Work message
carrying `plan_step_id` runs inside that plan's scope: only the declared
formats are pre-approved. A step completes from validator evidence for
documents, from an execution record for notebooks, and never from a claim.
The package endpoint builds a neutral ZIP (files + `manifest.json` with hashes,
validation, rubric verdicts, and unresolved items) from verified artifacts
only. Completing a plan requires every step done/skipped and every rubric
criterion to have a `met`/`unmet` verdict.
