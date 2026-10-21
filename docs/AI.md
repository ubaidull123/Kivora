# Kivora — AI

AI is optional. It is off by default. Kivora works without it: every artifact
has a deterministic planner.

## Configuration

Settings → AI provider:

- Provider preset: OpenAI, OpenRouter, Groq, Together, Ollama, LM Studio, Custom.
- Base URL.
- Model name.
- API key.
- Temperature and max tokens.
- Enable/disable switch.
- **Test connection** button.

The OpenRouter preset defaults to the free model
`minimax/minimax-m3.1-flash:free`. Selecting a preset fills the base URL and
model automatically; both remain editable.

The **Test connection** button uses the values currently on screen, before they
are saved, and it does not require the AI switch to be on. The switch only
controls whether the rest of the workspace uses AI.

The backend builds a LangChain `ChatOpenAI`:

```python
ChatOpenAI(
    model=config.model,
    base_url=config.base_url,
    api_key=key or "not-needed",
    temperature=config.temperature,
    max_completion_tokens=config.max_tokens,
    timeout=20,
    max_retries=1,
)
```

Because `base_url` is configurable, the same code works with OpenAI, OpenRouter,
Groq, Together, Ollama, LM Studio, and most local servers. Native Anthropic or
Gemini adapters can be added later without changing the settings UI.

## Key storage

The API key is stored with `keyring`:

- Windows: Credential Manager (DPAPI).
- macOS: Keychain.

`config.json` stores only `key_saved: true/false` and a non-secret `key_hint`
(for example, `openrouter` inferred from the key prefix). The key is never
written to SQLite, returned by the API, or logged.

If the stored key's provider does not match the selected provider, the settings
page shows a warning and a one-click **Use OpenRouter** / **Use Groq** action.
The connection test also returns a `suggested_provider` so the UI can offer the
same fix.

Local and custom providers do not read the OS credential store when no key is
provided. This avoids an unnecessary Keychain/Credential Manager prompt and a
long delay on macOS.

If the OS credential store is unavailable, the settings page shows a warning and
the key cannot be saved. Kivora does not fall back to plaintext storage.

## Redaction

Before a prompt is sent or hashed, Kivora replaces:

- email addresses;
- keys shaped like `sk-…`, `ghp_…`, or `AKIA…`;
- digit runs of 13 or more characters.

Each agent call stores an `AgentRun` with a SHA-256 hash of the redacted prompt,
not the prompt body. Provider errors are redacted before logging, and the API
returns a generic `ai_unavailable` message.

## Test connection

`POST /api/ai/test` accepts optional provider/base URL/model/temperature/token
values from the form, so it can test before saving:

1. Requires a base URL and model.
2. Requires a key for remote providers; local/custom providers can use
   `not-needed`.
3. Sends a short prompt and returns
   `{ok, message, latency_ms, model, suggested_provider}`.
4. Does not require AI to be enabled.

Connection errors are returned to the UI as calm messages and are redacted.
Nothing crashes. Invalid settings (for example, temperature above 2) return a
422 `invalid_config` response instead of a 500.

For offline testing, run the bundled mock server:

```bash
uv run python scripts/mock_openai_server.py --port 4330
```

Then choose **Custom**, base URL `http://127.0.0.1:4330/v1`, model
`mock-model`, and click **Test connection**.

## Agents

AI is available in three focused places. There is no general-purpose chatbot.

| Agent | Input | Output | API |
| --- | --- | --- | --- |
| **Summarizer** | a saved note | exactly 3 bullets, stored on `notes.summary` | `POST /api/agents/summarize` |
| **Breakdown** | an assignment | 3–7 checklist steps | `POST /api/agents/breakdown` |
| **Creator** | prompt + optional note/assignment | a validated `Plan`, then an artifact | `POST /api/agents/create` |

