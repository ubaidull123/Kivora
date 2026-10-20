# 14 — Plugin and Capability System

> **Audience.** The implementation agent that builds the v1 capability
> registry, every future author of a first-party capability, and any
> reviewer who needs to know what is and is not a "plugin" in Cogstone.
>
> **Canonical dependencies.** `_CONTEXT.md` (locked decisions D-09, D-10,
> D-11, D-12, D-13), `13_ARTIFACT_GENERATION.md` (the `ArtifactAdapter`
> is one kind of capability), `04_DATA_MODEL_AND_API.md` (the
> `CapabilityRun` row is the canonical audit record), and
> `05_SECURITY_PRIVACY_ACCESSIBILITY.md` (the permission vocabulary and
> the threat model). This doc does not duplicate their content; it
> defines the plugin-shaped surface that sits between the runtime and
> those subsystems.
>
> **Style rule.** Precise, exhaustive, no marketing. The doc is read by
> an engineer who has not seen the codebase.

---

## 1. Open-ended discovery

A "plugin" in Cogstone is anything that turns a user request into a
result through code that is not the core Next.js app. Before designing
the registry, we enumerated candidate capabilities by the user outcome
they serve, scored each on value / effort / risk, and decided v1 fit.
The full set is the long tail the registry is *shaped* to support; only
the rows marked **P0** are built in the six-day sprint.

Scoring legend:

- **Value (V):** H = unlocks a JTBD the user picked us for; M = nice to
  have; L = polish.
- **Effort (E):** H = more than 1 day end-to-end with tests; M = half a
  day; L = a few hours.
- **Risk (R):** H = touches security, AI, or external network; M =
  touches a new code path; L = isolated.
- **v1 fit:** P0 = in the six-day release; P1 = in the next minor
  release; Later = explicitly out of the v1 plan.

### 1.1 Cluster: Organize

Helpers that turn a student's raw material (syllabi, scattered notes,
deadlines in their head) into structured state in Cogstone.

| Name | Description | V | E | R | v1 | Reason |
| --- | --- | :-: | :-: | :-: | :-: | --- |
| `syllabus.parse` | Pull dates, assignments, weightings out of a PDF syllabus using deterministic regex + table extraction. | H | H | M | P1 | High value but PDF parsing has a long tail; needs a real eval set. |
| `assignment.import.csv` | Map a CSV of "Class, Assignment, Due" to Courses + Assignments with conflict warnings. | H | M | L | **P0** | Already promised in FR-11. Built as a thin capability, not magic. |
| `assignment.bulk.create` | "Create five assignments for this course" — a list-driven wrapper. | M | L | L | Later | Small win, easy to add once the registry exists. |
| `note.tag.suggest` | Read a note and propose 1–3 course tags from the body. | L | M | L | Later | Requires the user to have a tagging model; we do not (D-17). |
| `week.rollover` | On Sunday night, archive the last week's notes into a read-only bundle per course. | M | M | M | Later | Background job that needs a cron path; defer. |

### 1.2 Cluster: Generate

The "Create…" affordance. Produces a real downloadable file linked to
a note or an assignment.

| Name | Description | V | E | R | v1 | Reason |
| --- | --- | :-: | :-: | :-: | :-: | --- |
| `markdown.write` | Write a Markdown file (the trivial baseline). | H | L | L | **P0** | Sanity capability. |
| `html.write` | Convert Markdown → standalone HTML. | H | L | L | **P0** | One shared dep with `markdown.write`. |
| `pdf.write` | Build a print-ready PDF (report, study guide). | H | H | M | **P0** | Day-2 spike in `09 §A-04`. |
| `docx.write` | Build a real DOCX (headings, lists, tables, citations). | H | H | M | **P0** | A-13 says DOCX is the most-asked-for. |
| `pptx.write` | Build a PPTX deck from an outline. | H | M | M | **P0** | `pptxgenjs` is mature. |
| `xlsx.write` | Build an XLSX (formulas, styling, named ranges). | H | M | M | **P0** | `exceljs` is mature. |
| `csv.write` | Write a CSV from a 2-D array. | H | L | L | **P0** | Trivial; needed for grade exports. |
| `json.write` | Write structured JSON (a 2-D array, a quiz, a config). | H | L | L | **P0** | Sanity capability. |
| `ipynb.write` | Build a `.ipynb` notebook with a `validate()`-passing JSON. | H | M | L | **P0** | Generate-only; never execute (D-11). |
| `code.python.write` | Emit a single `.py` file with a shebang and a docstring. | M | L | L | **P0** | Students do hand in `.py` files. |
| `code.js.write` | Emit a single `.js` file. | M | L | L | **P0** | Same. |
| `code.ts.write` | Emit a single `.ts` file with strict-mode header. | M | L | L | **P0** | Same. |
| `code.sql.write` | Emit a single `.sql` file. | M | L | L | **P0** | Common homework format. |
| `diagram.mermaid.write` | Render a Mermaid source to SVG via `mmdc`. | H | M | M | **P0** | A-08 spike gates this. |
| `bundle.zip.write` | Bundle several artifacts into one ZIP. | M | M | L | **P0** | Used by export. |
| `odp.write` | LibreOffice ODP slides. | L | M | L | Later | Subset of PPTX demand. |
| `tex.write` | LaTeX source. | L | M | L | Later | Niche; demands a different preview story. |
| `epub.write` | EPUB for reading lists. | L | H | L | Later | Library churn; not Day-6 material. |

### 1.3 Cluster: Study

Helpers that turn material the student already has into something
they can study from.

| Name | Description | V | E | R | v1 | Reason |
| --- | --- | :-: | :-: | :-: | :-: | --- |
| `ai.summarize` | Compress a note to 3 bullets. | H | M | H | **P0** | One of three AI agents. |
| `ai.breakdown` | Turn an assignment brief into a 3–7 item checklist. | H | M | H | **P0** | One of three AI agents. |
| `ai.create` | Take a plain-language request + format, plan the artifact, dispatch. | H | H | H | **P0** | The "Create…" brain. |
| `flashcard.write` | Export a deck to Anki `.apkg` or CSV. | M | M | M | P1 | Real but not Day 6. |
| `studyguide.compile` | Stitch 3–10 notes into one PDF study guide with sectioning. | M | M | L | P1 | Reuses `pdf.write`. |
| `quiz.generate` | Turn a note into a 5-question multiple-choice self-quiz. | M | M | M | P1 | Needs careful UX to not become a toy. |
| `voice.note` | Record a 30-second voice note that gets transcribed. | M | H | M | Later | Recording + transcription cost; defer. |
| `ocr.scan` | OCR a photographed page of notes into a Markdown note. | M | H | M | Later | NG6 / "not in v1" per `01 §2`. |

### 1.4 Cluster: Integrate

Capabilities that reach outside the app. v1 only ships `noop` and
`openai-compat` connectors; the rest are listed so the registry shape
does not need to change later.

