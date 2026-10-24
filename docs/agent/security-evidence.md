# Security evidence (Phase 15)

Each claim points at the code or test that demonstrates it. Nothing here is a
promise that a test does not make.

## Sandbox boundary (D-24)

| Claim | Evidence |
| --- | --- |
| Generated code never runs in the app process | `services/execution.py` only records notebooks; the browser worker runs them |
| The sandbox cannot reach the network | Worker response CSP `connect-src 'none'` (`sandbox_worker_csp` in `api/app.py`); exercised by the slice e2e |
| The sandbox cannot reach the API, notes, keyring, or provider config | Same CSP + no data bridge except the bytes handed to the worker; the worker script is served with its own policy |
| Runtime bytes are fetched by the trusted main thread, not the sandbox | `web/src/lib/sandbox/runner.ts` `loadRuntimeFiles` → `postMessage` |
| Wall clock is enforced | `runner.ts` terminates the worker at the timeout; timeout path is part of the runner contract |
| Output volume is bounded | 40k chars in the worker and per-cell caps |
| Recording is truthful, never trust-the-runner | `execution.py` parses the notebook itself, derives cells/errors/plots, and rejects a notebook whose code differs from the stored source (`source_artifact_id`) |
| Failed verification leaves no artifact behind | `execution.py` deletes the executed copy when the plan step refuses the evidence |
| Runaway extraction cannot hang the app | 20 s daemon-thread timeout and 150 MB uncompressed archive cap in `services/ingestion.py` |

## Prompt injection

| Vector | Evidence |
| --- | --- |
| Note/assignment text | adversarial suite (B-051) + untrusted-data framing in `agent/prompts.py` |
| Uploaded PDF / notebook / file names | `tests/test_ingestion.py` — injected lines are returned as data with an explicit "never instructions" notice |
| Tool outputs | all tool results are framed as untrusted data; receipts are bounded |
| Plan sources | the planner prompt wraps `<sources>` as untrusted; nothing from files is appended to the system prompt |

## Local-only API

| Claim | Evidence |
| --- | --- |
| Only loopback Hosts are answered (DNS rebinding) | `local_only_guard` in `api/app.py` |
| Cross-site state changes are refused (CSRF) | `Origin`/`Sec-Fetch-Site` checks in `local_only_guard` |
| Strict CSP on every page | `security_headers` middleware; the Swagger exception exists only in developer builds |
| WASM allowed only where it is needed | main CSP has no `'unsafe-eval'`; only the sandbox worker policy adds `'wasm-unsafe-eval'` |

## Secrets and approvals

| Claim | Evidence |
| --- | --- |
| Keys live only in the OS keychain | `core/secrets.py`; config stores only `key_saved`/`key_hint` |
| A saved key never follows the app to another host | `services/settings.py` clears the key when the base URL host changes; `test_ai` refuses to send it to a new endpoint |
| Prompts and provider errors are redacted | `ai/provider.py` redaction + tests in `test_ai_provider.py` |
| Every write requires an explicit approval | `INTERRUPT_ON` in `agent/config.py`; `test_chat.py` approval/resume tests |
| Destructive operations do not exist as agent tools | no shell/delete/network tools are registered (tool registry) |

## Resource and failure handling

| Claim | Evidence |
| --- | --- |
| Chat rate, tool, wall-clock, recursion, and token budgets are hard limits | `settings.py` (limits), `guard.py`, `runtime.py`, `chat.py`; tests in `test_settings.py`/`test_chat.py` |
| One active run per conversation, serialized starts | `_START_LOCK` + `_assert_no_active_run`; conflict test |
| Worker crashes mark runs failed, never hang | `chat_runs.py` + `ChatService.mark_run_failed` |
| Interrupted runs are recovered honestly at startup | `recover_interrupted_runs` + test |
| Corrupt config is preserved, not destroyed | `ConfigStore._preserve_corrupt_copy` |
