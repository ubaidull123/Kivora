# 03 — Architecture: Cogstone

> **Scope.** The spine of the system: chosen stack, the repository shape, how
> a request flows through it, how a "Create…" request flows through it,
> deployment topology, and the contract that every other planning document
> builds on. This doc is the source of truth for *how*; `01_PRD.md` owns
> *what*; `09_DECISIONS_AND_ASSUMPTIONS.md` owns the rationale for the
> locked choices; `13_ARTIFACT_GENERATION.md` and
> `14_PLUGIN_AND_CAPABILITY_SYSTEM.md` own the artifact and capability
> internals respectively.

---

## 1. Stack summary

Cogstone ships as a **modular monolith**: a single Next.js 14 (App Router)
TypeScript application, deployed on Vercel for the web tier and a Fly.io app
for Postgres 16, Redis 7, and a long-running worker process. Prisma 5 owns
data access, Lucia Auth handles session cookies with Argon2id password
hashing, and BullMQ on Redis handles background generation jobs. Files live
behind a `BlobStore` interface that points at the local filesystem in
development and an S3-compatible object store (AWS S3 / Cloudflare R2) in
production. AI features are optional and off by default, going through an
`AIProvider` interface with `noop`, `local-echo`, and `openai-compat`
adapters. Generation adapters are pure, stateless, and per-format
(`docx`, `pdf`, `pptx`, `xlsx`, `ipynb`, etc.) and are wired into a
`CapabilityRegistry` via first-party *plugins*. The web app is
responsive-only; there is no mobile app in v1.

### 1.1 Stack recap

| Layer | Technology | Version | Why | Runtime cost | Lock-in risk | Fallback |
| --- | --- | --- | --- | --- | --- | --- |
| Web framework | Next.js (App Router) | 14.x | Single repo, file-based routing, server actions, free Vercel tier. | One Node process per instance. Vercel cold-start ~250 ms. | Low — Next.js is portable; route handlers run anywhere. | Self-host on a single Node process behind Caddy. |
| Language | TypeScript | 5.x | Type safety across web/server/worker. | Build-time only. | None. | JavaScript (no fallback needed; we keep TS). |
| UI | React + Tailwind CSS | 18 / 3.x | Fast iteration, small bundles, accessible defaults. | Bundle size monitored (NFR-12). | None. | Plain CSS or a different utility framework. |
| Auth | Lucia + Argon2id | 3.x / `@node-rs/argon2` 1.x | TS-native, no vendor, no JWT pitfalls, HttpOnly cookies. | Argon2id ~150 ms/hash on a small box. | None. | `next-auth` (heavier but supported). |
| Database | PostgreSQL | 16 | Strong typing via Prisma, `tsvector` for search, reliable backups. | $0–$30/mo (Fly Postgres or Neon free tier). | Low — Postgres is portable. | SQLite for solo dev (no migrations cross-check). |
| ORM | Prisma | 5.x | Migrations, generated types, single source of schema. | Build-time codegen; runtime is a thin client. | Medium — Prisma migrations are Prisma-specific. | Drizzle (SQL-first) or raw `pg`. |
| Cache / queue | Redis | 7 | BullMQ is the standard typed queue. | $0–$10/mo (Upstash free or Fly Redis). | Low — Redis is portable. | `pg-boss` (Postgres-only) if Redis is unavailable. |
| Queue | BullMQ | 5.x | Typed jobs, retries, rate limits, dashboards. | Free, open source. | Low. | `pg-boss`. |
| Object storage | S3-compatible | n/a | Vendor-portable; works with MinIO locally. | $1–$5/mo for 10 GB. | Low — interface is portable. | Local FS in dev; any S3-API cloud. |
| AI provider | OpenAI-compatible | n/a | Swap by env; default to `noop`. | Per-token, capped. | Low — interface is provider-agnostic. | `local-echo` (deterministic, offline). |
| Logs | Pino | 9.x | Structured JSON, fast, low overhead. | Free. | None. | `console.log` (acceptable for v0). |
| Errors | Sentry | latest | Free tier covers v1. | Free. | Medium — vendor. | GlitchTip (self-hosted) or roll our own. |
| Tests | Vitest + Playwright | 1.x / latest | Vitest for unit/integration; Playwright for E2E + axe-core. | Free. | None. | Jest + Cypress. |
| Package manager | pnpm | 9.x | Strict, fast, lockfile deterministic. | Free. | Low. | npm or yarn. |
| Web host | Vercel | n/a | Lowest-friction Next.js host. | Free/Pro tier. | Medium — Vercel-specific features. | Self-host on Hetzner VPS with Caddy. |
| App host | Fly.io | n/a | Single region, persistent volumes, simple `fly.toml`. | $5–$15/mo (org + 1 VM + Postgres + Redis). | Medium — Fly-specific `fly.toml`. | Render, Railway, Hetzner. |
| Container | Docker | 24+ | Worker is one container; reproducible. | Free. | Low. | Bare Node. |
| CI | GitHub Actions | n/a | Free for public repos, plenty of minutes. | Free. | Low. | GitLab CI. |

All versions are pinned in `package.json` and updated per `09` assumption
A-04 / NFR-10.

---

