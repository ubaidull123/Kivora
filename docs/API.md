# Kivora — API

All endpoints are served from the local FastAPI process. The default address is
`http://127.0.0.1:4317`. The desktop window and browser UI call the same API.

Errors use a stable JSON shape:

```json
{
  "detail": {
    "code": "unknown_format",
    "message": "Unsupported format: exe"
  }
}
```

## Health

`GET /api/health`

```json
{
  "status": "ok",
  "version": "0.1.0",
  "checks": {
    "database": "ok",
    "data_dir": "ok",
    "keyring": "ok"
  }
}
```

`status` is `degraded` when the database or data folder is unavailable.

## Config

`GET /api/config`

```json
{
  "profile_name": "Maya",
  "timezone": "America/Toronto",
  "theme": "system",
  "locale": "en-US",
  "backup_auto": false,
  "backup_keep": 10,
  "ai": {
    "enabled": false,
    "provider": "openai",
    "base_url": "https://api.openai.com/v1",
    "model": "gpt-4.1-mini",
    "temperature": 0.2,
    "max_tokens": 2048,
    "chat_models": [
      {
        "id": "study",
        "label": "Kivora Study",
        "model": "gpt-4.1-mini"
      }
    ],
    "default_chat_model": "study",
    "has_api_key": false,
    "key_hint": null
  },
  "keyring_available": true,
  "data_dir": "C:\\Users\\Maya\\AppData\\Local\\Kivora"
}
```

`PUT /api/config` accepts a partial profile update, backup retention settings,
and, optionally, a complete AI update. `backup_auto` creates at most one backup
per 24 hours when the API starts. `backup_keep` is clamped to 1–50 backups.
`chat_models` accepts 1–5 pinned model entries on the shared provider
connection; duplicate IDs or duplicate model IDs return `422`.

```json
{
  "profile_name": "Maya",
  "timezone": "America/Toronto",
  "ai": {
    "enabled": true,
    "provider": "ollama",
    "base_url": "http://127.0.0.1:11434/v1",
    "model": "llama3.2",
    "temperature": 0.2,
    "max_tokens": 2048
  }
}
```

`PUT /api/config/ai-key` with `{ "api_key": "sk-..." }` stores the key in the OS
credential store. The key is never returned.

`DELETE /api/config/ai-key` removes it.

## AI

`GET /api/ai/providers` returns the presets (`openai`, `openrouter`, `groq`,
`together`, `ollama`, `lmstudio`, `custom`).

`POST /api/ai/test` tests the provider. The body is optional; when supplied it
uses the values from the settings form, so the user can test before saving. It
does not require AI to be enabled.

```json
{
  "provider": "openrouter",
  "base_url": "https://openrouter.ai/api/v1",
  "model": "minimax/minimax-m3.1-flash:free",
  "temperature": 0.2,
  "max_tokens": 2048,
  "api_key": "optional; otherwise the stored key is used"
}
```

Success:

```json
{
  "ok": true,
  "message": "OK",
  "latency_ms": 842,
  "model": "minimax/minimax-m3.1-flash:free",
  "suggested_provider": null
}
```

Provider mismatch (for example, an OpenRouter key with the OpenAI provider):

```json
{
  "ok": false,
  "message": "This key looks like it belongs to OpenRouter. Switch the provider to OpenRouter and try again.",
  "latency_ms": 0,
  "model": "",
  "suggested_provider": "openrouter"
}
```

Invalid values return `422` with `detail.code = "invalid_config"`. An unexpected
server error returns JSON with `detail.code = "internal_error"`, never a plain
`500 Internal Server Error`.

## Agents

All agent endpoints require AI to be enabled and a usable provider. AI errors use
the same `detail.code` shape:

