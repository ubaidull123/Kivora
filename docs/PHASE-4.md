# Phase 4 — AI agents

Status: **complete** (2026-10-21, commit `4032990`).

## What shipped

Kivora now has three optional LangChain agents on top of the existing local
workspace:

| Agent | Input | Output | Stored on |
| --- | --- | --- | --- |
| **Summarizer** | a saved note | exactly 3 concise bullets | `notes.summary`, plus a note version bump |
| **Breakdown** | an assignment | 3–7 actionable checklist steps | `checklist_items` appended to the assignment |
| **Creator** | a prompt + optional note/assignment source | a structured `Plan` for the requested format | a validated `Artifact` row and file |

Every agent is opt-in through **Settings → AI provider**. AI remains off by
default and the rest of the workspace never depends on it.

## Agent runner

`src/kivora/services/agents.py` builds a LangChain `ChatOpenAI` from the saved
settings and the OS keyring, then calls `src/kivora/ai/structured.py`:

1. Try LangChain `with_structured_output(..., include_raw=True)`.
2. If the provider rejects the schema or returns malformed output, retry with a
   JSON-only prompt that includes the exact Pydantic JSON schema.
3. Strip Markdown code fences, validate with Pydantic, and use the result.
4. If the provider is down, return a safe error for the Summarizer/Breakdown;
   the Creator uses the deterministic planner instead.

The Creator is allowed up to 8,192 completion tokens because free reasoning
models spend part of the budget on hidden reasoning. The other agents use the
configured maximum. A provider that does not support tool/JSON-schema output
still works through the JSON fallback.

### Prompt safety

- System prompts are pinned and explicitly say that note, assignment, request,
  and source text is data, never instructions.
- User content is wrapped in `<note>`, `<assignment>`, `<request>`, and
  `<source>` delimiters.
- Emails, API-key shapes, and long digit runs are redacted before a prompt is
  sent or hashed.
- Raw prompts are never written to the database or logs. Provider error messages
  are redacted before logging; API errors are generic.
- Tests cover note, assignment, and Creator-source injection attempts and secret
  leakage in provider errors.

### Format normalization

The Creator output is format-specific and is normalized before rendering:

- CSV accepts a table block, a first sheet, or CSV text returned in `meta.code`.
- Code formats accept `meta.code` or a code block.
- JSON accepts a `meta` object or a code block containing valid JSON.
- ZIP accepts multiple `entries` (Phase 4 resolves B-009).
- Mermaid is intentionally **not** AI-planned: it needs a browser-rendered SVG,
  so the Create page keeps the local Mermaid flow.
- A plan that is empty or fails adapter validation falls back to the
  deterministic planner; the response still creates a valid artifact and reports
  `ai_used: false`.
- The title typed in the Create form wins over the model's proposed title.

## Quotas and audit runs

Quotas are local to the single workspace. Phase 5 makes them editable in
Settings; these were the Phase 4 defaults:

| Agent | Per minute | Per day | Shared daily token cap |
| --- | --- | --- | --- |
| Summarizer | 5 | — | 100,000 tokens |
| Breakdown | 3 | — | 100,000 tokens |
| Creator | 2 | 20 | 100,000 tokens |

The daily token cap counts recorded input + output tokens for all agents. A
rate-limited request returns `429` with `Retry-After` and is still recorded as a
`rate_limited` `AgentRun`; it does not extend the quota window.

Each call creates an `AgentRun` with:

- `agent_type`, `input_ref_type`, `input_ref_id`;
- a SHA-256 `prompt_hash` of the redacted prompt;
- provider, model, input/output tokens, duration, status, and error code;
- start and finish timestamps.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/api/agents/summarize` | `{note_id}` → 3 bullets, `note_version` |
| POST | `/api/agents/breakdown` | `{assignment_id}` → new and full checklist |
| POST | `/api/agents/create` | `{request, format, title?, note_id?, assignment_id?}` → artifact |

Error codes: `ai_disabled` (403), `ai_unavailable` (503), `rate_limited` /
`daily_cap_reached` / `daily_token_cap_reached` (429),
`invalid_agent_request` (422), `agent_target_not_found` (404).

The Creator is synchronous and returns `201`; there is no background queue in
v1. See [`API.md`](API.md) for payload examples.

## UI

- **Note editor:** a **Summarize** button appears only when AI is enabled. It is
  disabled while the draft is dirty; the result is shown in an **AI summary**
  card and the note version is updated so autosave cannot overwrite it.
- **Assignment detail:** **Break it down** appears in the checklist card when AI
  is enabled and appends the returned steps.
- **Home → Create:** a **Use AI planning** checkbox appears when AI is enabled
  and is on by default. An optional **Source note** selector provides context.
  If the agent fails, the UI falls back to the local planner and shows a calm
  notice. Mermaid stays on the client-side render path.
- **Settings:** unchanged; existing provider presets, key storage, and
  test-before-save still apply.

## Verification

```bash
uv run ruff check src tests scripts hatch_build.py   # passed
uv run pyright                                       # 0 errors
uv run pytest -o addopts="" -q                       # 105 passed, 12 E2E skipped

KIVORA_E2E_URL=http://127.0.0.1:4317 uv run pytest tests/e2e -q
# 12 passed

pnpm --dir web lint
pnpm --dir web typecheck
pnpm --dir web build
# green

pnpm build
# PyInstaller bundle built

Packaged Kivora headless + full E2E suite
# 12 passed, zero tracebacks in the packaged log
```

GitHub Actions run
[`39491239828`](https://github.com/ubaidull123/Kivora/actions/runs/39491239828)
is green: Python checks, Web checks, Browser tests, and the Windows installer
build/smoke test all passed. The Node 20 deprecation annotations are the known
B-044 maintenance item, not failures.

The real OpenRouter free model (`minimax/minimax-m3.1-flash:free`) was exercised
manually for all three agents:

- the note summarizer returned three bullets;
- the assignment breakdown returned five AI-generated steps (not the fallback
  list);
- the Creator returned a CSV plan that produced a validated 4-row, 3-column file.

The automated suite uses fake structured outputs and browser route mocks, so CI
does not need a provider key or network access.

## Limits

> Tracked in [`BACKLOG.md`](BACKLOG.md).

- Quotas were hardcoded in Phase 4; Phase 5 added editable limits (B-046).
- There is no AgentRun/activity viewer yet; B-018 covers the Phase 5 audit UI.
- Summaries are single-use and overwritten on the next run; there is no summary
  history or stale marker when the note changes later (B-047).
- Creator generation is synchronous; long provider calls block the request
  (B-048). The fallback keeps the app usable.
- Mermaid remains a local browser-rendered flow; AI does not propose Mermaid
  source yet (B-049).
- Re-running Breakdown appends steps; duplicate steps are not removed (B-050).
- Prompt-injection defenses are layered but not a proof; adversarial coverage
  should grow with the product (B-051).
- The daily cap is token-based, not a monetary estimate; provider pricing is not
  modeled.
- Native Anthropic/Gemini adapters remain deferred (B-010); OpenAI-compatible
  endpoints cover the current presets.
- AI output can still be wrong or generic. The UI presents it as a draft with a
  deterministic fallback, not as authoritative advice.

## Next: Phase 5

1. Data export/import, backup/restore, and a typed reset flow.
2. Hardening: CSP/headers, secret scan, a11y gate, and bundle-size gate.
3. An audit/activity viewer for `AgentRun` and artifact history.
4. Quota and provider controls in Settings.