## 2. Module map

Single Next.js app, no monorepo tool. `app/` contains routes and UI;
`src/server/` contains server-only modules; `src/lib/` contains isomorphic
shared utilities. `prisma/` is the schema home; `tests/` mirrors the source
tree.

```
cogstone/
├── app/                                  Next.js App Router: routes, pages, route handlers.
│   ├── (marketing)/                      Public marketing splash + legal pages (no auth).
│   ├── (auth)/                           Login, signup, password reset, logout.
│   ├── (app)/                            Authenticated app shell with shared layout.
│   │   ├── page.tsx                      Home dashboard (today, next 7 days, recent, Create…).
│   │   ├── courses/                      Course list, detail, edit, soft-delete.
│   │   ├── assignments/                  Assignment list, detail, checklist, status.
│   │   ├── notes/                        Note list, editor (autosave), attach one file.
│   │   ├── upcoming/                     Today + next 7 days, grouped by day.
│   │   ├── calendar/                     Month grid with per-day badges.
│   │   ├── search/                       Full-text search results.
│   │   ├── create/                       "Create…" prompt + format picker UI.
│   │   ├── artifacts/                    Artifact list and detail (download link).
│   │   ├── settings/                     Profile, timezone, AI toggle, password change.
│   │   ├── export/                       Account export preview + download.
│   │   └── delete/                       Account deletion with typed confirmation.
│   ├── api/                              Route handlers — the REST surface for the app.
│   │   ├── auth/                         Lucia login, logout, signup, password reset callbacks.
│   │   ├── courses/                      /api/courses
│   │   ├── assignments/                  /api/assignments
│   │   ├── notes/                        /api/notes
│   │   ├── search/                       /api/search
│   │   ├── artifacts/                    /api/artifacts (download + status)
│   │   ├── agent/                        /api/agent/* (Summarizer, Breakdown, Creator)
│   │   ├── import/                       /api/import (JSON full or CSV assignments)
│   │   ├── export/                       /api/export (account export)
│   │   └── health/                       /api/health (DB + Redis + blob ping)
│   ├── layout.tsx                        Root layout (fonts, providers, theme).
│   ├── globals.css                       Tailwind base + tokens.
│   └── middleware.ts                      Edge middleware: cookie presence, CSRF token.
├── src/
│   ├── server/                           Server-only code; never bundled to the client.
│   │   ├── auth/                         Lucia config, session helpers, password hashing.
│   │   ├── courses/                      Course entity, queries, mutations, permission checks.
│   │   ├── assignments/                  Assignment entity, queries, mutations, checklist ops.
│   │   ├── notes/                        Note entity, autosave persistence, attachment wiring.
│   │   ├── artifacts/                    Artifact entity module: record-keeping, status, queries.
│   │   ├── artifact/                     The artifact engine (module name: `cogstone_artifact`).
│   │   │   ├── adapters/                 One folder per format; pure, stateless formatters.
│   │   │   │   ├── md/                   Markdown adapter.
│   │   │   │   ├── html/                 HTML adapter.
│   │   │   │   ├── pdf/                  PDF adapter (pdfkit + structural check).
│   │   │   │   ├── docx/                 DOCX adapter (`docx` library).
│   │   │   │   ├── pptx/                 PPTX adapter (pptxgenjs).
│   │   │   │   ├── xlsx/                 XLSX adapter (exceljs).
│   │   │   │   ├── csv/                  CSV adapter.
│   │   │   │   ├── json/                 JSON adapter (full or pretty).
│   │   │   │   ├── ipynb/                Notebook adapter (nbformat-compatible).
│   │   │   │   ├── code/                 Code adapters (.py, .js, .ts, .sql).
│   │   │   │   ├── zip/                  ZIP packager (multi-file artifact).
│   │   │   │   └── mermaid/              Mermaid SVG adapter (mmdc or hand-rolled).
│   │   │   ├── planner/                  Format picker + outline planner (deterministic fallback).
│   │   │   ├── validator/                Per-format structural validators.
│   │   │   └── cogstone_artifact.ts      Public module facade (capabilityId → adapter).
│   │   ├── capability/                   In-process plugin registry; v1 extension point.
│   │   │   ├── registry.ts               CapabilityRegistry: register, get, list, invoke.
│   │   │   ├── contract.ts               Capability and Tool interfaces (the typed contract).
│   │   │   └── plugins/                  First-party plugins; one folder per capability.
│   │   │       ├── pdf/                  PDF plugin (wraps src/server/artifact/adapters/pdf).
│   │   │       ├── docx/                 DOCX plugin.
│   │   │       ├── pptx/                 PPTX plugin.
│   │   │       ├── xlsx/                 XLSX plugin.
│   │   │       ├── notebook/             .ipynb plugin.
│   │   │       ├── mermaid/              Mermaid plugin.
│   │   │       ├── zip/                  ZIP packaging plugin.
│   │   │       └── ai-summary/           AI summary plugin (calls into agent/summarizer).
│   │   ├── search/                       Postgres tsvector query helpers + trigram fallback.
│   │   ├── agent/                        Internal agents — the only AI surfaces in v1.
│   │   │   ├── router.ts                 AgentRouter: quotas, redaction, audit, provider swap.
│   │   │   ├── summarizer.ts             Summarizer agent.
│   │   │   ├── breakdown.ts              Breakdown agent.
│   │   │   └── creator.ts                Creator agent (delegates to artifact/).
│   │   ├── ai/                           AI provider interface + adapters.
│   │   │   ├── provider.ts               AIProvider interface (chat, plan, embed).
│   │   │   ├── noop.ts                   NoopProvider — always-disabled stub for default-off.
│   │   │   ├── local-echo.ts             LocalEchoProvider — deterministic offline demo.
│   │   │   ├── openai-compat.ts          OpenAI-compatible provider (OpenAI, Together, Groq, etc.).
│   │   │   └── redact.ts                 Secret/PII redaction helpers (called before any send).
│   │   ├── blob/                         BlobStore interface + adapters.
│   │   │   ├── store.ts                  BlobStore interface (put, get, head, delete, sign).
│   │   │   ├── local.ts                  LocalAdapter (filesystem, dev only).
│   │   │   └── s3.ts                     S3Adapter (AWS S3, Cloudflare R2, MinIO via S3 API).
│   │   ├── queue/                        Background work.
│   │   │   ├── client.ts                 BullMQ Queue helpers (typed queues).
│   │   │   ├── worker.ts                 Worker entry — runs in its own process in prod.
│   │   │   └── jobs/                     Job handlers (artifact.generate, ai.run, audit.flush).
│   │   ├── audit/                        Audit log writer + query helpers (user-scoped read).
│   │   ├── db.ts                         Prisma client singleton (with dev hot-reload guard).
│   │   ├── redis.ts                      Redis client singleton (BullMQ + cache).
│   │   └── config.ts                     Single source of truth for env (Zod-validated).
│   ├── lib/                              Shared, isomorphic utilities (no server-only imports).
│   │   ├── time/                         Timezone helpers (IANA, UTC ↔ user TZ).
│   │   ├── markdown/                     Markdown → HTML safe render (server-safe sanitizer).
│   │   ├── validation/                   Shared Zod schemas reused by API + tests.
│   │   ├── ids/                          ULID / UUIDv7 helpers (application IDs).
│   │   ├── result/                       Result<T, E> helper for typed error returns.
│   │   └── http/                         Tiny fetch + status-code helpers (isomorphic).
│   └── ui/                               React component library (Tailwind). Pure presentation.
├── prisma/
│   ├── schema.prisma                     Data model (User, Course, Assignment, Note, Artifact, …).
│   ├── migrations/                       Versioned SQL migrations.
│   └── seed.ts                           Idempotent seed: demo user + sample course + note.
├── tests/
│   ├── unit/                             Vitest unit tests (per module).
│   ├── integration/                      Vitest integration (DB + Redis + blob via docker-compose).
│   ├── e2e/                              Playwright end-to-end + axe-core a11y.
│   └── fixtures/                         Shared fixtures (sample notes, blobs, plan JSONs).
├── public/                               Static assets (favicons, OG image).
├── scripts/                              One-off ops scripts (db:push, seed, backup, restore-drill).
├── docker-compose.yml                    Local Postgres + Redis + MinIO.
├── Dockerfile.worker                     Worker container image (reused as Fly container).
├── next.config.mjs                       Next config (server actions, image domains).
├── tailwind.config.ts                    Tailwind tokens (mapped to design system in 02).
├── tsconfig.json
├── package.json
├── pnpm-lock.yaml
├── .env.example
├── .gitignore
└── README.md
```