| Name | Description | V | E | R | v1 | Reason |
| --- | --- | :-: | :-: | :-: | :-: | --- |
| `connector.noop` | A do-nothing connector used in tests and offline demos. | H | L | L | **P0** | Always required. |
| `connector.openai-compat` | A connector that talks to any OpenAI-compatible chat-completions endpoint. | H | M | H | **P0** | One switch enables OpenAI / Together / Groq / local llama.cpp. |
| `lms.canvas.import` | Pull assignments from Canvas. | M | H | H | Later | NG6 / "not in v1". |
| `lms.moodle.import` | Same for Moodle. | M | H | H | Later | NG6. |
| `lms.googleclassroom.import` | Same for Google Classroom. | M | H | H | Later | NG6. |
| `storage.s3.upload` | Push an artifact to a user-provided S3 bucket. | M | M | M | P1 | Useful for graduates; needs a consent flow. |
| `github.import` | Pull a public repo's README and a few files into a note. | L | M | M | Later | Niche. |
| `zotero.cite` | Talk to a Zotero Web API for citation lookup. | M | M | M | Later | We defer citation management (NG8). |

### 1.5 Cluster: Extend

Capabilities that add new behavior without producing a file.

| Name | Description | V | E | R | v1 | Reason |
| --- | --- | :-: | :-: | :-: | :-: | --- |
| `reminder.schedule` | Schedule a "due in 24h" notification for an assignment. | M | M | M | P1 | Needs a notification subsystem we do not have in v1. |
| `shortcut.run` | A user-defined macro: run capability A then capability B. | M | M | M | Later | P1 in the form of `skill.run` (see §2.4). |
| `mindmap.write` | Emit a Markua/markmap-style HTML mind map. | L | M | L | Later | Niche; can be a `html.write` variant. |
| `citation.bibtex.import` | Parse a BibTeX file into structured reference rows. | M | M | L | P1 | We do store refs in v1, but no inter-citation (NG8). |
| `theme.custom` | Apply a user-supplied color theme. | L | L | L | Later | Cosmetic. |

The list is intentionally longer than v1 will ever build. It exists so
that when someone proposes a new capability, the *first* question is
"which row of the table is this?" not "what shape does it take?".

---

## 2. Taxonomy

The single most common bug in plugin systems is letting the word
"plugin" mean five different things. Cogstone is small enough to keep
this clean. There are four kinds of extension in the long-term design,
and v1 collapses all four behind one `Capability` interface so that the
surface is the same regardless of what an extension actually is.

### 2.1 Plugin

A **plugin** is a logical capability module that produces a result from
an input. It is a *unit of work* with a contract. The "summarize this
note" agent is a plugin. The "render this Mermaid to SVG" adapter is a
plugin. A plugin is identified by an `id`, declares its inputs and
outputs as Zod schemas, and runs in the host process (v1).

### 2.2 Adapter

An **adapter** is a plugin whose output is a *file*. Concretely, an
adapter is any plugin that produces a `BlobStore` key as its primary
output. `docx.write`, `pdf.write`, and `ipynb.write` are adapters. The
`ArtifactAdapter` type defined in `13_ARTIFACT_GENERATION.md` is a
subtype of `Capability`: it adds a `mimeType: string` and an
`extension: string` so the file-serving layer can set `Content-Type`
and `Content-Disposition` without knowing anything about the plugin
that produced the blob.

The v1 code does **not** ship a separate `Adapter` interface. A plugin
that returns a blob is just a plugin that returns a blob. The
`Capability.outputSchema` is the only thing the registry needs.

### 2.3 Connector

A **connector** is a plugin that talks to an *external service* the
runtime knows about. The connector surface is shaped separately because
(a) it carries credentials and (b) it is configured *globally* per
deployment, not per user. v1 ships exactly two connectors:

- `connector.noop` — always available, returns deterministic
  stub outputs, used in tests and offline mode.
- `connector.openai-compat` — configured at deploy time with a base
  URL, a model name, and an API key from the environment. It exposes a
  `chat(messages, opts)` method that all three AI plugins call.

A connector is *not* a user-installable thing in v1. The list of
connectors is fixed by the deployment. The capability registry can
disable a connector, but cannot add a new one without a release.

### 2.4 Skill / workflow