| Code | HTTP | Meaning |
| --- | --- | --- |
| `ai_disabled` | 403 | Enable AI in Settings first |
| `ai_unavailable` | 503 | Provider/key/network failure; data was not changed |
| `rate_limited` | 429 | Per-minute quota exceeded |
| `daily_cap_reached` | 429 | Creator's 20/day allowance is used |
| `daily_token_cap_reached` | 429 | Shared 100,000-token daily cap is used |
| `invalid_agent_request` | 422 | Unsupported format or invalid target |
| `agent_target_not_found` | 404 | Note/assignment does not exist |

Quota responses include `Retry-After` in seconds.

### Summarize a note

`POST /api/agents/summarize`

```json
{ "note_id": "01M5..." }
```

Response `200`:

```json
{
  "agent_run_id": "01M5...",
  "summary": "- First point\n- Second point\n- Third point",
  "note_version": 3
}
```

The summary is stored on the note without changing the note's content version.
`summary_version` records the version the summary was generated from; once the
note is edited, `GET /api/notes/{id}` returns `summary_stale: true`. Provider
failure returns `503` and leaves the note unchanged.

`GET /api/notes/{id}/summaries?limit=20` returns the summary history newest
first, including `source_version`, `agent_run_id`, and `created_at`.

### Break down an assignment

`POST /api/agents/breakdown`

```json
{ "assignment_id": "01M5..." }
```

Response `200`:

```json
{
  "agent_run_id": "01M5...",
  "sub_tasks": [
    { "id": "01M5...", "text": "Review the brief", "done": false, "position": 1 }
  ],
  "checklist": [
    { "id": "01M5...", "text": "Review the brief", "done": false, "position": 1 }
  ]
}
```

`sub_tasks` is the newly appended set; `checklist` is the full checklist after
the insert. Existing items keep their positions. Steps that already exist on the
assignment (case-insensitive, whitespace-normalized) are skipped, so a repeated
run can return an empty `sub_tasks` list. Provider failure returns `503` and
leaves the checklist unchanged.

### Streamed agent tasks

`POST /api/agents/tasks` starts the same three tasks for the Assistant UI:

```json
{
  "kind": "summarize",
  "note_id": "01M5..."
}
```

It returns `202` with `{task_id, kind, provider, model}`. Subscribe to
`GET /api/agents/tasks/{task_id}/events` for Server-Sent Events:

```text
event: stage
data: {"stage":"provider","message":"Waiting for the provider"}

event: completed
data: {"agent_run_id":"01M5...","summary":"...","note_version":3}
```

Terminal events are `completed`, `failed`, and `cancelled`. Cancel a running
task with `POST /api/agents/tasks/{task_id}/cancel`; the local task is marked
cancelled and results are not persisted. The existing synchronous
`/api/agents/summarize`, `/api/agents/breakdown`, and `/api/agents/create`
endpoints remain available.

### Create a file with AI

`POST /api/agents/create`

```json
{
  "request": "Make a one-page revision plan for my biology exam.",
  "format": "docx",
  "title": "Biology revision plan",
  "note_id": null,
  "assignment_id": null
}
```

`title` is optional and takes precedence over the model's proposed title.
`note_id` and `assignment_id` are optional sources. The request may be up to
20,000 characters; the agent truncates source text to a safe prompt size.

Response `201`:

```json
{
  "agent_run_id": "01M5...",
  "ai_used": true,
  "notice": null,
  "artifact": {
    "id": "01M5...",
    "title": "Biology revision plan",
    "format": "docx",
    "mime": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "size_bytes": 37420,
    "status": "ready",
    "created_at": "2026-10-21T00:00:00Z",
    "download_url": "/api/artifacts/01M5.../download",
    "validation": { "ok": true, "details": {}, "errors": [] }
  }
}
```

If the provider is down or the plan is empty/invalid, the endpoint still returns
`201` with `ai_used: false`, a `notice`, and an artifact from the deterministic
planner. `format` is always the format the client requested; the model cannot
change it. `mermaid` is rejected with `422` because it is rendered in the browser.

## Artifacts

`GET /api/artifacts/formats`

```json
[
  {
    "format": "docx",
    "label": "Word document",
    "extension": ".docx",
    "mime": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "preview": "none"
  }
]
```