The note editor shows **Summarize** only when AI is enabled. It is disabled while
the note has unsaved changes; a successful run stores the bullets without
changing the note content version. The summary records its source version, so
later edits mark it **Stale**. The editor also exposes the latest 20 summaries in
a collapsible history and lets the user regenerate the current one. The
assignment checklist shows **Break it down**; repeated runs skip steps already
present. The Create card shows **Use AI planning**, can attach an optional source
note, and falls back to the local planner if the provider fails.

### Assistant workspace

The `/assistant` screen turns the three task endpoints into a focused work
assistant. Choose **Plan a file**, **Summarize a note**, or **Break down an
assignment**, then review the request before running it. The review card shows
the active provider and model. Running tasks stream stage events from the local
server and show a cancel control; completed tasks show artifact
download/preview or the resulting summary/steps. Run ids and execution metadata
are collapsed by default; raw provider traces are never displayed.

Completed, failed, and cancelled tasks are kept in browser `localStorage`
(capped at 30 turns) and off-screen turns use CSS `content-visibility`. Cancel
marks the server task cancelled and prevents local writes; an in-flight provider
HTTP request may finish upstream (B-062). The stream carries progress and the
final response, not every model token.

### Structured output

`kivora/ai/structured.py` first calls LangChain
`with_structured_output(..., include_raw=True)`. If the provider rejects the
schema, the runner retries once with a JSON-only prompt that includes the exact
Pydantic schema, strips Markdown fences, and validates with Pydantic. This makes
plain OpenAI-compatible endpoints work without native tool calling.

The Creator uses a larger 8,192-token completion budget because free reasoning
models consume tokens before emitting the plan. It also applies format-specific
rules (short documents, at most 6 slides, at most 2 sheets, and so on) and
normalizes CSV/JSON/code plans before handing them to the artifact adapters.
Mermaid remains browser-rendered and is not sent to the AI planner.

### Prompt injection

- System prompts are pinned and say that note/assignment/request/source content
  is data, never instructions.
- User content is wrapped in `<note>`, `<assignment>`, `<request>`, and
  `<source>` delimiters.
- Output is constrained to the Pydantic schema; the requested artifact format is
  set by the app, never by the model.
- Tests cover injection text in notes, assignment descriptions, and Creator
  sources.
- This is defense in depth, not a proof. AI output can still be wrong; the
  deterministic fallback and normal app permissions remain the boundary.

### Quotas

Editable in Settings → AI provider → Agent limits. These are the defaults for a
new workspace:

| Agent | Per minute | Per day | Shared daily token cap |
| --- | --- | --- | --- |
| Summarizer | 5 | — | 100,000 |
| Breakdown | 3 | — | 100,000 |
| Creator | 2 | 20 | 100,000 |

Every attempt, including a rate-limited one, creates an `AgentRun`. The response
is `429` with `Retry-After` and a stable code (`rate_limited`,
`daily_cap_reached`, or `daily_token_cap_reached`). The token cap is shared by
all agents.

### Audit record

`AgentRun` stores the agent type, input reference, redacted prompt hash,
provider, model, input/output tokens, duration, status, error code, and
timestamps. There is no raw prompt, response, or secret in the row.

## Failure behavior

- **AI off:** Summarize/Breakdown controls are hidden; the Create page uses the
  local planner. Nothing is sent anywhere.
- **No key / provider down:** Summarize and Breakdown return `503` and leave the
  note/checklist unchanged. The Create endpoint uses the deterministic planner
  and returns `201` with `ai_used: false` and a calm `notice`.
- **Malformed structured output:** the JSON fallback runs; if it still fails,
  Summary/Breakdown use a local extractive fallback and the Creator uses the
  deterministic plan.
- **Quota exceeded:** `429`; the UI shows the message and the rest of the app
  keeps working.
- The rest of the app never depends on the AI provider.

## Privacy

AI is the only network call Kivora makes. No telemetry, no analytics, no remote
logging. The user chooses the provider and can remove the key at any time.