Each `app/api/*` route handler is a thin shim that calls into a `src/server/*`
module. The handler is responsible only for parsing the request, calling the
server module, and shaping the response. **All business logic lives in
`src/server/`.** UI components never call Prisma, Redis, the AI provider, or
the blob store directly.

---

## 3. Dependency direction

The codebase is layered and the direction is one-way. The rule is enforced
by hand at code review and verified by an ESLint `no-restricted-imports`
config (see `06_TESTING_AND_RELEASE.md` for the exact lint rules). The
rules are:

1. **No `src/server/*` module may import from `app/`.** Server modules must
   be usable from any runtime context (route handler, server action,
   worker, test) without pulling in Next.js, React, or page components.
2. **No `src/server/artifact/adapters/*` may import from
   `src/server/capability/`.** Adapters are pure, stateless formatters:
   they accept a `Plan` + `Context` and return a `Buffer` (or a `string`
   for textual formats). The capability registry is the *dispatcher*; an
   adapter must not know who dispatches it.
3. **No plugin in `src/server/capability/plugins/*` may import from
   another plugin.** A plugin is the bridge between one adapter (or one
   composition of an adapter and an AI call) and the registry. Plugins
   only import their own adapter(s) and the `contract.ts` types.
4. **`src/lib/*` may not import from `src/server/*`.** Shared code is
   isomorphic and server-free.
5. **`app/*` may import from anything in `src/lib/*`, `src/ui/*`, and any
   `src/server/*` module that is server-safe.** UI never imports the
   server modules directly — it goes through route handlers or server
   actions.