`POST /api/artifacts`

```json
{
  "title": "CS 101 — Problem set outline",
  "format": "docx",
  "prompt": "Make a three-section outline with next steps.",
  "blocks": [],
  "source_note_id": null,
  "source_assignment_id": null
}
```

If `blocks` is empty, the deterministic sample planner builds a plan from the
title and prompt. If `blocks` is provided, those blocks are rendered directly.
`options` is merged into the plan metadata. For Mermaid, the client renders the
diagram locally and sends the SVG:

```json
{
  "title": "Study flow",
  "format": "mermaid",
  "prompt": "",
  "options": {
    "source": "graph TD; A-->B;",
    "svg": "<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 300 120\">...</svg>"
  }
}
```

The API never runs Chromium. If the Mermaid SVG is missing, it returns `422`.
The AI Creator produces plans automatically through `POST /api/agents/create`;
the deterministic planner remains the fallback.

Response `201`:

```json
{
  "id": "01M5CWKSQY3313RBTB84Z1WXRC",
  "title": "CS 101 — Problem set outline",
  "format": "docx",
  "mime": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
  "size_bytes": 37634,
  "status": "ready",
  "created_at": "2026-10-20T14:49:26Z",
  "download_url": "/api/artifacts/01M5CWKSQY3313RBTB84Z1WXRC/download",
  "validation": {
    "ok": true,
    "details": { "paragraphs": 12, "tables": 1, "sections": 1 },
    "errors": []
  }
}
```

`GET /api/artifacts?limit=50` lists artifacts, newest first.

`GET /api/artifacts/{id}` returns one artifact.

`GET /api/artifacts/{id}/download` downloads with
`Content-Disposition: attachment`. Add `?inline=1` for an inline preview.

`DELETE /api/artifacts/{id}` soft-deletes an artifact and removes its stored
file. It returns `204`; a second delete returns `404`.

The download route resolves the storage path inside the artifacts folder and
rejects path traversal.

## Agent

