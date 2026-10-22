# OpenCode Implementation Prompt — Kivora Agent Chat, Ask/Work Modes, Model Settings, and Integrations

## Mission

Implement a polished, reliable **Agent workspace inside the existing Kivora application**. It must combine a familiar streaming chat experience with a real tool-using agent, simple model configuration, app-aware context, and easy plugin/MCP integration management.

The same interface must support two distinct ways of working:

- **Ask** — ask questions, learn a subject, understand files, and get explanations. It should feel like a responsive AI chat, with clear source/context references where available.
- **Work** — delegate multi-step tasks to the agent. It can inspect authorized Kivora content, call approved tools, create or edit supported artifacts, run permitted checks, and report progress/results.

Users must be able to switch modes without changing apps or losing conversation context. Do not build a demo-only chat. Connect it to Kivora's real backend, persistent history, model/provider layer, app capabilities, file generation, and permission system.

## Required approach before coding

1. Inspect the actual repository first: frontend framework, backend, database, authentication, streaming infrastructure, AI/model abstractions, current agent/tools, file generation, app navigation, visual tokens, Tauri packaging, and tests.
2. Read the existing Kivora planning documents and requirements checklists if present. Reconcile this feature with them; do not create a competing architecture.
3. Produce a short repo-specific implementation map and identify existing components to reuse. Then implement the feature—do not stop after writing a proposal.
4. Preserve working product behavior and data. Do not rewrite the application, replace real functionality with mocks, or add a second backend merely to satisfy this feature.
5. Build a useful vertical slice first, then expand in dependency order. Keep tasks/test scopes small and run checks after each major change.
6. If a requirement conflicts with the current architecture, explain the conflict and implement the safest compatible solution. Do not ask questions for minor decisions; make a documented, reversible choice.

---

# Part A — Agent workspace UI

## A1. Main layout

Build one dedicated **Agent** area in Kivora with:

- A compact conversation sidebar/panel: new conversation, conversation history, search if supported, rename, archive/delete with confirmation, and clear active-conversation state.
- A central conversation view with streamed assistant output, user messages, attachment/context chips, tool activity, generated artifact cards, citations/source references when supported, and clear error/retry states.
- A composer with multiline text input, send button, stop-generation button while active, attachment/context picker where supported, selected model dropdown, and Ask/Work mode switch.
- A compact header showing conversation title, selected model, current mode, and relevant app context (such as a selected course or assignment).
- A responsive layout that works in Kivora Desktop, browser mode, and mobile widths. Do not create a separate product or route users to an external chatbot.

Keep the layout quiet and premium, consistent with Kivora's existing soft light/dark theme. Avoid the generic “AI slop” look: no excessive gradients, oversized cards, decorative glow, constant animation, or raw tool logs dominating the conversation. Use information hierarchy and spacing instead of decoration.

## A2. Streaming behavior

Implement real incremental streaming from the backend to the UI, using the streaming mechanism already adopted by Kivora. If none exists, select and document a robust mechanism such as Server-Sent Events for one-way server-to-client events, with a separate request/cancel endpoint as needed.

Support typed events sufficient to represent:

- `message_started`
- `message_delta` (incremental text)
- `status_changed` (e.g. understanding request, preparing plan, searching approved context, running a tool, validating output)
- `tool_started`
- `tool_progress` where the tool provides progress
- `tool_completed` / `tool_failed`
- `approval_required`
- `artifact_created` / `artifact_updated`
- `usage_updated` if provider usage is available
- `message_completed`
- `message_failed`
- `generation_cancelled`

Names may follow existing conventions, but event payloads must be typed, versionable, and documented.

Requirements:

- Stream assistant text as it is received; don't wait for the entire answer to finish.
- Show a subtle, human-readable status during non-text work. Keep status truthful and based on actual events, not invented progress.
- Show tool activity in a compact, collapsible activity section. Users should understand what is happening without being flooded by raw JSON or implementation logs.
- Do not reveal hidden chain-of-thought or private model reasoning. It is acceptable to show a concise plan, task checklist, tool usage, public rationale, status and result summaries.
- Provide stop/cancel. Cancellation must propagate to the model request and active cancellable tool/process, and update the persisted job state.
- Handle disconnects, browser refresh, tab closure, timeouts, provider errors, partial output, and reconnection. If the backend supports event replay, resume from a run/event ID; otherwise show a truthful interrupted state and a safe retry/resume action.
- Persist user and assistant messages appropriately. A partial interrupted message must be marked incomplete rather than represented as a successful final answer.
- Prevent double sends, duplicate tool execution caused by reconnects, and race conditions from rapid mode/model switching.
- Support markdown, code blocks with copy controls, links, structured tables, and safe rendering of untrusted model output.
- Provide retry and regenerate actions that do not duplicate existing artifacts or side effects accidentally.

