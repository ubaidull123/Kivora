# Phase 14.5 — Agent workspace refinement

Status: **in progress** (started 2026-10-22).

This refinement phase lands before Phase 15 release certification. It replaces
the task-form Assistant in the Library navigation with a persistent, streaming
Agent workspace. The international-PDF item B-054 remains open for a later
phase.

## Scope

| ID | Item | Priority |
| --- | --- | --- |
| B-069 | Persistent conversations, streamed replies, cancel/recover, and chat history | P0 |
| B-070 | Ask/Work modes with real built-in Kivora tools and visible activity | P0 |
| B-071 | Simple 1–5 pinned chat-model configuration | P0 |
| B-072 | Conversation search, rename, archive, and delete | P1 |
| B-079 | Generated files carry no product branding (metadata, footers, fallback text, Creator defaults) | P1 |
| B-073 | External MCP/plugin integration manager | Deferred — conflicts with the current v1 non-goal |
| B-074 | Multiple provider connections with per-connection credentials | Deferred |
| B-075 | Chat attachment picking beyond note/course/assignment context | Deferred |
| B-076 | Provider model discovery | Deferred; manual model IDs remain |
| B-077 | Guaranteed upstream request abort | Deferred; local cancellation is implemented |
| B-078 | Conversations in portable JSON export | Deferred; full SQLite backup includes them |

## Repo-specific implementation map

| Concern | Existing component to reuse |
| --- | --- |
| Navigation | `web/src/components/AppShell.tsx` Library group and top-bar Assistant link |
| Assistant entry point | `/assistant` route in `web/src/App.tsx`; page is replaced, URL stays compatible |
| Streaming transport | Existing SSE task route and `streamAgentTask` parser; a typed chat run stream is added beside it |
| Background work | `AgentTaskRegistry` pattern in `src/kivora/services/agent_tasks.py` |
| Provider/key storage | `AIConfig`, `build_model`, and OS keychain helpers in `ai/provider.py` and `core/secrets.py` |
| Real tools | `SearchService`, `AgentService` summarize/breakdown/create, and artifact metadata |
| Persistence | SQLAlchemy models + Alembic; a new migration adds chat tables |
| Safe rendering | Existing sanitized `MarkdownView`; chat adds copyable code blocks |
| Visual system | Existing semantic tokens, Card/Button/Field components, compact density, responsive shell |

## Architecture decisions

- **Single local user.** Kivora has no accounts or remote server. Conversation
  ownership is the local workspace. No owner IDs are introduced.
- **One provider connection, up to five chat models.** The existing keychain
  entry and provider/base URL are shared. Pinned models only select different
  model IDs from that connection. This is the documented first-release limit
  (B-074).
- **Ask is read-only.** It can use explicitly selected workspace context, but it
  has no write tools.
- **Work executes one real capability per turn.** The model proposes a short
  plan and selects a listed built-in action; Kivora validates the action and
  executes the existing service. Actions are workspace search, artifact
  creation, note summary, and assignment checklist breakdown. Destructive
  actions, external sharing, shell execution, and deletes are excluded.
- **External integrations are not simulated.** The current product non-goal
  forbids third-party plugin installation. The Settings panel will list the
  built-in capabilities and their permissions honestly; external MCP/plugin
  management is deferred until a product decision changes that non-goal.
- **Typed SSE events.** Chat streams use `message_started`, `message_delta`,
  `status_changed`, `tool_started`, `tool_progress`, `tool_completed`,
  `tool_failed`, `artifact_created`, `usage_updated`, `message_completed`,
  `message_failed`, and `generation_cancelled`.
- **No chain-of-thought.** Only plans, statuses, tool receipts, and final text
  are shown or stored.
- **Truthful recovery.** Runs left active when the app exits are marked
  interrupted on the next start; partial text is preserved and retry is safe.

## Security and limits

- Provider secrets stay in the OS credential manager and are never returned.
- Workspace context is redacted and wrapped as untrusted data in prompts.
- Conversation content is rendered through sanitized Markdown.
- Chat runs have bounded prompt/history size, tool output size, and one active
  run per conversation.
- Conversation delete is soft-delete; full backup preserves all chat rows.
- Chat conversations are not yet in metadata-only JSON export (B-078).

## Verification

```text
Backend tests                  185 passed, 35 E2E skipped
Browser E2E                    35 passed
Packaged-app E2E               35 passed
Axe WCAG 2.0/2.1 A + AA        0 violations, light and dark (agent workspace
                               and the Settings chat-models panel)
Main bundle                    209.4 kB gzipped / 250 kB budget
```

Screenshots (captured with the phase):

- [`screenshots/agent-workspace-desktop.png`](screenshots/agent-workspace-desktop.png)
- [`screenshots/agent-workspace-dark.png`](screenshots/agent-workspace-dark.png)
- [`screenshots/agent-workspace-mobile.png`](screenshots/agent-workspace-mobile.png)
- [`screenshots/agent-models-desktop.png`](screenshots/agent-models-desktop.png)
- [`screenshots/agent-models-dark.png`](screenshots/agent-models-dark.png)

GitHub Actions run
[`39958029396`](https://github.com/ubaidull123/Kivora/actions/runs/39958029396)
completed green across Python, Web, Browser, and Windows installer jobs.

## Fixes during the phase

- Work runs crashed with `AttributeError: 'types.SimpleNamespace' object has no
  attribute 'model_id'` whenever chat models were pinned: the run snapshot in
  `execute_run` omitted `model_id`, so the pin lookup failed on every Work
  turn. The snapshot now carries `model_id`, and a pinned-model Work test
  guards it (`9e659c7`).
- The e2e mock OpenAI server answers streaming requests with SSE in every
  branch, including streamed tool-call deltas, matching real provider
  behavior (`9e659c7`).

## Limits

The limits below are already recorded in the backlog; the phase is closed.

- External MCP/plugin manager (B-073) is not implemented because the v1
  non-goal prohibits third-party plugin installation.
- Multiple provider connections and per-connection keys (B-074).
- Chat attachment files (B-075), provider model discovery (B-076), guaranteed
  upstream abort (B-077), and conversations in JSON export (B-078).
