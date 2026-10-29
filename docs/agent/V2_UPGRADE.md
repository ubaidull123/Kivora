# Agent upgrade — audit and first implementation pass

Branch: `feat/agent-intelligence`. Intended for v2; nothing here is released.

## 1. What exists today

```
POST /api/agent/conversations/{id}/messages  (mode: ask | work)
        │
        ├── Ask ────────────────────────────────────────────────────────────
        │   ChatService.resolve_context()
        │     workspace | course | assignment | note + attachments
        │     query-scored chunks, 8k file budget, ≤3 chunks/file, redacted
        │   one streaming model call, no tools
        │
        └── Work ───────────────────────────────────────────────────────────
            WorkAgentRuntime (LangGraph + deepagents `create_deep_agent`)
              tools: ToolRegistry.build_tools()  ← 34 typed tools
              middleware: TodoListMiddleware
              checkpointer: SqliteSaver, one thread per run
              interrupt_on: create_artifact, update_note, write_file,
                            edit_file, move_file, create_plan, execute_code …
              ToolLoopGuard      ≤8 calls, duplicate-call refusal
              ReceiptStore       write idempotency across resumes
              PermissionPolicy + ScopedFilesystemBackend
              ExecutionGateway   sandboxed code (unavailable without Docker)
              plan_scope         approved plan pre-authorises its deliverables
```

Supporting pieces: `agent/errors.py` (failure taxonomy), `agent/memory.py`
(durable memories + workspace index), `agent/skills`, `agent/learning`
(plugins), `agent/evaluation` (15 deterministic benchmarks).

### Classification

| Area | State |
|---|---|
| Approvals, receipts, loop guard, path scoping | implemented, reliable |
| Run persistence / resume / recovery | implemented, reliable |
| Ask mode context retrieval (scored, bounded) | implemented, reliable |
| Artifact generation + adapter validation | implemented, reliable |
| Evaluation harness (15 scenarios) | implemented, all passing |
| Tool menu | implemented, but **34 tools on every request** |
| Plan-step verification | implemented, but **hardcoded `ok: true`** |
| Context packing | implemented, but **no duplicate suppression** |
| Provider capability routing | missing (deferred, see §7) |
| Cheap-model structured output / repair | partially: validation exists, no repair loop (deferred) |

## 2. Measured baseline

`uv run python scripts/run_benchmarks.py` → **15/15 PASS**, ~0.5 s total.

Tool surface (`uv run python scripts/measure_agent_tooling.py`):

```
Registry tools: 34 | all schemas ≈ 20,523 chars (≈5,130 tokens)
```

That schema block is paid on **every** Work model call, before the user's
request, context, or history.

## 3. Changes in this pass

### 3.1 Task-scoped tool menu — `agent/tool_selection.py`

Deterministic reading of the request (no model call) into tool groups:
read-only evidence tools are always present; artifact, quiz, code, plan, note
edit, filesystem, memory, skills and plugin groups are added by explicit
signals; context (open note/assignment) and attachments contribute too.

- Approval policy, receipts, loop guard and sandbox are unchanged — selection
  shapes the prompt, it is not a permission boundary.
- A resumed run (no request text) binds **all** tools: an approved call must
  never be silently unavailable. This was caught by existing tests.
- If a selection matches nothing in the registry, the full menu is used.
- `KIVORA_AGENT_TOOL_SELECTION=0` restores the old behaviour.

**Before / after** (schema characters per request):

| Request | Profile | Tools | Chars | Saved |
|---|---|---:|---:|---:|
| question | default | 17 | 10,766 | 9,757 |
| DOCX report | artifact | 14 | 7,788 | 12,735 |
| flashcards + quiz | quiz | 15 | 9,294 | 11,229 |
| CSV analysis | code | 14 | 7,478 | 13,045 |
| study plan | plan | 16 | 9,756 | 10,767 |
| note rewrite | note_write | 16 | 8,149 | 12,374 |

Average **11,651 fewer characters (~2,900 tokens) per Work request**, and 34
tool choices reduced to 14–17.