The Agent is a local, single-user workspace. Conversations, messages, runs, and
tool receipts are stored in SQLite. Provider secrets remain in the OS credential
manager.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/agent/conversations?q=&archived=false&limit=50&offset=0` | list and search conversations |
| POST | `/api/agent/conversations` | create `{ "title": "optional" }` |
| GET | `/api/agent/conversations/{id}` | messages, runs, and any active run |
| PATCH | `/api/agent/conversations/{id}` | rename or archive |
| DELETE | `/api/agent/conversations/{id}` | soft-delete a conversation |
| POST | `/api/agent/conversations/{id}/messages` | start a reply; returns `202` |
| POST | `/api/agent/conversations/{id}/messages/{message_id}/retry` | retry a failed reply without duplicating the user message |
| GET | `/api/agent/runs/{run_id}` | run state and receipts |
| POST | `/api/agent/runs/{run_id}/cancel` | request cancellation |
| GET | `/api/agent/runs/{run_id}/events` | SSE stream; supports `after=<seq>` replay |
| GET | `/api/agent/capabilities` | built-in tool catalogue and permission scope |

Start a message with:

```json
{
  "content": "Explain eigenvectors in one sentence.",
  "mode": "ask",
  "model_id": "study",
  "context_type": "note",
  "context_id": "01M5..."
}
```

`mode` is `ask` or `work`. `context_type` is `workspace`, `course`,
`assignment`, or `note`; the selected context is redacted and treated as
untrusted data. Work mode can choose one built-in action: workspace search,
artifact creation, note summary, or assignment checklist breakdown. It never
gets shell execution, external sharing, or delete tools.

SSE event names are `message_started`, `message_delta`, `status_changed`,
`tool_started`, `tool_progress`, `tool_completed`, `tool_failed`,
`artifact_created`, `usage_updated`, `message_completed`, `message_failed`, and
`generation_cancelled`. Every event has a monotonically increasing `seq` in its
data payload. `message_delta` carries `{ "text": "..." }`; final events carry the
persisted message content/status.

Only one run may be active per conversation. A second send returns
`409 chat_busy`. Runs left active when the app exits are marked `interrupted` at
the next startup; partial content is preserved. Local cancellation stops the
stream and marks the run cancelled, but an upstream provider HTTP request may
finish (B-077). External MCP/plugin installation is not available (B-073).

## Data

All data endpoints are local-only and never return the AI key.

JSON export is metadata-only by default. `GET /api/data/export/json?include_files=1`
adds `content_base64` to attachments and artifacts up to an 8 MB raw-file budget
and reports skipped files in `file_warnings`. Note records include a `summaries`
history array. Import restores embedded files and summary records.

`GET /api/data/summary` returns counts and the local backup list:

```json
{
  "counts": {
    "courses": 3,
    "assignments": 9,
    "notes": 14,
    "artifacts": 6,
    "attachments": 2,
    "agent_runs": 31
  },
  "backups": [
    {
      "name": "kivora-backup-20261021-180000-ABC123.zip",
      "size_bytes": 428193,
      "created_at": "2026-10-21T18:00:00Z",
      "download_url": "/api/data/backups/kivora-backup-20261021-180000-ABC123.zip"
    }
  ],
  "reset_phrase": "DELETE ALL DATA"
}
```

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/data/export/json` | full JSON export; `?include_files=1` embeds base64 files |
| GET | `/api/data/export/csv` | assignments-only CSV |
| GET | `/api/data/export/zip` | JSON + CSV + config + artifact/attachment files |
| POST | `/api/data/import?dry_run=false` | multipart `file`; `.json` or `.csv` |
| GET | `/api/data/backups` | list backups |
| POST | `/api/data/backup` | create a consistent local backup |
| GET | `/api/data/backups/{name}` | download a backup |
| DELETE | `/api/data/backups/{name}` | delete a backup; returns `204` |
| POST | `/api/data/restore` | multipart `file`; validated backup ZIP |
| POST | `/api/data/reset` | `{ "confirmation": "DELETE ALL DATA" }` |

Import JSON accepts:

```json
{
  "format": "kivora-export",
  "version": 1,
  "courses": [{ "id": "old-id", "name": "CS 101" }],
  "assignments": [
    {
      "course_id": "old-id",
      "title": "Problem set 1",
      "due_at": "2026-11-01T23:59:00-04:00",
      "status": "todo",
      "priority": "med",
      "checklist": ["Read", "Draft"]
    }
  ],
  "notes": [
    { "course_id": "old-id", "title": "Week 1", "body": "Notes" }
  ]
}
```

Nested `course.assignments` and `course.notes` are also accepted. Assignments
CSV requires `title`, `due_at`/`dueAt`, and a course reference (`course`,
`course_name`/`courseName`, or `course_id`); `courseCode`, `courseTerm`, and
`checklist` (semicolon-separated) are supported.

Import validation is all-or-nothing. Errors are returned as:

```json
{
  "detail": {
    "code": "invalid_import",
    "message": "The import has errors. Nothing was written.",
    "errors": [{ "row": "assignments[2]", "message": "due_at is required" }]
  }
}
```

Backups include a SQLite snapshot, artifacts, attachments, and non-secret
config. Restore validates ZIP paths, the manifest, SQLite integrity, and the
Kivora table set, creates a safety backup, then replaces the workspace. The UI
reloads afterward. Invalid backups return `422 invalid_backup`.

Reset requires the exact phrase and returns the empty workspace summary.

## Audit

`GET /api/audit?limit=100` returns recent agent runs and artifacts. Optional
filters are `agent_type`, `status`, and `days` (1–3650); the status filter is
sent as `status` and applies to agent runs, while `days` applies to both runs
and artifact creation. Notes export includes an `attachments` list and a
compatibility `attachment` field for the first file; ZIP exports include every
attachment binary.

