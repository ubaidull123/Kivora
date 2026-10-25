# Agent architecture (Phase 15)

This document describes the agent that ships in Kivora 0.1.0 / Phase 15. It is
deliberately narrow: one local user, one optional OpenAI-compatible provider,
and a fixed set of built-in tools. It is not a general-purpose chatbot.

## Surfaces

| Surface | What it does | Where |
| --- | --- | --- |
| Ask mode | Read-only answers over selected workspace context (a note, assignment, course, or the workspace overview). No tools, no writes. | `services/chat.py` `mode == "ask"` |
| Work mode | A LangGraph/Deep-Agents loop with built-in tools; writes require an explicit approval interrupt, unless the approved plan already declared that deliverable. | `agent/runtime.py`, `agent/config.py` |
| One-shot tasks | Summaries, checklist breakdowns, artifact planning, and plan extraction, each with quotas and an audit run. | `services/agents.py` |
| Plan execution | The user approves a structured plan once; the Studio runs each step, executes notebooks in the WASM sandbox, records evidence, and packages the verified files. The Agent never sets rubric verdicts. | `services/plans.py`, `services/execution.py`, `services/packaging.py` |

## Work-mode state machine

```
user message
   │
   ▼
ChatRun (queued → running) ── streamed SSE events (typed, replayable)
   │
   ▼
Deep agent loop (LangGraph, per-run checkpoint thread)
   │   ├─ list_workspace_files / read_file / read_note / get_assignment
   │   ├─ search_workspace
   │   ├─ create_artifact ──┐
   │   ├─ summarize_note ───┤ approvals interrupt the graph
   │   └─ breakdown_assignment ─┘
   ▼
awaiting_approval ── approve/reject ── resume from checkpoint
   │
   ▼
completed | failed | cancelled | interrupted
```

- **Per-run checkpoint threads.** Each run gets its own LangGraph thread
  (`kivora-agent-{conversation}-{run}`); finished threads are deleted, so
  retries cannot replay stale history and the checkpoint file does not grow
  unbounded.
- **Resume after approval** continues the same thread and carries the tool
  calls already spent (`guard_calls`), so the budget cannot be reset by
  approving.
- **Crash recovery.** Runs left active at startup are marked `interrupted`;
  nothing is silently retried.
- **Serialized starts.** Limits and the one-active-run rule are checked and
  inserted under a lock, so a double click cannot start two runs.

## Budgets (all enforced server-side)

| Budget | Default | Where |
| --- | --- | --- |
| Chat runs per minute | 10 | `settings.json` `chat_per_minute` |
| Work tool calls per run | 8 (resumes keep spent calls) | `settings.json` `agent_tool_call_limit` |
| Work wall clock | 180 s | `settings.json` `agent_wall_seconds` |
| LangGraph recursion | 36 | `settings.json` `agent_recursion_limit` |
| Remaining daily tokens | `daily_token_cap` − usage | `services/chat.py` `_daily_tokens_remaining` |
| Per-task quotas | summary 5/min, breakdown 3/min, plan 5/min, create 2/min + 20/day | `core/config.py` |
| Extraction | 24k chars, 20 s, 150 MB uncompressed cap | `services/ingestion.py` |
| Sandbox | 120 s, 40k output chars, worker killed on timeout | `web/src/lib/sandbox/runner.ts` |

## Model access

- One optional OpenAI-compatible connection (`provider`, `base_url`, model,
  key in the OS keychain). Up to five pinned chat models share it.
- A saved API key does **not** follow the user to a different provider host:
  changing the host clears it, and the connection test refuses to send it to a
  new endpoint.
- Structured extraction never streams (a streaming context would break
  `with_structured_output`), and Work runs request at least 4096 output
  tokens regardless of a lower general setting.

## Data model (agent-relevant)

| Table | Purpose |
| --- | --- |
| `chat_conversations`, `chat_messages`, `chat_runs` | Conversations, per-message statuses, run events/usage/outcome |
| `agent_runs` | One-shot task audit (type, prompt hash, provider, model, tokens, duration, outcome) |
| `work_plans`, `plan_steps`, `rubric_criteria` | Structured plans, dependency-aware steps with verification, mapped rubric checks |
| `artifacts` | Every generated file, including executed notebooks, with checksums and validation |
| `attachments` | Uploaded files with targets (note/course/assignment) and SHA-256 |

## Local-only security posture

- The HTTP API answers only loopback Hosts and refuses cross-site
  state-changing requests (DNS-rebinding and CSRF defense).
- Generated code runs only in the WASM sandbox worker; the worker's own CSP
  (`connect-src 'none'`) is the enforced network boundary.
- Provider secrets never enter prompts, the database, or logs; provider
  errors and prompts pass through redaction.