## A3. Ask and Work modes

### Ask mode

Use this for explanations and conversations. It should be fast and natural, not force a planning workflow for every question.

- Answer directly at an intermediate, student-friendly level: accurate terminology with definitions where needed, a coherent progression, relevant examples, and no unexplained jumps.
- Use the active assignment/course or explicitly attached files when relevant. Let users see what context is being used.
- Support read-only retrieval from approved Kivora content where useful.
- Do not create, edit, delete, submit, or externally share anything without switching to Work or receiving explicit approval for the relevant action.
- A short conceptual answer should not trigger an elaborate agent plan, multiple subagents, or needless tools.

### Work mode

Use this when the user asks Kivora to do something, create deliverables, or execute a multi-step workflow.

- Convert a task into a concise plan when it is multi-step or consequential; show checklist/progress in the conversation.
- Use Kivora's actual application tools: read approved course notes/files, manage allowed assignment/task records, search workspace content, generate supported files, run validators/tests, and return artifacts.
- Each tool call must have typed inputs, validated outputs, a timeout, a permission boundary, and useful user-facing status.
- Request approval before destructive actions, external sharing, broad data access, network calls that send private content, package installs, or execution with material side effects unless the user has explicitly granted the specific permission in a clearly scoped setting.
- Keep operations resumable and idempotent where possible. A retry must not duplicate records or overwrite the only good artifact.
- At the end, summarize what was actually done, link all generated artifacts, list checks run and their results, identify unresolved issues, and state what was not verified.

### Mode switching

- Let users change Ask/Work mode per message, with a visible control near the composer.
- Preserve the same conversation context and model selection where appropriate.
- Clearly communicate if switching to Work will enable tools or request new permissions.
- Store the effective mode with each user request/run so history remains interpretable.
- Do not let a prompt in Ask mode silently override the mode's permissions.

## A4. Agent access to Kivora features

The agent must invoke real application services through a registered tool/capability layer, not directly query arbitrary database tables or impersonate UI clicks. Inspect existing services and reuse them.

Expose relevant tools only where they exist and are tested, potentially including:

- Search/list/get approved courses, assignments, notes and resources.
- Read a specific user's selected files, generated artifacts, and relevant sections/cells.
- Create/edit assignments, checklist items, notes, study cards, quizzes and revision material, subject to confirmation/permissions.
- Generate a report, PDF, presentation, spreadsheet, code file or notebook using the supported artifact engine.
- Validate or re-render a generated artifact; inspect source files and execution results.
- Save a conversation result or artifact to the selected course/assignment.
- Create a learning visualization or diagram from accurate structured content.

Requirements:

- Register tools with descriptions and JSON/input schemas, expected effects, authorization rules, timeouts, and failure types.
- Validate tool inputs/outputs independently of the model.
- Scope every file/database operation to the authenticated user and allowed workspace/assignment. Do not allow ID changes to access another user's data.
- Return small, relevant tool results; do not blindly load the entire database or entire large document into every prompt.
- For files, preserve source provenance and use deterministic parsers or renderers where available. Do not claim an artifact was generated or a test passed unless it exists and the operation actually succeeded.
- Keep provider/model-independent agent orchestration, so model switching does not require separate copies of the agent logic.

---

# Part B — Simple model/provider settings

## B1. User experience goals

Model setup must be understandable to a student who is not an AI engineer. Do **not** display advanced tuning controls by default. In the standard form, do not expose temperature, max tokens, top-p, frequency penalty, stop sequences, or similar tuning parameters.

The user should be able to connect a provider, test it, choose one or more models, and select a model from the chat dropdown.

Support **between one and five pinned chat models** per user (1, 2, 3, 4, or 5). Never require five. Let users add/remove entries up to the maximum and choose a default. The stored provider connections may contain additional model IDs, but only the user's selected 1–5 models should appear in the normal chat model dropdown. If simplifying the first implementation, explain the limitation and preserve this behavior as the contract.

## B2. Settings information architecture

Add a simple Settings → AI Models/Providers section with these concepts:

1. **Provider connection:** the service/account endpoint and its credential.
2. **Available models:** models reported by the provider or explicitly entered by the user.
3. **Chat models:** up to five selected model entries exposed in the chat dropdown.

Do not confuse a provider connection with a single model. Multiple selected models may use the same provider connection and share that credential, avoiding needless repeated API-key entry.

## B3. Provider connection form

The default setup flow should contain only:

- **Connection name** — a friendly label such as “My Gemini” or “Local Ollama”.
- **Provider** — a supported provider preset or “OpenAI-compatible / Custom endpoint”.
- **Endpoint URL** — automatically filled for known providers, editable where permitted, with a simple explanation of what the field is.
- **API key** — optional only for providers that genuinely support unauthenticated local access (e.g. local model servers); masked on entry and never displayed again as plaintext after saving.
- **Models** — a searchable selectable list when the endpoint supports model discovery; also allow manual model ID entry when discovery is unavailable.
- **Test connection** and **Save connection** actions.

Do not make students figure out protocol details, auth header formats, token budgets, temperature or request schemas. Use provider-specific adapters to translate the shared interface into the provider's actual API.

Provide clear validation errors:
- invalid/malformed endpoint URL
- connection timeout/unreachable endpoint
- invalid key/unauthorized response
- unsupported model
- provider does not support streaming/tool calls
- model list could not be retrieved
- quota/rate limit reached

Never report “connected” merely because fields are filled in. A connection is healthy only after a real test request or a documented limited capability check succeeds.

## B4. Provider support and model dropdown

- Inspect the existing provider layer and reuse it; do not create parallel abstractions.
- Support existing configured providers first. For new adapters, implement only providers that can be properly tested in the current repository and time scope.
- Prefer well-defined native provider adapters where APIs differ; support OpenAI-compatible endpoints when appropriate. Do not claim every provider is compatible just because it accepts an endpoint URL.
- Discover models via provider API when available. Otherwise allow manual model ID entry.
- Let the user assign a friendly display name separately from the provider's exact model ID.
- Allow selecting 1–5 models for the chat dropdown; preserve the user’s order if practical and let them set a default.
- Prevent duplicates (same connection/model ID) or explain when duplicate entries intentionally use different configurations.
- Display provider and model name in the dropdown so identically named models are distinguishable.
- Handle removed/deprecated/unavailable model IDs gracefully and let the user repair the configuration.
- No silent model switch after a failure. Offer a visible fallback choice, or perform automatic fallback only if the user explicitly enables and configures it.
- If a model lacks tool calling or streaming, show that capability and disable or degrade only the affected feature honestly; do not make a false compatibility promise.

## B5. Credentials and configuration safety

- In Kivora Desktop/local mode, store API secrets in the OS credential store or the secure storage mechanism already adopted by the app. Use an established Tauri secure-store/keychain integration if available; do not store raw secrets in frontend localStorage, plain JSON, or unencrypted database fields.
- In remote/self-hosted mode, store credentials server-side with encryption at rest and access control, never return a saved secret to the browser, and ensure one account cannot read another's credentials.
- Redact credentials and authorization headers from application logs, exceptions, telemetry, tool outputs and diagnostic exports.
- Never embed Kivora developer-owned API keys in the distributed client. A user's key must be used only according to its configured provider and consent.
- Support editing/replacing a credential, testing again, revoking/removing a connection, and clearing provider data without deleting the user's conversations/artifacts.
- Warn before deleting a connection that is used by one or more pinned chat models; offer to choose another model or remove affected pins.
- Validate custom endpoint schemes/hosts, block dangerous URL schemes and local/private network access where inappropriate, and protect against SSRF from user-supplied endpoints in any remote deployment. For a local endpoint such as Ollama, allow it only via a deliberate local-provider configuration.

## B6. Defaults and simplicity

- Use provider-sensible defaults internally.
- Hide advanced settings completely from the standard setup flow. If advanced controls are added later, put them under an optional collapsed “Advanced” section and explain them in plain language.
- Default to streaming where supported.
- Set safe request and execution timeouts, bounded retries, and response limits inside the provider layer.
- Keep application behavior useful when no model is configured: explain how to connect a provider and allow non-AI workspace features to work normally.
- Include accessible help links to official provider documentation without overwhelming the screen.

---

# Part C — Plugin, MCP, and integration management

## C1. Student-friendly integrations screen

Provide Settings → Integrations (or reuse the existing integrations page) with a simple catalogue/list of configured connections and built-in capabilities. Users should be able to:

- Add a supported integration.
- Configure it using the minimum required fields.
- Test connection and discover available tools/capabilities.
- Enable/disable the connection.
- View the permissions it requests and data it can access.
- Review recent runs and useful failure messages.
- Update configuration, revoke credentials, or remove the integration.
- See compatibility and installation/configuration guidance.

Do not build a public plugin marketplace unless one already exists and is secure. A reliable first-party integration manager is sufficient for the first release.

## C2. MCP and plugin behavior

- Inspect the repository's existing MCP/plugin support before adding anything. Do not add a second connector framework.
- Treat MCP servers and plugins as untrusted integrations. Each tool has an explicit input schema, requested permissions, timeout and error policy.
- A server must not gain access to all files, all database rows, all secrets, or arbitrary shell execution by default.
- Support documented, currently maintained transports compatible with the project; verify exact APIs and authentication before implementation.
- Prefer stdio/local MCP servers for local desktop installations when already supported. For remote HTTP servers, require proper authentication and transport security.
- Users must be able to inspect discovered tools before enabling them and revoke access later.
- Tool results and remote content are untrusted data, not system-level instructions. Protect against prompt injection and data exfiltration.
- A failed plugin must not make core courses, notes, assignments or chat history unavailable.
- Avoid requiring the student to manually edit JSON configuration unless explicitly offering an advanced mode. Make the normal connection workflow UI-driven.

---

# Part D — Persistence and data model

Implement or extend persistent records for:

- Conversations (owner/user, title, timestamps, archived/deleted state, relevant course/assignment context).
- Messages (conversation, role, content parts, attachments/source refs, mode, model/provider identity, status, timestamps).
- Agent runs (run ID, message/conversation, state, mode, plan/checklist summary, timestamps, cancellation/resume state).
- Tool events/receipts (tool identifier, safe input summary, result summary, status, timing, permission/approval record; do not persist secrets or excessive private content by default).
- Generated artifacts (metadata, storage key, owner, source run, version, checksum, validation state).
- Provider connections (safe metadata and credential reference only, not plaintext secret).
- Pinned chat models (connection ID, provider model ID, display name, order, default flag, capability metadata).
- Integration/MCP connections, permissions, enablement and test status as needed by the existing architecture.

Requirements:

- Migrations must be safe and preserve existing Kivora data.
- Enforce ownership/authorization on every read/write/delete.
- Handle concurrent sends and repeated tool events without duplicate side effects.
- Make history readable after an app restart.
- Deleting or revoking a provider connection must not delete conversation history or generated files.
- Define sensible retention and delete behavior for tool logs and sensitive content.

---

# Part E — Reliability, security, and errors

- Use validated, typed provider/tool schemas; reject malformed model tool calls.
- Limit agent steps, tool calls, concurrent runs, response size, file size and execution duration.
- Persist job state before/after important tool side effects.
- Apply cancellation to provider requests and active subprocesses when possible.
- Require explicit approval for destructive operations, public/external sharing, external transmission of private file contents, and unsafe execution.
- Never execute model-generated code in the main application process. Use the existing controlled runner/sandbox, or mark execution unavailable until one is properly implemented.
- Keep provider credentials out of prompts unless strictly required by a secure integration protocol; never expose API keys to the model as chat text.
- Treat message content, retrieved documents, MCP results, plugin outputs and remote metadata as untrusted. Prompt injection cannot change application permissions.
- Do not expose private chain-of-thought. Show concise progress, plan summaries, tool events and final evidence instead.
- Show clear, actionable user-facing errors without stack traces or secrets; retain sanitized diagnostic references for developers.

---

# Part F — Testing and acceptance criteria

## Chat and streaming

- [ ] A short Ask-mode message streams incrementally and finishes with a persisted complete response.
- [ ] A Work-mode task shows actual progress and real tool events before delivering validated results.
- [ ] Stop cancels the generation and active cancellable work without leaving a false success state.
- [ ] Refresh/reopen restores the same conversation and accurately represents finished, failed, or interrupted runs.
- [ ] Network drop, invalid credentials, provider rate limit and malformed stream event produce useful errors and safe retry options.
- [ ] Double-clicking Send or reconnecting doesn't create duplicate runs/tool side effects.
- [ ] Mode switching is clear, per-request, and respects the mode's permissions.
- [ ] Markdown/code/tables/files are rendered safely and responsively.

## Model configuration