```json
{
  "runs": [
    {
      "id": "01M5...",
      "agent_type": "summarize",
      "status": "ok",
      "input_ref_type": "note",
      "input_ref_id": "01M5...",
      "input_title": "Week 1",
      "provider": "openrouter",
      "model": "minimax/minimax-m3.1-flash:free",
      "input_tokens": 820,
      "output_tokens": 92,
      "duration_ms": 3120,
      "error_code": null,
      "started_at": "2026-10-21T18:00:00Z",
      "finished_at": "2026-10-21T18:00:03Z"
    }
  ],
  "artifacts": [
    {
      "id": "01M5...",
      "title": "Revision plan",
      "format": "docx",
      "status": "ready",
      "size_bytes": 37420,
      "created_at": "2026-10-21T18:00:00Z"
    }
  ]
}
```

No prompt body or key is returned.

## Courses

`GET /api/courses` returns active courses with assignment counts:

```json
[
  {
    "id": "01M5...",
    "name": "CS 101 — Introduction to Computing",
    "code": "CS 101",
    "term": "Fall 2026",
    "color": "#2563EB",
    "description": "Room 204",
    "position": 1,
    "assignment_count": 2,
    "open_assignment_count": 1,
    "created_at": "2026-10-20T14:00:00Z",
    "updated_at": "2026-10-20T14:00:00Z"
  }
]
```

`POST /api/courses`:

```json
{
  "name": "CS 101 — Introduction to Computing",
  "code": "CS 101",
  "term": "Fall 2026",
  "color": "#2563EB",
  "description": "Room 204"
}
```

`GET /api/courses/{id}`, `PATCH /api/courses/{id}`, and `DELETE
/api/courses/{id}` follow the same shape. Deleting a course is a soft delete
and hides its assignments and notes.

## Assignments

`GET /api/assignments` accepts `course_id`, `status` (`todo`, `doing`, `done`),
`from_date`, and `to_date` (`YYYY-MM-DD`). It returns summaries with checklist
progress.

`POST /api/assignments`:

```json
{
  "course_id": "01M5...",
  "title": "Problem set 3",
  "description": "Chapter 4, questions 1–8.",
  "due_at": "2026-10-25T23:59:00Z",
  "timezone": "America/Toronto",
  "status": "todo",
  "priority": "high",
  "checklist": ["Read chapter 4", "Draft answers", "Submit"]
}
```

`due_at` must include a UTC offset. Times are stored in UTC and displayed in the
profile timezone.

`GET /api/assignments/{id}` includes the checklist. `PATCH
/api/assignments/{id}` updates fields. `PATCH /api/assignments/{id}/status`
accepts `{ "status": "doing" }`. Manual order is persisted with
`PUT /api/assignments/order`:

```json
{
  "course_id": "01M5...",
  "assignment_ids": ["01M5...", "01M5...", "01M5..."]
}
```

The list must contain every active assignment in that course exactly once.
Checklist items use:

- `POST /api/assignments/{id}/checklist` with `{ "text": "..." }`
- `PATCH /api/assignments/{id}/checklist/{itemId}` with `{ "done": true }`
- `DELETE /api/assignments/{id}/checklist/{itemId}`

## Dashboard, Upcoming, Calendar

`GET /api/dashboard`:

```json
{
  "timezone": "America/Toronto",
  "today": [],
  "next_days": [
    { "date": "2026-10-21", "items": [] }
  ],
  "recent_notes": [],
  "counts": {
    "courses": 2,
    "assignments": 5,
    "due_this_week": 3
  }
}
```

`GET /api/upcoming?days=7` returns `{ timezone, days: [{ date, items }] }`.

`GET /api/calendar?month=2026-10` returns `{ month, timezone, days: [{ date,
count, items }] }` for every day in the month.

`GET /api/calendar/range?start=2026-10-19&days=7` returns `{ timezone, days:
[{ date, items }] }` for an arbitrary local-date range (1–62 days). Week view
uses this endpoint so ranges can cross month and year boundaries.