**Why.** One-way dependencies keep every module unit-testable in isolation,
make the artifact engine and the capability registry safe to evolve
independently, and turn each adapter into a leaf that can be replaced
or added without rippling through the rest of the system. The rule also
prevents the classic failure mode where a page accidentally takes a
dependency on a server-only module and breaks client builds.

---

## 4. Request lifecycle (authenticated)

A typical authenticated request to a JSON API or a server-rendered page
follows the same path. The numbered steps describe one full round trip
from the browser to a database write and back.

1. **Browser sends the request** to `https://cogstone.app/...` (or
   `http://localhost:3000/...` in dev). The browser attaches the
   `COGSTONE_SESSION` HttpOnly cookie set by Lucia.
2. **Edge middleware (`app/middleware.ts`)** runs first. It checks (a)
   that the request is for a route that requires a session, (b) that the
   session cookie is present, and (c) for any state-changing method
   (`POST`, `PUT`, `PATCH`, `DELETE`) that a CSRF token header is present
   and matches the value bound to the session. Failures short-circuit
   with 401 (no cookie) or 403 (CSRF mismatch) before any handler runs.
3. **The route handler under `app/api/*` (or a server-rendered page under
   `app/(app)/*`)** executes. The first thing it does is call
   `requireUser(request)` from `src/server/auth/`. That helper reads the
   session cookie, looks up the session and user in Postgres via
   `src/server/db.ts`, validates the session is not expired or revoked,
   and returns a `user` object. If any step fails it returns
   `Response("Unauthorized", { status: 401 })` and execution stops.
4. **The handler invokes the entity module** that owns the resource
   (`courses`, `assignments`, `notes`, etc.). The entity module's
   exported functions always start with an *ownership check*: "does this
   resource belong to this user?" For example, loading a note requires
   that `note.userId === user.id` (or, for a course-owned note,
   `course.userId === user.id`). Cross-tenant access returns 403 *and*
   writes a row to the audit log (see step 7). The entity module is the
   only place where ownership is enforced for a given resource.
5. **The entity module performs the read or write** using
   `src/server/db.ts` (Prisma) and, if it is a write that requires a
   background job (artifact generation, AI run, audit flush), it enqueues
   a job on `src/server/queue/client.ts`. The entity module returns a
   typed result to the handler.
6. **The handler shapes the response.** For pages, the server component
   renders JSX. For API routes, the handler returns a typed JSON body
   with the appropriate status code. Errors are typed (`Result<T, E>`)
   and converted at the edge of the handler — no `try/catch` inside
   entity modules.
7. **The audit row is written** by the entity module (or by
   `src/server/audit/record()`) on every state-changing path: signup,
   login, password change, create/update/delete of a course, assignment,
   note, artifact; import; export; account deletion. The row contains
   `userId`, `action` (enum), `targetType`, `targetId`, `at` (UTC),
   `ip`, `userAgent`, `result` (`ok`/`denied`/`error`), and an optional
   `metadata` JSON. Audit rows are append-only and queryable by the user
   for their own data (FR-16).
8. **The response is sent.** For pages, Next.js streams the rendered HTML
   and any server-component data. For APIs, the JSON body is sent. The
   session cookie is refreshed if the session is close to expiry.

A page render under `app/(app)/*` follows steps 1–3 and 6, with the
"handler" being the page component's server-side data-fetching code. Page
data fetching is implemented as a server action or as a direct call into
the same entity modules used by the API routes; both paths run the same
ownership checks and the same audit instrumentation.

---

## 5. Generation lifecycle ("Create…" request)

The "Create…" affordance is the most complex path in v1 because it
combines auth, AI planning, background work, a pluggable adapter, a
structural validator, and object storage. The numbered walkthrough below
is the canonical flow; retries and fallbacks are noted at each step.