A **skill** (or workflow) is a recipe that calls several capabilities
in sequence, with control flow ("if summarize returned <100 chars,
fall back to a local extractive summary"). Skills are a v1.1 feature.
The reason to call them out now is that the registry's `run` method
takes a single `id` and a single input, which is *not* enough to
express a skill. v1.1 will add a `runSequence(steps: SkillStep[])`
method on the registry without changing the `Capability` interface.

### 2.5 v1 collapse

In v1:

- There is exactly one TypeScript interface, `Capability`, defined in
  §3. Plugins, adapters, and connectors all implement it.
- Connectors expose additional methods on a `connector` field, but
  those methods are not called through `run`. They are called by other
  capabilities via dependency injection.
- "Skill" is a doc word, not a code construct. The v1 Creator agent
  executes a skill by calling the registry's `run` once per step.

This collapse is deliberate. The cost of *not* collapsing is four
interfaces that all share 80% of their fields, and a registry that
needs a union type. The cost of *collapsing* is that v1 has to
de-duplicate later (§5).

---

## 3. Capability contract

The contract is what every capability, first-party or future
third-party, must satisfy. The TypeScript shape and the JSON manifest
are the same thing in two notations.

### 3.1 TypeScript interface (canonical)

```ts
import { z } from 'zod';

/** Versioned, type-checked contract for every Cogstone capability. */
export interface Capability<I = unknown, O = unknown, C = unknown> {
  /** Stable id, lowercase dotted, e.g. "ai.summarize" or "docx.write". */
  readonly id: string;

  /** Human-readable name shown in /settings/capabilities. */
  readonly name: string;

  /** Semver. Breaking change = major bump. */
  readonly version: string;

  /** One-line description. Shown in the registry list and consent UI. */
  readonly description: string;

  /**
   * The permission strings this capability will exercise at runtime.
   * Used by the consent flow. Format: "<resource>.<action>".
   * Example: ["notes.read", "ai.summarize", "external.http"].
   */
  readonly declaredPermissions: readonly string[];

  /** Network policy. 'none' = cannot open sockets. 'allowlist:<hosts>'
   *  = only those exact host strings are reachable. */
  readonly network: 'none' | `allowlist:${string}`;

  /**
   * Zod schema for the input. Validated by the registry before
   * capability.run is called. A failing validation is logged as a
   * "bad-request" CapabilityRun and never reaches the capability.
   */
  readonly inputSchema: z.ZodType<I>;

  /**
   * Zod schema for the output. Validated by the registry after
   * capability.run returns. A failing validation is logged as a
   * "malformed-output" CapabilityRun, the run is recorded as a
   * failure, and the user sees a calm "this did not finish" message.
   */
  readonly outputSchema: z.ZodType<O>;

  /**
   * Optional Zod schema for capability-specific configuration. The
   * config is supplied at registration time (deploy-time for
   * connectors) and is read-only at run time. The capability receives
   * it via ctx.config, never via process.env.
   */
  readonly configSchema?: z.ZodType<C>;

  /**
   * Cheap, side-effect-free check that the capability can run.
   * Runs every 60 s on the worker. Must complete in <2 s. Must not
   * perform real work. A failing health check does not throw;
   * it returns { ok: false, reason }.
   */
  healthcheck(ctx: CapabilityContext): Promise<Health>;

  /**
   * Perform the capability. The implementation must:
   *   - never read process.env directly;
   *   - never write to stdout/stderr except via the ctx.logger;
   *   - never mutate the input;
   *   - return a result, not throw (see §8);
   *   - be idempotent for a given (idempotencyKey, input) pair.
   *
   * `ctx.user` is the authenticated user. The capability must not
   * trust any other field of ctx for identity.
   */
  run(
    input: I,
    ctx: CapabilityContext<C>,
  ): Promise<CapabilityResult<O>>;
}
```

The `CapabilityContext` and `CapabilityResult` types:

```ts
export interface CapabilityContext<C = unknown> {
  /** Authenticated user id (ULID). Stable for the lifetime of the run. */
  user: { id: string; email: string; tz: string };

  /**
   * Capability-specific config, validated against configSchema at
   * registration time. The registry guarantees this is the *same*
   * config across calls within a deploy.
   */
  config: C;

  /** Logger that auto-redacts secrets (see §7). */
  logger: CapabilityLogger;

  /** AbortSignal that fires on timeout, on user cancel, and on
   *  worker shutdown. The capability must check ctx.signal at any
   *  await that may block >100 ms. */
  signal: AbortSignal;

  /**
   * Idempotency key for this run. Two runs with the same key and
   * the same input must return the same output. The registry
   * dedupes; the capability can still use the key for its own caches.
   */
  idempotencyKey: string;

  /** Granted permission set for this run, in addition to the
   *  capability's declaredPermissions. See §6. */
  grantedPermissions: ReadonlySet<string>;
}

export type CapabilityResult<O> =
  | { ok: true; output: O; usage?: { tokensIn?: number; tokensOut?: number; ms?: number } }
  | { ok: false; error: CapabilityError };

export type CapabilityError =
  | { kind: 'input-invalid';    issues: z.ZodIssue[] }
  | { kind: 'output-malformed'; issues: z.ZodIssue[] }
  | { kind: 'permission-denied'; permission: string; reason: string }
  | { kind: 'dependency-failed'; dependency: string; cause: string }
  | { kind: 'timeout';           ms: number }
  | { kind: 'cancelled';         reason: 'user' | 'shutdown' }
  | { kind: 'internal';          message: string; stack?: string };
```

### 3.2 JSON manifest (for future use)

In v1 the manifest is generated at build time and checked into the
repo. The schema is stable so that v1.1 can ship a real `plugin.json`
without rewriting this doc.

```json
{
  "$schema": "https://cogstone.app/schemas/capability-manifest.v1.json",
  "id": "docx.write",
  "name": "DOCX (Word) writer",
  "version": "1.2.0",
  "entry": "./dist/capabilities/docx-write.js",
  "description": "Builds a real .docx file from a Markdown body and a small options object.",
  "permissions": [
    "notes.read",
    "artifacts.write"
  ],
  "network": "none",
  "inputSchemaRef":  "./schemas/docx-write.input.json",
  "outputSchemaRef": "./schemas/docx-write.output.json",
  "configSchemaRef": "./schemas/docx-write.config.json",
  "compatibility": {
    "minAppVersion": "1.0.0",
    "maxAppVersion": "1.x"
  },
  "healthcheck": {
    "intervalMs": 60000,
    "timeoutMs": 2000
  },
  "author": {
    "kind": "first-party",
    "team": "core",
    "contact": "core@cogstone.app"
  }
}
```

The `inputSchemaRef` and friends are *not* loaded at run time. They are
validated at registration time against the Zod schemas exported by the
TS module. The JSON is the human-readable artifact of those schemas;
Zod is the source of truth.

### 3.3 Rules every capability must follow

1. **Inputs are immutable.** A capability that mutates `input` is
   broken; the registry tests for this.
2. **Outputs are JSON-serializable.** A blob is referenced by its
   `BlobStore` key; the bytes are not in the output. The user-facing
   file is fetched by the `Artifact` row's `blobKey`.
3. **No `console.log`.** Use `ctx.logger`. `console` is a debug surface
   that bypasses redaction.
4. **No `process.env` reads.** Config comes from `ctx.config`. Secrets
   are not in `process.env` in the first place (see §7).
5. **No `setTimeout` without honoring `ctx.signal`.** A capability
   that ignores cancellation will be killed by the registry's overall
   timeout, which produces a confusing "timeout" error in the UI.
6. **Errors are returned, not thrown.** Throwing is reserved for
   programmer errors (e.g. "you forgot to pass `inputSchema`"). Anything
   that can fail at run time is a `CapabilityError`.
7. **Idempotency.** Given the same `idempotencyKey` and the same
   `input`, the capability must return the same `output`. The registry
   dedupes; the capability still has to be honest.

---

## 4. Registry and management UX

The registry is the *only* object the rest of the app talks to. The
rest of the app does not import capability modules directly.

### 4.1 `CapabilityRegistry` interface

```ts
export interface CapabilityRegistry {
  /** List every registered capability, with current state. */
  list(filter?: {
    enabledOnly?: boolean;
    healthyOnly?: boolean;
    tag?: 'plugin' | 'adapter' | 'connector' | 'ai';
  }): Promise<CapabilityStatus[]>;

  /** Fetch one capability by id. Throws CapabilityNotFound. */
  get(id: string): Promise<Capability>;

  /** Look up the manifest, including on-disk health history. */
  describe(id: string): Promise<CapabilityManifestView>;

  /**
   * Enable a capability for the current user. Default-deny: a
   * capability starts disabled. A user can enable only if the
   * capability's declaredPermissions are within the user's role.
   * Returns a list of permissions the user is about to grant.
   */
  enable(id: string, opts: { userId: string }): Promise<ConsentTicket>;

  /** Disable a capability for the current user. Does not touch
   *  global config (e.g. the AI provider key is not unset). */
  disable(id: string, opts: { userId: string }): Promise<void>;

  /**
   * Run a capability. Validates input, validates output, applies
   * rate limits, records a CapabilityRun row, and returns the result.
   * On success, returns the output. On failure, returns CapabilityError.
   *
   * The `idempotencyKey` is REQUIRED. The client may generate it
   * (UUIDv7) or omit it to let the registry mint one and return it
   * in the response (so a retried call can reuse it).
   */
  run<O>(id: string, input: unknown, ctx: {
    user: { id: string; email: string; tz: string };
    idempotencyKey?: string;
  }): Promise<CapabilityRunResult<O>>;

  /** List recent runs of a capability, scoped to one user. */
  recentRuns(id: string, opts: {
    userId: string;
    limit?: number;
    cursor?: string;
  }): Promise<CapabilityRunSummary[]>;
}
```

The registry is a singleton in the worker process and a *per-request*
instance on the web tier. The web tier never calls `run` directly; it
posts a job to BullMQ and the worker holds the singleton.

### 4.2 Data flow

```mermaid
flowchart LR
  UI[/settings/capabilities<br/>or Create prompt] -->|HTTP| API[Next.js Route Handler]
  API -->|enqueue| Q[(BullMQ queue<br/>capability.run)]
  Q --> W[Worker process]
  W -->|call| Reg[CapabilityRegistry]
  Reg -->|get| Caps[(Registered<br/>capabilities)]
  Reg -->|invoke| Cap[Capability.run]
  Cap -->|read| Notes[(Notes / Assignments)]
  Cap -->|write| Blob[(BlobStore)]
  Cap -->|talk| Conn[Connector]
  Reg -->|record| DB[(CapabilityRun)]
  Reg -->|every 60s| HC[Healthcheck loop]
  HC -->|update| DB
  Reg -->|return| W
  W -->|complete| API
  API -->|SSE or poll| UI
  Blob -->|download link| UI
```

The UI is a `polling or SSE` consumer because v1 does not promise
real-time push. The polling interval is 1 s while a run is in flight
and off when no run is active.

### 4.3 Management UI: `/settings/capabilities`

The page is a single column on mobile, a two-column layout on desktop
(list on the left, detail on the right). Each row shows:

- **Name and id** (id in mono).
- **Status badge.** One of:
  - `On · healthy` (green dot) — the user has it enabled, last run
    succeeded, healthcheck is passing.
  - `On · unhealthy` (amber dot) — the user has it enabled but the
    healthcheck is failing or the last 3 runs failed.
  - `On · auto-disabled` (red dot) — three consecutive failures, the
    registry disabled it for this user. A "Re-enable" link is shown.
  - `Off` (gray dot) — the user has not opted in.
- **Permissions.** A row of small badges, one per declared permission,
  e.g. `notes.read`, `artifacts.write`, `ai.summarize`. Hovering a
  badge shows what the permission grants.
- **Last run.** Relative time and a single word: `2 min ago · ok`,
  `12 min ago · timeout`, `never`.
- **Last failure.** If any, the error kind in plain English:
  `dependency-failed: openai-compat returned 503`. No stack traces in
  the UI.
- **Actions.**
  - `Enable` (if off) — opens the consent screen (§6).
  - `Disable` (if on) — one click, no confirmation.
  - `Test` (always) — runs the capability against a built-in fixture
    and shows the result inline. The test run is recorded as a
    `CapabilityRun` with `kind: 'self-test'`.
  - `Recent runs` (expand) — last 10 runs, each row: time, input size,
    output size, duration, outcome, error kind if any. Clicking a row
    opens the full `CapabilityRun` JSON in a side sheet.

The page is gated by the same auth as the rest of the app. There is
no "admin" view in v1; the only admin action is `disable` and is
scoped to the user's own enabled set. Global capability flags (e.g.
"AI is off for the whole deployment") live in env config and are
described in `08_OPENCODE_PLAYBOOK.md`.