## Notes

`GET /api/notes` accepts `course_id`, `assignment_id`, and `limit`. It returns
summaries, including tags:

```json
[
  {
    "id": "01M5...",
    "title": "Week 1",
    "updated_at": "2026-10-20T14:00:00Z",
    "course_id": "01M5...",
    "course_name": "CS 101",
    "course_color": "#2563EB",
    "assignment_id": null,
    "assignment_title": null,
    "has_attachment": false,
    "attachment_count": 0,
    "tags": ["biology", "lecture"]
  }
]
```

`POST /api/notes`:

```json
{
  "title": "Week 1",
  "body": "# Lecture 1\n\nWhat is computation?",
  "course_id": "01M5...",
  "assignment_id": null,
  "tags": ["biology", "lecture"]
}
```

Notes accept up to 8 tags of 1–24 characters. Tags are trimmed,
whitespace-normalized, and deduplicated case-insensitively.

`GET /api/notes/{id}` returns the full note, including `version`, `body_bytes`,
`last_saved_at`, `attachments`, the backward-compatible first-file `attachment`,
`summary` (the latest AI summary, or `null`), `summary_version`,
`summary_stale`, and `tags`.

`PATCH /api/notes/{id}` is the autosave endpoint:

```json
{
  "title": "Week 1 — revised",
  "body": "Updated body",
  "course_id": "01M5...",
  "assignment_id": null,
  "version": 2
}
```

`version` is required. A stale version returns `409`:

```json
{
  "detail": {
    "code": "stale_note",
    "message": "This note changed elsewhere. Reload the saved version.",
    "server_version": 3,
    "server_body": "The current saved body"
  }
}
```

`DELETE /api/notes/{id}` soft-deletes the note and removes all of its
attachments.

## Attachments

`POST /api/notes/{id}/attachment` is `multipart/form-data` with a `file` field.
Allowed: PDF, PNG, JPEG, TXT, MD. Maximum 10 MB per file, 12 files per note.

`GET /api/notes/{id}/attachments` returns every attachment in upload order.

`GET /api/notes/{id}/attachment` remains as a compatibility endpoint and returns
the first attachment.

`DELETE /api/attachments/{id}` removes one attachment and its stored file.

`DELETE /api/notes/{id}/attachment` remains as a compatibility endpoint and
removes every attachment on the note.

`GET /api/attachments/{id}/blob` streams the file. Add `?inline=1` for an inline
preview; the default is `Content-Disposition: attachment`.

## Search

`GET /api/search?q=midterm&type=note&limit=15&offset=0`

- `q` must be 2–200 characters.
- `type` may be repeated: `note`, `assignment`, `course`.
- `limit` is 1–200 and `offset` is 0–5000.
- Results are ranked with SQLite FTS5 `bm25`.
- Snippets use `[[...]]` markers; the UI renders them as React `<mark>`
  elements, not raw HTML.
- The response now includes `total`, `offset`, `limit`, and `fallback`.
- If FTS5 returns no matches, `fallback: true` indicates bounded substring
  results. The Search page labels these as approximate.

```json
{
  "total": 1,
  "offset": 0,
  "limit": 50,
  "fallback": false,
  "results": [
    {
      "kind": "note",
      "id": "01M5...",
      "title": "Midterm notes",
      "snippet": "[[Midterm]] notes …",
      "rank": -1.2,
      "updated_at": "2026-10-20T14:00:00Z",
      "due_at": null,
      "course_name": "CS 101",
      "course_color": "#2563EB"
    }
  ]
}
```

## Diagnostics

`GET /api/diagnostics`

```json
{
  "data_dir": "C:\\Users\\Maya\\AppData\\Local\\Kivora",
  "database_bytes": 229376,
  "artifacts_bytes": 43184,
  "disk_free_bytes": 185410166784,
  "keyring_available": true,
  "version": "0.1.0"
}
```

`POST /api/diagnostics/open-data-dir` opens the folder in Explorer/Finder.