### 3.2 Honest plan-step verification — `services/chat.py`

`PlanService` refuses to mark a step `done` without `verification.ok is True`,
but `_complete_plan_step` passed `ok: True` unconditionally while the real
verdict sat unused in `validation_ok`. A failed artifact therefore completed
the step and reported success.

Now the adapter's `validation.ok` decides: passing → `done`; failing →
`failed`, with the first five validation errors recorded in
`verification.validation_errors` and a detail string naming what broke.

### 3.3 Artifact verdict for the model — `agent/tool_registry.py`

`create_artifact` returned the raw validation blob. Cheap models read a
returned id as success. The result now carries:

- `verified: true|false` (fails closed when validation is missing or malformed)
- `validation_errors: [...]` (bounded to five)
- a `notice` instructing the model to disclose the failure instead of
  claiming success

### 3.4 Context de-duplication — `services/chat.py`

The same passage often appears in a duplicate upload or a copied reading.
Retrieval now fingerprints each chunk (lower-cased, whitespace-collapsed,
first 400 chars) and sends it once, keeping both file headers so provenance
survives.

### 3.5 Grounding instruction — Ask prompt

Ask mode now asks for the note or file the answer relies on, and for an
explicit "this is missing from the context" instead of a guess.

## 4. Changed files

| File | Purpose |
|---|---|
| `src/kivora/agent/tool_selection.py` (new) | deterministic tool groups, profile, rollback switch |
| `src/kivora/agent/runtime.py` | apply selection; never restrict a resume; record `tool_profile` / `tools_bound` in the run result |
| `src/kivora/agent/tool_registry.py` | `artifact_verdict()` and the richer `create_artifact` result |
| `src/kivora/services/chat.py` | plan-step verification from adapter output; duplicate-passage suppression; Ask grounding line |
| `scripts/measure_agent_tooling.py` (new) | reproducible prompt-cost measurement |
| `tests/test_agent_tool_selection.py` (new) | 19 selection cases, incl. the assignment-context regression |
| `tests/test_artifact_verification.py` (new) | verdict fails closed, errors bounded |
| `tests/test_chat_context.py` (new) | duplicate passages once, distinct passages kept |

## 5. Verification

- Full suite: `uv run pytest --ignore=tests/e2e` — passing.
- Benchmarks: **15/15 PASS** after the changes.
- `ruff` and `pyright`: clean.
- Existing approval, resume, receipt and plan tests all pass unchanged; the
  three that first failed here (note update, code execution, plan deliverable)
  exposed the resume-restriction bug and are now regression coverage.

## 6. Compatibility

- No schema, route or stored-data changes. Existing conversations, plans,
  artifacts and receipts are untouched.
- Tool selection is additive and reversible at runtime.
- Ask mode keeps the same single-call shape; only prompt wording changed.

## 7. Deliberately deferred

| Idea | Why not yet |
|---|---|
| Provider/model capability profiles and routing | Needs real provider matrices and failure data; speculative routing adds calls without measured benefit |
| Structured-output repair loop for cheap models | The harness has no live-model fixtures; designing repair without measurements would be guesswork |
| Memory consolidation / preference inference | Product decision with privacy weight; current memory is explicit and inspectable |
| Automatic plan generation for every task | The existing plan flow is user-approved; auto-planning would change the consent model |
| Multi-agent subagents | Not justified by any measured failure |

## 8. Suggested next steps

1. **Record live-model baselines** (two cheap providers, same 10 tasks) so the
   next changes have a quality delta, not just a prompt-cost delta.
2. **Prompt budget accounting**: log `tool_profile`, schema chars, context
   chars and tokens per run (half of that already lands in `result_json`).
3. **Repair loop for malformed tool arguments**, bounded to one retry, using
   the validation error as feedback.
4. **Capability profiles** once (1) exists: only route when a measured failure
   repeats.
5. **Artifact auto-repair** for the two most common adapter failures — empty
   document body and missing title — before considering model-based review.

---

# Cost with the user's own key