1. **The user opens `/create`** and types a prompt (e.g. *"make a DOCX
   report outline from this note"*) and picks a format from the supported
   P0 set. The client validates the prompt is non-empty and the format
   is in the P0 allow-list. The user submits.
2. **The browser POSTs `/api/agent/creator`** with body
   `{ prompt, format, contextNoteId?, contextAssignmentId? }`. The
   middleware and `requireUser` steps from §4 run first (steps 2–3
   there).
3. **`AgentRouter` (in `src/server/agent/router.ts`) validates and
   records the run.** It checks (a) that the AI feature flag is enabled
   for this user (or that the request is for the deterministic
   non-AI path), (b) that the user is under their per-minute and
   per-day quota (FR-15: Summarizer 5/min, Breakdown 3/min, Creator
   2/min and 20/day), and (c) that the requested format is in the
   allow-list. It then inserts an `AgentRun` row with
   `status=pending`, `kind=creator`, `promptHash` (sha256 of the
   prompt), `format`, and a reference to the context entity. Any
   failure here is returned synchronously with the appropriate status.
4. **`Creator` (in `src/server/agent/creator.ts`) builds a `Plan`.** It
   first calls the configured `AIProvider` (see `src/server/ai/`) with a
   system prompt that asks for a single JSON object with the shape
   `{ summary, sections, targetAdapter, estimatedSizeBytes,
   inputs }`. The provider is selected by env: `noop` (always
   returns a "AI disabled" error and triggers the fallback), `local-echo`
   (deterministic template-based plan, no network), or `openai-compat`
   (OpenAI, Together, Groq, or any provider that speaks the OpenAI
   chat completions API).
5. **If the provider errors, times out, or is `noop`, the `Creator`
   falls back to the deterministic planner** in
   `src/server/artifact/planner/`. The planner reads the prompt +
   context note + context assignment and produces a Plan directly
   without a network call. The user sees a small inline notice:
   "AI is off — using a simple plan." This path is always available
   and is the default in any environment where `COGSTONE_AI_DRIVER`
   is `noop`.
6. **`Creator` resolves the adapter** by looking up
   `format → adapterId` in `src/server/artifact/cogstone_artifact.ts`
   (the public module facade). It then calls
   `cogstone_artifact.generate({ plan, context })`, which inserts an
   `Artifact` row with `status=queued` and enqueues a BullMQ job of
   type `artifact.generate` on the `artifact` queue. The job payload
   is `{ artifactId, plan, context }`. The HTTP response goes back to
   the client with status `202 Accepted` and body
   `{ artifactId, status: "queued" }`.
7. **The worker picks the job.** `src/server/queue/worker.ts` is the
   worker entry; in dev it is `pnpm dev:worker`, in prod it is the
   `Dockerfile.worker` container running on Fly.io. The worker calls
   `prisma.artifact.findUnique({ where: { id: artifactId } })` to
   re-load the Plan and context (the payload is small but the source
   of truth is the row, in case the plan was edited mid-flight).
8. **The adapter runs.** The worker instantiates the adapter for the
   requested format from `src/server/artifact/adapters/<format>/`.
   The adapter is a pure function: it takes `{ plan, context, locale,
   userTimezone }` and returns a `Buffer` (or `string` for textual
   formats). The adapter has no knowledge of the registry, the user,
   or the database. The full per-format contract is in
   `13_ARTIFACT_GENERATION.md §4`.
9. **The validator runs.** The output is passed to
   `src/server/artifact/validator/<format>.ts` which performs a
   structural check appropriate to the format: `pdf` checks the
   `%PDF-` header and `%%EOF` trailer; `docx` unzips and asserts
   `[Content_Types].xml` and `word/document.xml` exist and parse;
   `xlsx` asserts the workbook XML parses; `ipynb` calls
   `nbformat.validate()`; `pptx` asserts the slide parts exist; `zip`
   asserts a valid central directory; etc. The full validator matrix
   is in `13_ARTIFACT_GENERATION.md §10`. If the validator returns
   `ok=false`, the job is retried up to 2 times with a different
   seed; after that, the artifact is marked `failed` and the error
   reason is stored on the row. The user sees "Generation failed —
   try again" with no internal details exposed.
10. **The validated `Buffer` is stored** via
    `src/server/blob/store.ts`. In dev the `LocalAdapter` writes to a
    configured directory; in prod the `S3Adapter` PUTs to the bucket
    under a key of the form
    `users/{userId}/artifacts/{artifactId}.{ext}`. The store returns
    a `blobKey` and (for S3) a signed download URL with a 5-minute
    expiry.
11. **The `Artifact` row is updated** to `status=ready`, with
    `blobKey`, `sizeBytes`, `mimeType`, `checksumSha256`, and
    `completedAt`. The `AgentRun` row is updated to
    `status=success` with `tokensIn`, `tokensOut`, `durationMs`.
12. **The client polls or listens.** The client subscribes via
    Server-Sent Events on `/api/artifacts/{id}/events` (with a
    200 ms-poll fallback). When the artifact becomes `ready`, the UI
    shows the file name, size, and a download button. The download
    itself goes to `/api/artifacts/{id}/download`, which checks
    ownership, refreshes the signed URL, and 302s the browser to
    it.

The same flow, minus steps 4–5, is used for the deterministic
non-AI path: the planner produces a Plan directly and the rest of
the pipeline is unchanged. This is what runs in CI and in any
environment where the AI provider is `noop`.

---

## 6. Diagrams

### 6.1 Architecture (boxes for web / worker / DB / Redis / blob / AI)

```mermaid
flowchart LR
  Browser[Browser]
  Vercel[Vercel: Next.js Web]
  FlyApp[Fly.io App]
  Worker[Worker Container]
  PG[(Postgres 16)]
  Redis[(Redis 7 - BullMQ + cache)]
  Blob[(Blob Store: S3 / R2 / MinIO)]
  AI[AI Provider: openai-compat / noop / local-echo]
  Sentry[Sentry: errors + logs]
  Uptime[Uptime Monitor]

  Browser <-->|HTTPS| Vercel
  Vercel <-->|SQL| PG
  Vercel <-->|Redis protocol| Redis
  Vercel -->|signed URL| Blob
  Vercel -->|HTTPS| AI
  Vercel -. structured logs + errors .-> Sentry

  FlyApp --> Worker
  Worker <-->|SQL| PG
  Worker <-->|Redis protocol| Redis
  Worker -->|S3 API| Blob
  Worker -->|HTTPS| AI
  Worker -. structured logs + errors .-> Sentry

  Uptime -->|GET /api/health| Vercel
```

### 6.2 Data flow for a Create request

```mermaid
sequenceDiagram
  autonumber
  participant U as User Browser
  participant W as Web (Vercel)
  participant DB as Postgres
  participant R as Redis (BullMQ)
  participant A as AI Provider
  participant WK as Worker (Fly)
  participant V as Validator
  participant B as BlobStore

  U->>W: POST /api/agent/creator {prompt, format, contextNoteId?}
  W->>W: middleware + requireUser
  W->>W: AgentRouter: quota + feature flag
  W->>DB: insert AgentRun(status=pending, promptHash)
  W->>A: plan(prompt, context) [or noop/local-echo]
  A-->>W: Plan JSON (or fallback deterministic Plan)
  W->>DB: insert Artifact(status=queued, planJson)
  W->>R: enqueue artifact.generate {artifactId}
  W-->>U: 202 {artifactId, status: queued}

  WK->>R: BLPOP / moveToActive
  WK->>DB: re-load Artifact + context
  WK->>WK: adapter.generate(plan, context) -> Buffer
  WK->>V: validator.check(format, Buffer)
  V-->>WK: {ok: true}
  WK->>B: put(blobKey, Buffer, {mime})
  B-->>WK: {etag, key}
  WK->>DB: update Artifact(status=ready, blobKey, sizeBytes, checksum)
  WK->>DB: update AgentRun(status=success, tokens, durationMs)
  WK-->>U: SSE event artifact.ready {downloadUrl}

  U->>W: GET /api/artifacts/:id/download
  W->>DB: load Artifact + ownership check
  W-->>U: 302 to signed URL (5 min TTL)
```

### 6.3 Module dependency

```mermaid
flowchart TB
  subgraph Edge[Edge / Browser]
    Browser[Browser / Client Components]
  end

  subgraph AppLayer[app/ - Routes & UI]
    Pages[app/(app)/*]
    Handlers[app/api/*]
  end

  subgraph ServerLayer[src/server/*]
    Auth[auth/]
    Courses[courses/]
    Assignments[assignments/]
    Notes[notes/]
    Artifacts[artifacts/ - entity module]
    Artifact[artifact/ - engine (cogstone_artifact)]
    Adapters[artifact/adapters/*]
    Validator[artifact/validator/*]
    Planner[artifact/planner/*]
    Cap[capability/registry + contract]
    Plugins[capability/plugins/*]
    Search[search/]
    Agent[agent/ - Summarizer / Breakdown / Creator]
    AI[ai/ - provider + adapters + redact]
    Blob[blob/ - store + local + s3]
    Queue[queue/ - client + worker + jobs]
    Audit[audit/]
    Config[config.ts]
  end

  subgraph Lib[src/lib/* - shared, isomorphic]
    Time[time/]
    Markdown[markdown/]
    Val[validation/]
    Ids[ids/]
    Result[result/]
  end

  subgraph Data[prisma/ + docker-compose]
    Schema[(prisma/schema.prisma)]
  end

  Browser --> Pages
  Pages --> ServerLayer
  Handlers --> ServerLayer
  ServerLayer --> Lib
  ServerLayer --> Schema

  Artifact --> Adapters
  Artifact --> Validator
  Artifact --> Planner
  Plugins --> Adapters
  Plugins --> Cap
  Cap --> Lib
  Agent --> AI
  Agent --> Artifact
  Agent --> Cap
  ServerLayer --> Blob
  ServerLayer --> Queue
  ServerLayer --> Audit
  ServerLayer --> Config
```

The arrows above reflect the one-way dependency rule in §3. Note that
`Adapters` does not point to `Cap` (the registry) and `Plugins` does not
point to other `Plugins`.

---

## 7. Deployment topology

Cogstone is deployed across one Vercel project, one Fly.io app, one
S3-compatible bucket, one Sentry project, and one uptime monitor. Each
environment (dev, staging, prod) has its own set of resources and its
own set of env vars. Names only — values are never committed.

### 7.1 Resources per environment

| Environment | Web | Worker + Postgres + Redis | Blob | Sentry | Uptime |
| --- | --- | --- | --- | --- | --- |
| dev | Vercel preview per branch (or `pnpm dev` locally) | docker-compose on the laptop (Postgres + Redis + MinIO) | MinIO container | Sentry dev project | local `/api/health` smoke |
| staging | Vercel project (preview branch) | Fly.io app `cogstone-staging` (Postgres + Redis + worker) | Cloudflare R2 bucket (separate prefix) | Sentry staging project | Better Stack or UptimeRobot against the staging URL |
| prod | Vercel project (production branch) | Fly.io app `cogstone-prod` (Postgres + Redis + worker) | Cloudflare R2 or AWS S3 bucket | Sentry prod project | UptimeRobot against the prod URL |

### 7.2 Env vars (names only)

All env vars are prefixed `COGSTONE_`. Client-visible vars use
`NEXT_PUBLIC_COGSTONE_` and must not contain secrets. Required vs.
optional is enforced in `src/server/config.ts` via Zod; the table
below groups vars by their use.

#### 7.2.1 Required in every environment

| Name | Purpose |
| --- | --- |
| `COGSTONE_ENV` | One of `dev` / `staging` / `prod`. Gates dev-only behavior. |
| `COGSTONE_APP_URL` | Public URL (used for emails, CORS allow-list, OG). |
| `COGSTONE_DATABASE_URL` | Postgres connection string (read-write). |
| `COGSTONE_REDIS_URL` | Redis connection string (BullMQ + cache). |
| `COGSTONE_SESSION_SECRET` | Lucia session signing secret. |
| `COGSTONE_BLOB_DRIVER` | `local` or `s3`. |
| `COGSTONE_BLOB_LOCAL_DIR` | Local adapter root (when `COGSTONE_BLOB_DRIVER=local`). |
| `COGSTONE_SENTRY_DSN` | Sentry project DSN (server). |
| `COGSTONE_NEXT_PUBLIC_SENTRY_DSN` | Sentry project DSN (browser). |
| `COGSTONE_LOG_LEVEL` | Pino level (`debug`/`info`/`warn`/`error`). |
| `COGSTONE_FEATURE_AI_ENABLED` | `true` / `false` master switch. |

#### 7.2.2 Required when `COGSTONE_BLOB_DRIVER=s3`

| Name | Purpose |
| --- | --- |
| `COGSTONE_BLOB_S3_ENDPOINT` | S3-compatible endpoint (AWS S3, R2, MinIO). |
| `COGSTONE_BLOB_S3_REGION` | Region (or `auto` for R2). |
| `COGSTONE_BLOB_S3_BUCKET` | Bucket name. |
| `COGSTONE_BLOB_S3_ACCESS_KEY_ID` | Access key. |
| `COGSTONE_BLOB_S3_SECRET_ACCESS_KEY` | Secret key. |

#### 7.2.3 Required when `COGSTONE_FEATURE_AI_ENABLED=true`

| Name | Purpose |
| --- | --- |
| `COGSTONE_AI_DRIVER` | `noop` / `local-echo` / `openai-compat`. |
| `COGSTONE_AI_BASE_URL` | OpenAI-compatible base URL. |
| `COGSTONE_AI_API_KEY` | Provider API key. |
| `COGSTONE_AI_DEFAULT_MODEL` | Default model name. |
| `COGSTONE_AI_PER_USER_DAILY_TOKEN_CAP` | Per-user cap (integer). |

#### 7.2.4 Worker-only

| Name | Purpose |
| --- | --- |
| `COGSTONE_WORKER_CONCURRENCY` | BullMQ worker concurrency (integer). |
| `COGSTONE_WORKER_POLL_INTERVAL_MS` | Optional poll interval override. |

#### 7.2.5 Optional / staging

| Name | Purpose |
| --- | --- |
| `COGSTONE_SEED_DEMO_USER` | `true` in staging only. |
| `COGSTONE_BACKUP_S3_*` | Backup destination (nightly dump). |
| `COGSTONE_UPTIME_HEALTH_TOKEN` | Bearer token required on `/api/health` in prod. |

### 7.3 Deploy flow (summary; full steps in `06_TESTING_AND_RELEASE.md`)

- **Web.** Push to `main` → Vercel builds and deploys; preview
  deployments on every PR.
- **Worker + data.** `fly deploy` from the repo root with
  `Dockerfile.worker`; Postgres and Redis are managed via
  `fly postgres` and `fly redis`.
- **Migrations.** `pnpm db:migrate:deploy` runs as a one-off Fly
  machine before the worker is redeployed.
- **Blob.** Bucket is provisioned out-of-band; only env vars change
  per environment.
- **Smoke test.** A `curl /api/health` against the deployed URL must
  return `{ db: "ok", redis: "ok", blob: "ok" }` before the deploy
  is marked successful.

---

## 8. Local-first dev path

A new contributor must be able to run the app before any production
credentials exist. The path is:

1. Clone the repo.
2. `pnpm install` (Node 20 LTS, pnpm 9).
3. `cp .env.example .env` — the file already points at the
   docker-compose services below; no real secrets required.
4. `docker compose up -d` — starts Postgres 16, Redis 7, and MinIO
   on the laptop.
5. `pnpm db:push` — applies `prisma/schema.prisma` to the local DB.
6. `pnpm seed` — inserts a demo user, one course, one assignment,
   one note, and a few artifacts.
7. `pnpm dev` — starts the Next.js web on `http://localhost:3000`.
8. In a second terminal: `pnpm dev:worker` — starts the BullMQ
   worker (needed for artifact generation in dev; safe to skip for
   UI-only work).

### 8.1 `docker-compose.yml` shape

```yaml
# docker-compose.yml — local dev only
services:
  postgres:
    image: postgres:16
    environment:
      POSTGRES_USER: cogstone
      POSTGRES_PASSWORD: cogstone
      POSTGRES_DB: cogstone
    ports:
      - "5432:5432"
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U cogstone"]
      interval: 5s
      retries: 5

  redis:
    image: redis:7-alpine
    ports:
      - "6379:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      retries: 5

  minio:
    image: minio/minio:latest
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER: cogstone
      MINIO_ROOT_PASSWORD: cogstone
    ports:
      - "9000:9000"   # S3 API
      - "9001:9001"   # console
    volumes:
      - miniodata:/data
    healthcheck:
      test: ["CMD", "curl", "-f", "http://localhost:9000/minio/health/live"]
      interval: 5s
      retries: 5

volumes:
  pgdata:
  miniodata:
```

The `.env.example` points `COGSTONE_DATABASE_URL` at `localhost:5432`,
`COGSTONE_REDIS_URL` at `localhost:6379`, `COGSTONE_BLOB_DRIVER=local`,
`COGSTONE_AI_DRIVER=noop`, and `COGSTONE_FEATURE_AI_ENABLED=false`. With
those defaults the entire app — including artifact generation, because
the planner has a deterministic fallback — runs without any external
service.

### 8.2 `package.json` scripts (target shape)

| Script | Action |
| --- | --- |
| `pnpm dev` | Next.js dev server on :3000. |
| `pnpm dev:worker` | BullMQ worker in watch mode. |
| `pnpm build` | Production build (web). |
| `pnpm start` | Run production web build. |
| `pnpm db:push` | `prisma db push` (dev only). |
| `pnpm db:migrate:dev` | `prisma migrate dev` (dev only). |
| `pnpm db:migrate:deploy` | `prisma migrate deploy` (CI / prod). |
| `pnpm seed` | Run `prisma/seed.ts`. |
| `pnpm test` | Vitest unit + integration. |
| `pnpm test:e2e` | Playwright. |
| `pnpm lint` | ESLint (including the import-direction rules). |
| `pnpm typecheck` | `tsc --noEmit`. |
| `pnpm backup:nightly` | Cron-triggered DB + blob dump. |
| `pnpm restore:drill` | Restore from the last nightly dump to a scratch DB. |

---

## 9. Configuration strategy

- **Naming convention.** Every environment variable begins with
  `COGSTONE_`. Client-visible variables use `NEXT_PUBLIC_COGSTONE_`.
  No bare, unprefixed env vars are read anywhere in the codebase.
- **`.env.example` is checked in** with every variable name, its
  type, whether it is required, and a one-line description. Real
  values live only in `.env` (git-ignored locally) or in the
  deployment platform's secret store (Vercel/Fly/Sentry). No `.env`
  file is ever committed.
- **Secret loading.** Secrets are read once at process start in
  `src/server/config.ts`. The file parses `process.env`, validates
  the result with a Zod schema, and exports a typed `config` object.
  Any required variable that is missing or malformed causes the
  process to exit with a single, human-readable error message that
  names the variable. No code outside `src/server/config.ts` reads
  `process.env` directly — every other module imports the typed
  `config` object (or a helper getter). This is the single source of
  truth for runtime configuration.
- **Client vs server.** The browser bundle never embeds a secret.
  Only `NEXT_PUBLIC_COGSTONE_*` vars are exposed via `NEXT_PUBLIC_`
  to the client. The config module enforces this by naming server
  vars without the `NEXT_PUBLIC_` prefix and refusing to start if
  any of them appears to be set in a client-bundled context.
- **Per-environment overrides.** Staging and prod differ only by
  the value of `COGSTONE_ENV` and the credential-bearing vars
  (`COGSTONE_DATABASE_URL`, `COGSTONE_REDIS_URL`,
  `COGSTONE_BLOB_S3_*`, `COGSTONE_AI_*`). Everything else is the
  same name and the same type across environments.
- **Validation on boot.** A `pnpm config:check` script runs the
  same Zod validation in CI so a misconfigured environment fails
  before a deploy rather than at the first request.

---

## 10. Cross-references

- **`04_DATA_MODEL_AND_API.md`** owns the per-entity schema, the
  full REST contract, and the request/response shapes for every
  handler in `app/api/*`. The entity modules in `src/server/*`
  named in §2 are documented there.
- **`13_ARTIFACT_GENERATION.md`** owns the format matrix, the
  per-format adapter contract, the structural validator
  specification, and the planner design. The artifact engine
  lives at `src/server/artifact/` (the engine; module name
  `cogstone_artifact`), with one folder per format adapter under
  `src/server/artifact/adapters/`. The public facade is
  `src/server/artifact/cogstone_artifact.ts`. The Artifact *entity*
  module (record-keeping, status, queries) is at
  `src/server/artifacts/` (plural).
- **`14_PLUGIN_AND_CAPABILITY_SYSTEM.md`** owns the
  `CapabilityRegistry` contract, the plugin taxonomy, and the
  permission model for plugins. The capability registry lives at
  `src/server/capability/`, with first-party plugins in
  `src/server/capability/plugins/`.
- **`05_SECURITY_PRIVACY_ACCESSIBILITY.md`** attaches the threat
  model to the request lifecycle in §4 (especially steps 2, 3, and
  4) and to the blob storage layer in §7. The IDOR-adversarial
  test in NFR-6 is run against the same entity modules.
- **`06_TESTING_AND_RELEASE.md`** owns the full deploy steps, the
  CI gates, the rollback plan, and the release checklist. The
  summary in §7.3 above is a one-paragraph pointer to that doc.
- **`07_SIX_DAY_EXECUTION_PLAN.md`** owns the day-by-day tasks;
  the modules above are the deliverables that land across Days 1–5.

---

OK 03_ARCHITECTURE.md
