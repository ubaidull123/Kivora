# ADR-001 — Agent rebuild: boundaries, mapping and deviations

Status: accepted (Gate 0). Source contract:
`cogstone-planning-pack/KIVORA_AGENT_REBUILD_MASTER_SPEC.md`.
Decision log: every deviation from the spec is listed in "Decisions" below.

## Context (verified against the repository, not the spec's claims)

- One Deep Agents runtime already exists: `agent/runtime.py` (`WorkAgentRuntime`)
  builds it through `agent/config.py::build_work_agent` (`create_deep_agent`,
  `StateBackend`, `TodoListMiddleware`, `interrupt_on` for write tools) with a
  `SqliteSaver` checkpointer at `agent-checkpoints.sqlite3`.
- Pinned SDKs (`pip metadata`, 2026-10-26): deepagents 0.7.30, langgraph 1.2.16,
  langchain 1.4.7, langchain-core 1.7.0, langchain-openai 1.7.2,
  langgraph-checkpoint-sqlite 3.1.2, fastapi 0.152.0, SQLAlchemy 2.1.5.
- Application DB (Alembic head `0011_plan_deliverables`): `chat_conversations`,
  `chat_messages`, `chat_runs`, `agent_runs`, `work_plans`, `plan_steps`,
  `rubric_criteria`, `artifacts`, `attachments`, notes/assignments/courses + FTS.
- Routes: `api/routes/agent_chat.py` (`/api/agent/...`), `agents.py`, `plans.py`,
  `executions.py`, `artifacts.py`, `attachments.py`.
- Host tooling found on the dev machine: **no** LibreOffice (`soffice`), Typst,
  Docker/Podman or poppler. This limits Gates 4 and 5 (see Limitations).

## Observed failure (Gate 0)

Work run → OpenRouter `429` → `langchain_openai` re-raised
`OpenAIRateLimitError` → fell through to the catch-all in
`ChatService.execute_run` → stored `error_code=internal_error`, message "The Agent
failed unexpectedly. Check the local log." The Ask path hid the same class of
error behind "The provider stopped before the reply was complete." (`from None`).
Evidence: `.kivora-data/logs/kivora.log` (3 identical tracebacks, 2026-10-26
19:36–19:41) and `chat_runs` rows with `error_code=internal_error`.
Root cause: no classification of provider exceptions; one OpenAI-client retry
after ~0.5 s was too short for a shared-pool 429.

## Module ownership map (spec → actual path)

| Spec module | Actual location | State |
| --- | --- | --- |
| `agent/runtime.py` | `agent/runtime.py` | exists (sole Deep Agents constructor path) |
| `agent/session_service.py` | `services/chat.py` (`ChatService`) + `services/chat_runs.py` | exists in service layer; kept there to avoid a rewrite |
| `agent/model_registry.py` | `ai/provider.py`, `core/config.py` (`chat_models`), `core/secrets.py` | exists, spread out |
| `agent/tool_registry.py` | `agent/runtime.py::_build_tools`, `services/chat.py::TOOL_CATALOGUE` | exists, in-runtime |
| `agent/policy.py` | `agent/config.py::INTERRUPT_ON`, `agent/guard.py` | partial (approvals + loop guard only) |
| `agent/errors.py` (§11) | `agent/errors.py` | **new, Gate 0** |
| `agent/event_adapter.py` | `agent/event_adapter.py` | Gate 1 |
| `agent/backends.py`, `agent/memory.py`, `agent/skills/` | — | Gates 2–3 |
| `agent/execution/` | — | Gate 4 |
| `artifacts/` | `artifacts/` | exists; Gate 5 |
| `api/agent/` | `api/routes/agent_chat.py` | exists (thin) |
| `ui/agent/` | `web/src/routes/Assistant.tsx` | exists; redesign pending |

## Decisions

1. **Keep `ChatService` as the session service.** Splitting a 1.7k-line working
   module into `agent/session_service.py` is risk without behavior change; new
   lifecycle logic goes in small `agent/` modules it calls.
2. **Error categories** = spec §11 list **plus** `provider_model_unavailable`,
   `provider_unavailable`, `context_length`. The real logs show a retired model
   (404), upstream 5xx and context overflow need different advice than the
   spec's catalogue allows.
3. **Legacy `error_code` values stay for legacy paths** (e.g. `ai_disabled`,
   `invalid_chat_request`) so stored data and existing clients keep working;
   every failure additionally carries `result.failure` (category, next step,
   recoverable, trace id). Exceptions classified from the wild use the category
   as `error_code`.
4. **Diagnostics** are JSON Lines at `<data>/logs/agent-diagnostics.jsonl`
   (redacted with `ai.provider.redact`, size-rotated at 5 MB), keyed by
   `trace_id`. The UI shows only the safe subset.
5. **Provider retries**: OpenAI client `max_retries` 1 → 3 (exponential backoff,
   honours `Retry-After`). Retries are inside one model call; no tool side effects
   are repeated.

## Limitations (unresolved, stated up front)

- No container/VM runtime on this machine → Gate 4 can only prove the
  *unavailable* state locally, not a strong sandbox run (the existing Pyodide
  WASM worker is a browser-side sandbox and is documented separately).
- No LibreOffice/Typst/poppler → DOCX/PPTX → image rendering for visual QA needs
  an installed renderer; Gate 5 will detect it and report "visual QA
  unavailable" rather than claim a pass if it is missing.
- Pyright cannot resolve the venv in this environment (pre-existing); Ruff and
  pytest are the enforced checks.
