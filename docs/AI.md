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

The `AgentRun` row (Phase 4) stores a SHA-256 hash of the redacted prompt, not
the prompt body.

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

## Planned agents (Phase 4)

| Agent | Input | Output |
| --- | --- | --- |
| Summarizer | note | 3 bullets, stored on `notes.summary` |
| Breakdown | assignment | 3–7 checklist items |
| Creator | prompt + optional note/assignment | a validated `Plan`, then an artifact |

All three will use LangChain structured output and a deterministic fallback.
There is no general-purpose chatbot in v1.

## Failure behavior

- AI off: the UI says AI is off; deterministic generation still works.
- Provider down: the artifact path falls back to the deterministic planner and
  the UI shows a calm notice.
- Invalid structured output: retry once, then fall back.
- The rest of the app never depends on the AI provider.

## Privacy

AI is the only network call Kivora makes. No telemetry, no analytics, no remote
logging. The user chooses the provider and can remove the key at any time.