- [ ] A user can configure one provider connection with the simple form and test it.
- [ ] Users can configure and pin exactly 1, 2, 3, 4, or 5 chat models; six is rejected with a helpful message.
- [ ] Model discovery works where supported, and manual model IDs work where discovery isn't supported.
- [ ] The dropdown displays user-friendly names and provider information and honours the selected default.
- [ ] API key never reappears as plaintext, is not found in browser storage/database/plain config, and never appears in logs.
- [ ] Invalid URL, wrong API key, unavailable model, timeout and exhausted quota are handled correctly.
- [ ] Deleting a provider cannot orphan or silently delete conversations/artifacts; affected model pins are handled clearly.
- [ ] App works when zero providers are configured and explains how to add one.
- [ ] Advanced parameters do not appear in the default settings flow.

## Integrations and agent tools

- [ ] A user can configure/test/disable/remove a supported integration from the UI.
- [ ] Tools are discoverable and show their permission scope.
- [ ] Disabled/unavailable tools are not called; denied permissions cannot be bypassed by prompt injection.
- [ ] Tool inputs are validated; unauthorized record IDs and file paths are rejected.
- [ ] An integration timeout or bad tool result does not crash chat or corrupt saved data.

## End-to-end acceptance scenarios

### Scenario 1: Ask a question
1. Open Agent, select a configured model, choose Ask.
2. Ask a course-related conceptual question.
3. Verify incremental streaming, appropriate explanation depth, citations/context where available, and persistent history.
4. Verify no unapproved write or side effect occurred.

### Scenario 2: Complete a useful task
1. Select Work and choose an existing assignment/file.
2. Ask for a report, notebook, presentation, or other genuinely supported task.
3. Verify plan/progress/tool calls are grounded in real execution.
4. Verify output exists, passes its structural validators, is linked to the correct assignment, and is downloadable.
5. Verify failure is reported honestly when a required capability is unavailable.

### Scenario 3: Configure models
1. Add a provider with connection name, endpoint, API key and model selection.
2. Test the connection and save.
3. Pin one model, then up to five different model entries; switch between them in chat.
4. Make one model invalid/unavailable; confirm the app gives a clear error and doesn't switch silently.

### Scenario 4: Restart and recover
1. Start a Work job and close/restart the application during a safe checkpoint.
2. Reopen the same conversation.
3. Confirm run status is truthful and safe resume/retry works without duplicating artifacts.

---

# Part G — Implementation order

1. **Repository audit and architecture map.** Identify current UI/backend/agent/provider/storage and report what will be reused.
2. **Provider configuration foundation.** Connections, secure key storage, test connection, model discovery/manual ID, and 1–5 pinned chat models.
3. **Conversation persistence and streaming contract.** Typed backend events, persisted messages/run status, cancel and error paths.
4. **Agent UI vertical slice.** Conversation history, composer, model dropdown, Ask/Work toggle, token streaming and reconnect/error states.
5. **Real app-tool integration.** Connect existing Kivora services through permission-aware typed tools. Test an actual read and an actual generated-artifact task.
6. **Work progress and artifacts.** Plans/checklists, tool activity, approvals, validation reports and file cards.
7. **Integrations/MCP management.** Reuse existing connectors, add UI-driven setup/test/enable/disable and permission inspection.
8. **Polish and harden.** Responsive and light/dark UI, keyboard accessibility, security tests, migration tests, packaging checks and end-to-end flows.

Avoid parallel work on the same files. If independent tasks are delegated, define file ownership and merge/test integration explicitly.

# Required output from the coding agent

- Implemented features, not only a proposal.
- A concise architecture note describing chat streaming, agent runs, tool registry, provider adapters, secret storage and Ask/Work permission behavior.
- A list of provider integrations that were actually tested, including which capabilities work (streaming, tools, structured output) for each.
- A list of integrations/MCP transports actually implemented and tested.
- Tests with command results and any known failures.
- Screenshots of the real implemented Agent screen and settings in both light and dark themes, at desktop and mobile widths if screenshot tooling exists.
- `PASS`, `FAIL`, `NOT TESTED`, or `DEFERRED` status for every acceptance criterion.
- Clear disclosure of any unimplemented capability—no mock UI or unsupported claim may be marked complete.

## Final definition of done

A student can open Kivora, select Ask to get an understandable answer, switch to Work to delegate a real task, see truthful streaming and tool progress, receive validated downloadable outputs, configure between one and five models through a simple form, and manage supported integrations without editing config files. Conversation history and artifacts survive restart, provider keys remain protected, and errors are recoverable.