### 4.4 Route summary

- `GET /api/capabilities` — list (the user's view).
- `GET /api/capabilities/:id` — describe.
- `POST /api/capabilities/:id/enable` — returns a `ConsentTicket`.
- `POST /api/capabilities/:id/enable/confirm` — body: `{ ticketId,
  acknowledged: true }`. Returns `{ ok: true }` or a permission error.
- `POST /api/capabilities/:id/disable` — one call, idempotent.
- `POST /api/capabilities/:id/run` — enqueues a job. Returns
  `{ runId, idempotencyKey }`.
- `GET /api/capabilities/:id/runs` — `recentRuns`.
- `GET /api/capabilities/:id/runs/:runId` — single run detail.

All routes are user-scoped. There is no `GET /api/capabilities` that
returns another user's enabled set; the registry enforces that at the
data layer, not in middleware.

---

## 5. Extension mechanism

v1 is the simplest viable thing. The graduation path to v1.1 and v2 is
documented here so we do not invent a new shape when we get there.

### 5.1 v1: in-process TypeScript modules (chosen)

A capability is a TypeScript module that exports a `Capability`
object. The registry imports the module at boot, validates the Zod
schemas by parsing a known fixture, and registers the capability.
Failures to load a module abort the boot of the worker process with a
loud error; we never start a worker that has a broken capability.

Boot order:

1. Load env config.
2. For each capability directory in `src/capabilities/<id>/`:
   1. Import the module.
   2. Validate `inputSchema`, `outputSchema`, optional `configSchema`
      by parsing the capability's golden fixture.
   3. Call `healthcheck` once. If it returns `ok: false`, log a
      warning and skip registration.
   4. Register in the singleton.
3. Start the healthcheck loop (60 s).
4. Start the BullMQ worker.
5. Return ready.

Pros:

- Type-checked. A `Capability` whose `outputSchema` does not match its
  return type fails to compile.
- No IPC. Fast. Simple to test.
- No remote trust. Every capability is in the same repo and the same
  review.

Cons:

- A bug in one capability can crash the worker.
- No hot-reload; a deploy is required to add a capability.
- No third-party install.

### 5.2 v1.1: subprocess adapter

When we need third-party install or fault isolation, we graduate to a
subprocess model. The graduation triggers (all of these must be true):

1. We have at least one internal team asking to ship a capability
   outside the main repo.
2. We have a concrete user request for a third-party capability that
   cannot be first-party.
3. We have 2+ days of engineering time to build the harness and the
   permission redaction layer.

In v1.1, a capability is a child Node process. The registry spawns it
on first use and keeps it alive. The IPC is **stdio JSON-RPC 2.0** with
a strict method set:

- `initialize` (registry → capability) — sends config, declared
  permissions, network allowlist. Capability returns its manifest and
  its Zod schemas (as JSON Schema).
- `healthcheck` (registry → capability) — capability returns
  `{ ok: true }` or `{ ok: false, reason }`.
- `run` (registry → capability) — sends `{ idempotencyKey, input,
  grantedPermissions }`. Capability returns `{ ok: true, output }` or
  a `CapabilityError`.
- `shutdown` (registry → capability) — capability exits 0.

A v1.1 run has a hard timeout enforced *by the parent*: the parent
sets a `setTimeout(timeoutMs, abort)` and aborts the JSON-RPC request
if the child has not returned. The child is required to honor
`AbortSignal` on every await.

The parent enforces a `process.env` allowlist before the child boots.
Only the keys the capability explicitly requests in its manifest are
inherited; everything else is stripped. This is the credential
isolation in §7.

### 5.3 v2: network adapter

We graduate to a network adapter only when subprocess isolation is not
enough, e.g. the capability needs to run on a different host (a
GPU box) or we want a real marketplace. The graduation triggers:

1. There is a regulatory reason to run AI inference in a separate
   trust domain.
2. We have a billing / metering story for paid third-party
   capabilities.
3. We have a key-management subsystem (HSM or at least KMS) so the
   network adapter can be authenticated.

A v2 adapter speaks HTTPS to a URL the registry knows about, with a
mutual-TLS client cert and a signed request. The protocol is the same
JSON-RPC shape as v1.1; only the transport changes. The registry's
network policy is a *positive* allowlist of hosts; a v2 capability
that tries to call a different host gets a 403 at the egress proxy.

### 5.4 What we are not building

- No `eval` of plugin code.
- No WASM sandbox in v1.
- No "install from URL" in v1 or v1.1.
- No capability-to-capability direct calls. A capability that needs
  another capability goes through the registry. This keeps the
  dependency graph small enough to reason about.

---

## 6. Permission model

Default-deny. A capability is *not* trusted to do anything until both
(a) the user has enabled it and (b) the user has acknowledged the
permission set the first time the capability runs.

### 6.1 Vocabulary

Permission strings are shaped `<resource>.<action>`. The vocabulary is
deliberately small. The full list as of v1:

| Permission | Grants | Notes |
| --- | --- | --- |
| `notes.read` | Read the user's notes. | The most-asked-for permission. |
| `notes.write` | Create or modify notes owned by the user. | |
| `assignments.read` | Read the user's assignments. | |
| `assignments.write` | Create or modify assignments. | |
| `courses.read` | Read the user's courses. | |
| `courses.write` | Create or modify courses. | |
| `artifacts.write` | Write to the user's BlobStore prefix. | |
| `artifacts.read` | Read the user's artifacts. | |
| `ai.summarize` | Invoke the Summarizer agent. | Per-user quota applies. |
| `ai.breakdown` | Invoke the Breakdown agent. | Per-user quota applies. |
| `ai.create` | Invoke the Creator agent. | Per-user quota applies. |
| `external.http` | Open a network connection. | Network policy restricts the host. |
| `storage.upload` | Push a blob to a user-configured external store. | P1; deferred. |
| `connector.invoke.<id>` | Use a specific connector. | Granted per connector, not globally. |

New permissions are added by appending a row to this table in
`05_SECURITY_PRIVACY_ACCESSIBILITY.md` and re-deriving the
`declaredPermissions` of every capability. A capability that needs a
permission not in the table fails the boot-time validation in §5.1.

### 6.2 Consent flow

The consent flow is the single most important UX in the capability
system. The principle: the user must see, in plain English, what is
about to happen, *before* it happens.

State per (user, capability):

- `disabled` (initial) — the user has not opted in. The capability is
  hidden from "Create…" results that depend on it.
- `pending-consent` — the user has clicked "Enable" but has not yet
  acknowledged the permission list. The capability is not yet
  runnable.
- `enabled` — the user has acknowledged. The capability is runnable.
- `auto-disabled` — three consecutive failures. The capability stays
  on the list but is not runnable until the user re-enables.

Transitions:

1. `disabled → pending-consent` on `POST /enable`. The server returns
   a `ConsentTicket` whose body is the *full* consent screen: name,
   one-line description, the permission list with one-line
   explanations, the data that will be sent to external services (if
   any), the rate limit, and a link to the audit log for this
   capability.
2. `pending-consent → enabled` on `POST /enable/confirm` with
   `acknowledged: true`. The server records a `ConsentGrant` row with
   a hash of the consent text and the user's id and timestamp.
3. `enabled → auto-disabled` on three consecutive failed runs (see
   §8). The user sees a notice and a "Re-enable" link.
4. `enabled → disabled` on `POST /disable` or on account deletion.
   The `ConsentGrant` row is preserved; it is a record of the user's
   past decision, not a future grant.

Every `run` records the permission set that was actually used. If a
capability declares `notes.read` and the run only touched the
assignment passed in, the `CapabilityRun` row still records
`notes.read` as granted, because that is the *capability's* declared
set, not a per-call usage log. (A per-call usage log is a P1
extension.)

### 6.3 What the consent screen looks like

The screen is a modal with five sections, in this order:

1. **What this is.** Capability name and one-line description.
2. **What it will do with your data.** A bulleted list, one per
   permission, in plain English. Example: "It will read your notes to
   turn them into a summary."
3. **What it will send to other services.** A bulleted list, one per
   `external.http` destination, with a sentence about what is sent.
4. **Limits.** The rate limit (e.g. "5 per minute, 50 per day") and
   the audit retention ("runs are kept for 90 days").
5. **Buttons.** "Enable" and "Cancel". Cancel returns the user to the
   previous screen with no state change.

The modal cannot be dismissed by clicking outside. The user must
click a button.

### 6.4 Re-consent

If a capability's `declaredPermissions` changes in a way that adds a
new permission, the user's `ConsentGrant` is invalidated and the
capability returns to `pending-consent` for that user. Removing a
permission does not invalidate. A major-version bump that changes
semantics invalidates regardless.

---

## 7. Security

The capability system is the largest attack surface in Cogstone after
the auth layer. The rules below are non-negotiable.

### 7.1 Least privilege per capability

Every capability declares the *minimum* permissions it needs. The
`declaredPermissions` of a capability is reviewed at PR time. A
capability that declares `notes.read` but only ever reads a single
field of a single note is acceptable; a capability that declares
`notes.write` for a one-time save is a code smell and is rejected in
review.

The registry checks, at boot, that the `declaredPermissions` of every
capability is a subset of the union of permissions the system
supports. A typo in `notes.read` is a boot failure.

### 7.2 Credential isolation

Capabilities do not read `process.env`. They do not read any
environment variable at run time. The configuration they receive has
been:

1. Loaded by the deploy from a secret store (1Password CLI in dev,
   Fly.io secrets in prod).
2. Validated against the capability's `configSchema`.
3. Frozen at registration time and passed to every `run` via
   `ctx.config`.

A capability that needs a credential declares it in `configSchema` as
a `z.string().min(1)`. The deploy supplies it once. The capability
never sees the raw environment, the keystore, or the secret backend.

### 7.3 Secret redaction in logs

`ctx.logger` is a wrapper around Pino with a redact list. The list
includes:

- All keys in `config` whose value matches a "looks like a key"
  heuristic (starts with `sk-`, contains `BEGIN PRIVATE KEY`, etc.).
- The literal strings `password`, `token`, `apiKey`, `api_key`,
  `authorization`, `cookie`, `set-cookie`.
- The contents of `input` and `output` are not redacted by default.
  Capabilities that pass secrets through input or output must wrap
  the field in a `z.string().brand<'Secret'>()` and add a custom
  redact rule. A test in the harness verifies the redaction.

### 7.4 Bounded network access

A capability declares `network: 'none' | 'allowlist:<hosts>'`. The
registry does not enforce this itself; the worker process does, by
intercepting `fetch` and `http.request` at the Node module level. A
capability with `network: 'none'` that calls `fetch` receives a
`PermissionError` thrown by the interceptor, which the registry
catches and turns into a `dependency-failed` CapabilityError.

In v1 we ship the interceptor as a thin wrapper:

```ts
// src/lib/net.ts (excerpt)
import { lookup } from 'node:dns/promises';
const HOST_ALLOWLIST = new Map<string, Set<string>>(); // capId -> hosts

export async function safeFetch(
  capId: string,
  url: string,
  init?: RequestInit,
): Promise<Response> {
  const allowed = HOST_ALLOWLIST.get(capId);
  if (!allowed || allowed.size === 0) {
    throw new NetworkDeniedError(capId, url);
  }
  const host = new URL(url).host;
  if (!allowed.has(host)) {
    throw new NetworkDeniedError(capId, url);
  }
  return fetch(url, init);
}
```

In v1.1 the same logic runs in the child process and is the only
network surface the child has.

### 7.5 Timeouts

Every `run` has a hard timeout. The default is 30 s. The default is
overridden by a capability-declared `timeoutMs` in the manifest, up
to 120 s. AI capabilities default to 60 s. A run that exceeds its
timeout is aborted and the result is `timeout`.

### 7.6 Per-user rate limits

Rate limits are expressed in `tokens`, a generic unit. The mapping
from tokens to operations is per capability. Example: `ai.summarize`
allows 5 tokens per minute and 50 per day; a `run` costs 1 token. The
limit is enforced by the registry before invoking the capability. A
limit breach is returned as `dependency-failed` with `cause:
'rate-limit'` and a `Retry-After` header on the HTTP response.

### 7.7 Audit trail

Every `run` produces a `CapabilityRun` row (§4 references
`04_DATA_MODEL_AND_API.md`). The row contains:

- `id` (ULID), `userId`, `capabilityId`, `capabilityVersion`.
- `idempotencyKey`, `inputHash` (sha256 of canonicalized input),
  `outputHash` (sha256 of canonicalized output, or null on failure).
- `grantedPermissions` (the full set, not the subset used).
- `outcome` (`ok` / `error`).
- `errorKind`, `errorMessage` if `outcome = error`.
- `usage.tokensIn`, `usage.tokensOut`, `usage.ms` if the capability
  reported usage.
- `createdAt`, `completedAt`, `requestId` (the inbound HTTP request id
  for correlation).

The audit log is queryable by the user for their own data. Retention
is 90 days hot, 1 year cold (NFR-11). The log is append-only; the
table does not allow UPDATE or DELETE.

### 7.8 Cross-user isolation

The registry never accepts a `userId` from a capability. The user is
resolved from the auth context *outside* the capability and is passed
in `ctx.user.id`. A capability that calls `registry.run` for a
*different* user than `ctx.user.id` is a hard error caught at the
registry layer and recorded as a security incident in the audit log.
The cross-user isolation test in §9 is the canary for regressions.

---

## 8. Failure isolation and idempotency

A failed capability must not break the rest of the app. The user must
be able to retry, and the retry must not produce a second artifact.

### 8.1 What "failure" means

A capability `run` returns `{ ok: false, error }` for any
non-programmer error. The registry does not throw on a returned error;
it records the `CapabilityRun` row and returns the result to the
caller. The caller (a route handler or a UI component) renders the
error in a calm message and offers "Try again" if the error is
transient (`timeout`, `dependency-failed`, `cancelled`).

A capability that *throws* (a programmer error) is caught by the
registry, the error is logged with full stack, the `CapabilityRun` is
recorded with `errorKind: 'internal'`, and the user sees "Something
went wrong on our side. We've recorded it." The worker continues to
serve other jobs.

### 8.2 Idempotency

Every `run` requires an `idempotencyKey`. The key is a client-supplied
UUIDv7 or a server-minted value returned with the response. The
registry stores the (idempotencyKey, capabilityId, userId, inputHash)
tuple along with the `CapabilityRun` row. A second `run` with the
same tuple within 24 hours returns the original result without
invoking the capability.

The capability itself does not have to dedupe. The registry does it.
The capability is still required to be *honest*: given the same
input, it must produce the same output. The harness in §9 includes a
replay test that calls the capability twice with the same input and
asserts that the outputs are byte-equal (after canonicalization).

### 8.3 Health check

The registry runs a 60 s healthcheck loop on the worker. For each
registered capability:

1. Set a 2 s `AbortSignal` timeout.
2. Call `capability.healthcheck(ctx)`.
3. If the call throws, mark unhealthy with `reason: 'throw'`.
4. If the call returns `{ ok: false, reason }`, mark unhealthy with
   that reason.
5. If the call returns `{ ok: true }`, mark healthy.

The most recent `Health` is stored in memory and persisted as a
`CapabilityHealth` row every 5 minutes (so we can render a history
graph in a later milestone). The UI shows the *current* health as a
dot color.

### 8.4 Auto-disable

If a capability returns `{ ok: false }` on three consecutive `run`
calls (not healthchecks), the registry sets the user's
`enabled → auto-disabled` for that capability. The user is shown a
notice. The capability stays registered; it is just not runnable for
this user until they re-enable.

Auto-disable is a UX safety net, not a security control. A
maliciously failing capability can re-enable itself only by going
through the consent flow.

A `healthcheck` failure does *not* trigger auto-disable. A broken
healthcheck is logged and surfaced in the UI but does not punish the
user. The `run` path is the one with side effects, so it is the one
that gates.

### 8.5 Failure isolation between capabilities

A `run` that throws or returns `{ ok: false }` does not affect the
process, the other registered capabilities, or the rest of the app.
The worker process is a single Node process in v1; a process crash
would take the whole worker down. The mitigation is:

- The worker's `unhandledRejection` and `uncaughtException` handlers
  log the error to Sentry, increment a counter, and exit the process
  if the counter exceeds 3 in 60 s. The process is restarted by the
  supervisor (Fly.io's `auto-restart`).
- The capability harness includes a "panic" test that monkey-patches
  `process.exit` and asserts that one capability panicking does not
  kill the registry.

---

## 9. Test harness

A capability that ships without the test harness coverage below is not
considered shipped. The harness is a thin library, not a CLI.

### 9.1 `CapabilityTestHarness`

```ts
import type { Capability } from '@cogstone/capability';

export interface HarnessFixture<I> {
  name: string;
  input: I;
  /** Expected output, or a partial matcher. */
  expect: {
    outputEquals?: unknown;
    outputMatches?: (output: unknown) => boolean;
    errorKind?: CapabilityError['kind'];
  };
  /** Optional: capabilities to register as deps for this test. */
  register?: Capability[];
}

export interface HarnessContext {
  /** A fixed user for the test. */
  user: { id: string; email: string; tz: string };
  /** A fixed clock; the harness never uses real Date.now(). */
  now: () => Date;
  /** Pre-granted permissions; the harness checks requested set. */
  grantedPermissions: ReadonlySet<string>;
}

export interface CapabilityTestHarness {
  /** Run a positive case. */
  positive(fixture: HarnessFixture<unknown>): Promise<void>;
  /** Run a negative case (bad input). */
  negative(input: unknown): Promise<void>;
  /** Run a permission-denial case. */
  permissionDenial(
    permission: string,
    input: unknown,
  ): Promise<void>;
  /** Run a malformed-output case (force the capability to return
   *  something that does not match outputSchema). */
  malformedOutput(input: unknown): Promise<void>;
  /** Run a timeout case (capability takes longer than ctx allows). */
  timeout(input: unknown, ms: number): Promise<void>;
  /** Run a dependency-failure case. */
  dependencyFailure(
    dependency: string,
    input: unknown,
  ): Promise<void>;
  /** Run an idempotency replay. */
  replay(input: unknown, times: number): Promise<void>;
  /** Run a permission-shape check on the manifest. */
  permissionsMatchDeclared(): Promise<void>;
}
```

The harness is invoked from a Vitest suite. Every first-party
capability ships with the following test file:

```
src/capabilities/<id>/<id>.test.ts
```

The file has, at minimum:

1. `positive` — one happy-path fixture.
2. `negative` — one input that fails `inputSchema` and produces
   `errorKind: 'input-invalid'`.
3. `permissionDenial` — for every permission the capability does *not*
   declare, a test that asserts the capability does not exercise it.
4. `malformedOutput` — a wrapper that intercepts the capability's
   return and replaces it with a bad value; the registry must catch
   the mismatch.
5. `timeout` — a capability that awaits longer than the harness
   timeout; the registry must abort and return `errorKind:
   'timeout'`.
6. `dependencyFailure` — a stub capability registered as a
   dependency that throws; the test asserts the dependent capability
   returns `errorKind: 'dependency-failed'` with the right
   `dependency` name.
7. `replay` — call the capability three times with the same input
   and assert byte-equal outputs.
8. `permissionsMatchDeclared` — assert that the static analysis of
   the capability's code does not reference any permission not in
   `declaredPermissions`. This is a coarse check; the real check is
   the permission-denial tests above.

A capability that fails any of these tests is a release blocker. The
CI pipeline runs the harness in the worker image so the timeouts and
permission intercepts behave like prod.

### 9.2 How the harness differs from end-to-end tests

E2E tests in `06_TESTING_AND_RELEASE.md` exercise the full HTTP
surface: route, registry, capability, blob store, download. The
harness exercises the capability in isolation, with a fake context
and a fake registry. Both are required. A capability that passes
the harness but fails E2E has an integration bug. A capability that
passes E2E but fails the harness has a contract bug.

---

## 10. v1 P0 capability set

The minimum set to ship. Every row here has a real test fixture and
passes the harness. The columns:

- **Library.** The npm package that does the heavy lifting.
- **Health probe.** What `healthcheck` returns for this capability.
- **Sample fixture.** A single example input the harness runs as the
  `positive` case.

### 10.1 File generators

| Capability | Library | Health probe | Sample fixture |
| --- | --- | --- | --- |
| `markdown.write` | none (string write) | `{ ok: true }` | `input = { body: "# Hello\n\nWorld.\n", title: "Greeting" }` → `output = { blobKey, bytes: 17, sha256: ... }` |
| `html.write` | `marked` + `dompurify` | probe `marked` parses a 1 KB sample under 50 ms | `input = { body: "# Hi" }` → `output = { blobKey, bytes }` |
| `pdf.write` | `puppeteer-core` against system Chromium | `which chromium` resolves and Chromium can `--version` | `input = { title: "Plan", body: "Section 1\n\nDetails.\n" }` |
| `docx.write` | `docx` | `docx` constructs a `Document` for a 1 KB sample | `input = { title: "Outline", sections: [{ heading: "Intro", bullets: ["a", "b"] }] }` |
| `pptx.write` | `pptxgenjs` | `pptxgenjs` `pres.layout` is callable | `input = { title: "Pitch", slides: [{ title: "S1", bullets: ["x"] }] }` |
| `xlsx.write` | `exceljs` | `exceljs` `Workbook` constructs a sheet | `input = { title: "Grades", rows: [["A", 90], ["B", 80]] }` |
| `csv.write` | none (manual escaping) | regex-validate a built-in sample | `input = { headers: ["a", "b"], rows: [["1", "2"]] }` |
| `json.write` | `JSON.stringify` (with canonicalization) | `JSON.parse` round-trips a sample | `input = { data: { a: 1, b: [2, 3] } }` |
| `ipynb.write` | `nbformat` (Python tool) invoked via `python3` | `python3 -c "import nbformat; nbformat.validate(...)"` on a 1-cell sample | `input = { cells: [{ type: "markdown", source: ["# Hi"] }] }` |
| `code.python.write` | none | parse with `python3 -c "import ast; ast.parse(...)"` on a sample | `input = { body: "print('hi')\n" }` |
| `code.js.write` | `node --check` | `node --check` on a sample exits 0 | `input = { body: "console.log('hi');\n" }` |
| `code.ts.write` | `tsc --noEmit` against a built-in `tsconfig` | `tsc --noEmit` on a sample exits 0 | `input = { body: "const x: number = 1;\n" }` |
| `code.sql.write` | `pg_format`-style static check | `psql -c "EXPLAIN ..."` on a sample | `input = { body: "SELECT 1;\n" }` |
| `diagram.mermaid.write` | `@mermaid-js/mermaid-cli` (`mmdc`) | `mmdc --version` exits 0 | `input = { source: "graph TD; A-->B;" }` |
| `bundle.zip.write` | `archiver` | `archiver` zip of a 1-file sample is a valid ZIP (`unzip -t`) | `input = { entries: [{ name: "a.md", body: "hi" }] }` |

The exact versions of these libraries are pinned in `package.json`.
A change to a major version is a re-validation of the harness
fixtures.

### 10.2 AI capabilities

| Capability | Library / route | Health probe | Sample fixture |
| --- | --- | --- | --- |
| `ai.summarize` | `AgentRouter → connector` | a 1-paragraph fixture is summarized by `connector.noop` to a deterministic stub in <50 ms | `input = { noteId: "<fixture>", maxBullets: 3 }` |
| `ai.breakdown` | same | same | `input = { assignmentId: "<fixture>", maxSteps: 5 }` |
| `ai.create` | same + `CapabilityRegistry.run` of the chosen adapter | a 1-sentence request for a Markdown file plans to `markdown.write` and dispatches it | `input = { request: "make a hello world markdown", format: "md" }` |

The AI capabilities all share a single health probe: a synthetic
1-paragraph input is sent to the configured connector, and the
connector must return within 1 s. The `noop` connector returns
instantly. The `openai-compat` connector returns its actual latency,
which is logged but does not fail the probe unless it exceeds 10 s.

### 10.3 Connectors

| Connector | Default | Config |
| --- | --- | --- |
| `connector.noop` | always enabled | none |
| `connector.openai-compat` | enabled if `OPENAI_COMPAT_BASE_URL` is set | `z.object({ baseUrl: z.string().url(), apiKey: z.string().min(1), model: z.string().min(1), timeoutMs: z.number().int().positive().max(60000) })` |

### 10.4 Things that are *not* P0 even though they look adjacent

- `artifact.thumbnail` — generating a thumbnail for an uploaded file.
  Deferred; the UI shows a generic icon for non-image types in v1.
- `artifact.ocr` — running OCR on a PDF. NG6; out of v1.
- `import.csv.notes` — CSV import for notes. The P0 import path is
  `assignment.import.csv`; notes are imported via the JSON import.
- `export.markdown` — single-note Markdown export. P1.

---

## 11. P1 and later

What we explicitly defer, and why. Each row is a *separate*
capability or skill we are not building now.

- **Citation manager.** BibTeX and RIS import, structured references
  linked to notes, inter-citation rendering, and a CSL processor.
  v1 has *reference import* (`citation.bibtex.import` in §1.5) but no
  inter-citation. The full manager is a P1 module in its own right;
  it needs a UX study, not a registry slot.
- **LMS adapters.** Canvas, Moodle, Google Classroom, Teams, SIS.
  NG6 / "not in v1". Each is a separate capability with its own auth,
  rate limits, and consent flow. The earliest of these is P1.
- **GitHub import.** Pull a public repo's README and a few files
  into a note. Useful, low risk, low effort. P1.
- **Cloud storage adapter.** Push an artifact to a user-supplied
  S3-compatible bucket. Needs a consent flow for storing the user's
  bucket credentials. P1.
- **OCR.** Run OCR on a photographed page of notes. NG6.
- **Voice notes.** Recording + transcription. Not a v1 surface; needs
  a notification subsystem and a per-device storage story. P1.
- **Mind-map.** Markmap or FreeMind export. Niche. P1.
- **Macros.** User-defined "run A then B" recipes. v1.1, in the form
  of `skill.run` (§2.4).
- **Public plugin marketplace.** Out of v1, out of v1.1, probably
  out of v2. Not in this product's mission.

The defer list is itself a contract: anything not on it is a v1
proposal and must be added by amending this doc *and*
`09_DECISIONS_AND_ASSUMPTIONS.md`.

---

## 12. Plugin developer guide (stub)

This is the minimum instructions a future third-party developer would
need to write a v1.1 in-process plugin. v1 has no third-party plugin
install; this section exists so that when v1.1 lands, the path is
documented.

### 12.1 The minimum viable plugin

A v1.1 plugin is a directory:

```
my-plugin/
├── package.json
├── plugin.json          # the manifest (§3.2)
├── src/
│   ├── index.ts         # exports a Capability
│   └── index.test.ts    # exports a CapabilityTestHarness suite
└── README.md
```

The `package.json` must declare a single export, the capability, and
must not include runtime dependencies that are not on the allowlist
(see §12.4).

The `src/index.ts` exports a single `Capability` object. The shape is
exactly §3.1. The runtime imports it, validates the manifest against
the schemas, and registers it.

The `src/index.test.ts` exports a single Vitest suite. The suite must
cover all eight harness cases in §9.1. A plugin whose suite is
incomplete is rejected at registration time.

### 12.2 The contract, in three sentences

You implement a `Capability` object with `id`, `name`, `version`,
`description`, `declaredPermissions`, `network`, `inputSchema`,
`outputSchema`, optional `configSchema`, `healthcheck`, and `run`. You
do not throw on expected errors; you return a `CapabilityError`. You
do not read `process.env`; the config comes from `ctx.config`.

### 12.3 Permissions and audit

The `declaredPermissions` you write are the *only* permissions the
runtime will grant you at run time. The runtime will fail your run if
you try to use a permission you did not declare. The runtime will
also fail your boot if the declared permissions are not a subset of
the host app's permission vocabulary.

Every run is recorded. The user can see the audit log for their own
data. The log is append-only. The plugin author cannot read another
user's log.

### 12.4 The dependency allowlist

The v1.1 process inherits only the dependencies listed in the
plugin's `package.json` `dependencies` that are also on the host
app's allowlist. The allowlist is published by Cogstone and updated
quarterly. A plugin that needs a dependency not on the allowlist
must ask for it; the request is reviewed by the core team.

### 12.5 What a third-party plugin cannot do in v1.1

- Cannot bypass the network allowlist.
- Cannot read `process.env` of the host.
- Cannot call other plugins directly (it goes through the registry).
- Cannot run for more than its declared timeout.
- Cannot write to disk outside the user's BlobStore prefix.
- Cannot spawn child processes.
- Cannot listen on a port.

These are the things the v2 network adapter exists to relax. A plugin
that needs any of them is a v2 plugin, not a v1.1 plugin.

### 12.6 The test harness

A plugin's test suite is a Vitest file that imports
`CapabilityTestHarness` from `@cogstone/test` and runs the eight
cases. The harness is the same one first-party plugins use. A
plugin's test suite is the plugin's contract with the host: a green
suite is a green registration.

### 12.7 How a user installs a third-party plugin in v1.1

The user pastes the plugin's Git URL into a "Add plugin" form in
`/settings/capabilities`. The host clones the repo, runs the test
suite in an ephemeral sandbox, and only registers the plugin if the
suite is green. The user then sees the plugin in their list with the
"pending-consent" state and must go through the consent flow in §6
before it is runnable.

This flow is *not* in v1. It is in v1.1. The reason it is in this
doc is that the contract is the same one we ship in v1; only the
registration path changes.

---

## 13. Cross-references

- **`13_ARTIFACT_GENERATION.md`** — the `ArtifactAdapter` is a
  subtype of `Capability` (§2.2). The format matrix and the
  per-format validation strategy live there. Every row of the P0
  format set in `13 §3` corresponds to a row in §10.1 here.
- **`04_DATA_MODEL_AND_API.md`** — the `CapabilityRun` row is the
  canonical audit record. The `CapabilityHealth` row is the health
  history. The `ConsentGrant` row is the consent receipt. The
  `UserCapability` join table is the per-user enabled set. The
  `IdempotencyKey` table is the replay cache.
- **`05_SECURITY_PRIVACY_ACCESSIBILITY.md`** — the threat model, the
  permission vocabulary (§6.1 mirrors §5 §2.3), the secret-handling
  rules, and the audit retention are all owned by that doc. This
  doc does not redefine them; it cites them.
- **`06_TESTING_AND_RELEASE.md`** — the `CapabilityTestHarness` is
  invoked from Vitest, which is the unit-test runner of record. The
  E2E tests in `06 §4` exercise the full HTTP surface that wraps
  the registry. The CI gate is "every first-party capability's
  harness is green in the worker image".
- **`08_OPENCODE_PLAYBOOK.md`** — the playbook calls out the
  bootstrap order in §5.1, the boot-time validation in §3, the
  `declaredPermissions` review in §7.1, and the harness enforcement
  in §9. A PR that adds a new capability without a green harness
  suite is a "stop the line" event per the playbook's review
  checklist.

---

OK 14_PLUGIN_AND_CAPABILITY_SYSTEM.md