`uv run python scripts/estimate_agent_cost.py` measures the pieces that leave
the app. Tokens are estimated at 4 characters per token.

## What one request contains

| Piece | Size |
|---|---|
| Ask system prompt | ≈ 1,100 chars |
| Work system prompt | ≈ 2,369 chars |
| Tool schemas, all 34 | ≈ 20,523 chars |
| Tool schemas, scoped (question / report) | ≈ 10,766 / 7,788 chars |
| Context ceiling | 12,000 chars |
| History ceiling | 20,000 chars (last 20 messages) |

## What that costs

- **Ask question:** ≈ **1,800 input tokens** (system + a typical 4k-char note
    + short history), plus 250–600 output tokens. At an illustrative
    $0.15/M input rate that is about **$0.0003**.
- **Work run with 8 tool rounds:** ≈ **38,900 input tokens** scoped, versus
  ≈ **64,400** before this pass — **40% less**. The saving compounds because
  every tool round re-sends the transcript, including the tool schemas.
- Tool results are now compact JSON (≈9% smaller each), and they accumulate
  across rounds.

## Why the prefix matters

The system prompt and tool definitions form a stable prefix that most hosted
providers cache and bill at a reduced rate. Scoping the tool menu makes that
prefix both smaller and more likely to stay identical between calls, so cached
runs see a larger benefit than the raw per-call numbers suggest.

## What still dominates

1. **Long conversations** — history is capped at 20k chars, which is the
   biggest single block once a chat has 20+ messages. Conversation summaries
   exist; wiring them into the prompt for older messages is the next win.
2. **Large notes in context** — the 12k-char context ceiling is generous. A
   relevance-filtered slice would cut typical questions further.
3. **Tool round count** — the tool budget is 8 calls. Each is a full prompt.
   A cheap-model-specific budget of 5–6 would cut cost at some capability risk.

## Honest caveat

These are token counts of the strings the app builds, not billed invoices.
Real cost depends on the provider's price, its cache behaviour, and the actual
number of rounds a model takes. The estimate is useful for comparing versions;
it is not a promise about a specific bill.

---

# Settings stability and own-key usage

Two bugs surfaced while testing the branch in the app.

## Saving one AI setting reset the rest

`AIConfigUpdate` carries a default for every field, and `update_config` merged
`model_dump()` whole. Editing the temperature therefore wrote back
`provider="openai"`, `base_url=""`, `create_per_day=20`,
`daily_token_cap=100_000` and so on. The patch now contains only fields the
caller actually sent (`model_fields_set`), and the starter-key model check and
key-clearing host check only run when their field was included.

## Local quotas blocked people paying with their own key

`ChatService._check_limits` and four duplicated blocks in `AgentService`
enforced `chat_per_minute`, `summary/breakdown/plan/create_per_minute`,
`create_per_day` and `daily_token_cap` regardless of whose key was in use.
Those quotas exist to protect Kivora's hosted starter proxy; on a personal
key the student pays the provider directly.

- `_quotas_apply()` (agents) and a matching early return in chat skip every
  local quota when the stored key is a personal key. Behaviour is unchanged
  for the starter trial.
- The agent's own bounds still apply: 8 tool calls, recursion limit, wall
  clock, and approval interrupts.

## A warning instead of a wall

`ConfigOut.ai` now carries `input_tokens_today`, `output_tokens_today` and
`usage_notice`. Above `USAGE_NOTICE_TOKENS` (1.5M) on a personal key the
notice says how much has been used and that nothing is being blocked. It is
shown as a dismissible, once-a-day banner in Chat and Settings.

## Error message that names the field

The API wrapped every validation failure as "Some settings are out of range",
hiding the reason. The client now shows `detail.errors[0].message`, e.g.
"Free starter access only allows free models (:free or openrouter/free)."

## Tests

`tests/test_ai_usage.py` covers: partial update preserves other fields,
personal key is never rate-limited, starter key still is, usage notice appears
above the threshold and stays silent below it and on the trial, and editing a
setting does not delete the stored key.
