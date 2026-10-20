# 07 — Six-Day Execution Plan for OpenCode

> **Scope.** A day-by-day, task-by-task schedule for the implementation
> agent. Every task has an ID, objective, files touched, dependencies,
> ordered steps, acceptance criteria, tests, and a definition of done.
> Source of truth for *what* is in P0: `01_PRD.md §5`. Source of truth
> for *how*: `03_ARCHITECTURE.md`. Source of truth for *what's
> blocking*: `11_RISK_REGISTER.md`. Source of truth for *done-ness*:
> `12_DEFINITION_OF_DONE.md`.

## 0. Calendar anchor

- **Day 0 (today, 2026-10-20 UTC):** plan.
- **Day 1 (2026-10-21):** skeleton + auth + first vertical slice.
- **Day 2 (2026-10-22):** notes + search + attachments.
- **Day 3 (2026-10-23):** artifact engine + 6 P0 capabilities.
- **Day 4 (2026-10-24):** remaining 12 capabilities + AI.
- **Day 5 (2026-10-25):** quality, security, restore drill.
- **Day 6 (2026-10-26):** stabilization buffer + release.

Working hours: 8 hours per day. Day 6 has a 6-hour stabilization
buffer; no new features after 14:00 UTC on Day 6.

## 1. Dependency graph (high level)

```
T-01 repo skeleton
T-02 docker compose (PG/Redis/MinIO)
T-03 prisma schema (initial)
T-04 lucia auth (signup/login/logout)
T-05 password reset
T-06 course CRUD ──┐
T-07 assignment CRUD ──┐
T-08 home + upcoming + calendar ──┤
T-09 note CRUD + autosave ───────┤
T-10 attachment upload ──────────┤
T-11 search ─────────────────────┤
T-12 capability registry ────────┤
T-13 artifact entity + orchestrator ───┤
T-14..T-29 capability adapters (one per P0 format) ───┤
T-30 creator agent ───────────────────────────┤
T-31 summarizer agent ─────────────────────────┤
T-32 breakdown agent ──────────────────────────┤
T-33 export + delete ─────────────────────────┤
T-34 audit log ───────────────────────────────┤
T-35 health check + monitoring ────────────────┤
T-36 backup + restore drill ───────────────────┤
T-37 release runbook + smoke test ─────────────┘
```

## 2. Day 1 — Skeleton, auth, first vertical slice

**End-of-day demo:** sign up, create a course, create an assignment,
see it on the home page in under 2 minutes.

### T-01 — Repository skeleton and config

- **Priority:** P0
- **Objective:** one-command `pnpm dev` works against local Postgres,
  Redis, MinIO.
- **Files:** `package.json`, `pnpm-workspace.yaml` (no), `tsconfig.json`,
  `next.config.mjs`, `tailwind.config.ts`, `app/layout.tsx`,
  `app/page.tsx`, `src/server/config.ts`, `.env.example`, `docker-compose.yml`.
- **Depends on:** none.
- **Steps:** scaffold with `pnpm create next-app` (TS, Tailwind, App
  Router, no `src/`? — yes `src/`); add `docker-compose.yml` for
  Postgres 16, Redis 7, MinIO; add `.env.example`; add `src/server/config.ts`
  that reads `process.env` and throws on missing required keys.
- **Acceptance:** `pnpm dev` boots; `curl http://localhost:3000/api/health`
  returns `{ status: "ok" }` once T-35 lands (skipped today, mock the
  route).
- **Tests:** none yet.
- **DoD:** CI green on `pnpm install`; `pnpm dev` boots in <30 s.

### T-02 — Docker compose for local dev

- **Priority:** P0
- **Files:** `docker-compose.yml`, `scripts/dev-up.sh`, `scripts/dev-down.sh`.
- **Steps:** PG with named volume; Redis; MinIO with a bucket bootstrap
  container; the `dev-up.sh` waits for each service to be healthy
  before exiting.
- **Acceptance:** `bash scripts/dev-up.sh` exits 0; `pg_isready -h
  localhost` returns "accepting connections"; `redis-cli ping` returns
  "PONG"; MinIO console is up at `localhost:9001`.
- **DoD:** in `README.md` under "Local dev".

### T-03 — Prisma schema (initial)

- **Priority:** P0
- **Files:** `prisma/schema.prisma`, `prisma/seed.ts`, `prisma/migrations/`.
- **Models:** `User`, `Session`, `PasswordReset`, `Course`, `Assignment`,
  `Note`, `Attachment` (the other 4 come in later tasks). The schema
  follows `04_DATA_MODEL_AND_API.md §2` exactly.
- **Steps:** `pnpm prisma init`; write the models; `pnpm prisma
  migrate dev --name init`; `pnpm prisma generate`; add `prisma/seed.ts`
  with one demo user, two courses, four assignments, one note.
- **Acceptance:** `pnpm db:push && pnpm seed` succeeds; `pnpm prisma
  studio` shows the seed.
- **Tests:** Vitest contract test on the Zod schemas that mirror the
  Prisma models.
- **DoD:** migration committed; seed committed; CI runs `prisma
  migrate deploy` on the test DB.

### T-04 — Lucia auth (signup, login, logout)

- **Priority:** P0
- **Files:** `src/server/auth/lucia.ts`, `src/server/auth/password.ts`,
  `app/(auth)/signup/page.tsx`, `app/(auth)/login/page.tsx`,
  `app/api/auth/signup/route.ts`, `app/api/auth/login/route.ts`,
  `app/api/auth/logout/route.ts`, `src/middleware.ts`.
- **Depends on:** T-01, T-03.
- **Steps:** wire Lucia; Argon2id via `@node-rs/argon2`; session
  cookie `__Host-cogstone_sid`; rate limit (5 / 15 min / IP+email)
  via in-memory token bucket (replaced by Redis on Day 5); CSRF via
  `X-Cogstone-Request: 1` on mutating routes; server-side session
  table; `requireUser()` helper.
- **Acceptance:** Vitest tests for signup/login/logout (happy + bad
  password + cross-user nonexistent email); Playwright E2E "sign up
  and see home".
- **DoD:** tests green; Playwright "sign up" is in the smoke test.

### T-05 — Password reset

- **Priority:** P0
- **Files:** `src/server/auth/reset.ts`,
  `app/(auth)/reset/page.tsx`, `app/(auth)/reset/[token]/page.tsx`,
  `app/api/auth/reset/route.ts`.
- **Depends on:** T-04.
- **Steps:** signed token (HMAC-SHA256 with `COGSTONE_SESSION_SECRET`),
  1 h TTL, single use; the route is anonymous but rate-limited; the
  email send is a `Mailer` interface with a `console` adapter in dev
  and a stub for prod (we don't ship a real mailer in v1; the
  reset link is logged to the server in dev and shown in the dev
  mailer UI; the prod adapter is documented as v1.1).
- **Acceptance:** Vitest tests; Playwright "request reset, see the
  link in dev, set a new password, log in".
- **DoD:** test green; documented as a known limitation.

### T-06 — Courses CRUD

- **Priority:** P0
- **Files:** `src/server/courses/repository.ts`,
  `src/server/courses/route.ts` (or server actions), `app/(app)/courses/page.tsx`,
  `app/(app)/courses/[id]/page.tsx`, `app/(app)/courses/[id]/edit/page.tsx`.
- **Depends on:** T-04.
- **Acceptance:** create, list, edit, soft-delete a course; the
  ownership check returns 404 for cross-user attempts.
- **Tests:** Vitest API tests (happy + bad + cross-user); Playwright
  "create a course from the home CTA".
- **DoD:** tests green; course count shows on the home.

### T-07 — Assignments CRUD

- **Priority:** P0
- **Files:** `src/server/assignments/repository.ts`,
  `app/(app)/assignments/page.tsx`,
  `app/(app)/assignments/[id]/page.tsx`,
  `app/(app)/assignments/new/page.tsx`.
- **Depends on:** T-06.
- **Acceptance:** create, list, edit, toggle status, reorder
  checklist; the assignment is linked to a course; due date in
  the user's timezone.
- **Tests:** Vitest + Playwright; cross-user attempt is 404.
- **DoD:** tests green.

### T-08 — Home, Upcoming, Calendar

- **Priority:** P0
- **Files:** `app/(app)/page.tsx`, `app/(app)/upcoming/page.tsx`,
  `app/(app)/calendar/page.tsx`, `src/server/dashboard/repository.ts`.
- **Depends on:** T-06, T-07.
- **Acceptance:** home shows today + next 7 days + recent notes (none
  yet) + a "Create…" button. Upcoming groups by day. Calendar is a
  month grid. p95 < 250 ms server-side.
- **Tests:** Vitest for the repository; Playwright for the home.
- **DoD:** the E2E "sign up, create a course, create an assignment,
  see it on the home" passes.

**End of Day 1 checkpoint:** the demo above works; CI is green; the
team can move to Day 2.

## 3. Day 2 — Notes, search, attachments

**End-of-day demo:** create a note, type, see autosave; attach a PDF;
search across notes; the home page now shows recent notes.

### T-09 — Notes CRUD + autosave

- **Priority:** P0
- **Files:** `src/server/notes/repository.ts`, `app/(app)/notes/page.tsx`,
  `app/(app)/notes/[id]/page.tsx`, `app/api/notes/[id]/route.ts` (PATCH
  for autosave), `src/lib/editor/NoteEditor.tsx`.
- **Depends on:** T-06.
- **Steps:** Markdown editor via a small wrapper around
  `react-markdown` + a textarea (or `tiptap` if a small enough build
  ships by Day 2; otherwise textarea is fine). Autosave: debounce
  800 ms, send PATCH, show "Saved…" indicator. Optimistic concurrency
  on `version` int.
- **Acceptance:** typing reflects on a refresh; offline typing is
  kept in localStorage and replayed on reconnect.
- **Tests:** Vitest repository; Playwright "type, refresh, content
  is there".
- **DoD:** tests green; the editor respects `prefers-reduced-motion`.

### T-10 — Attachment upload (one per note)

- **Priority:** P0
- **Files:** `src/server/blob/store.ts`,
  `src/server/blob/local.ts`, `src/server/blob/s3.ts`,
  `app/api/attachments/route.ts`,
  `app/api/attachments/[id]/route.ts` (GET download).
- **Depends on:** T-01 (MinIO), T-09.
- **Steps:** `BlobStore` interface; `LocalAdapter` writes to
  `.blobs/`; `S3Adapter` uses `@aws-sdk/client-s3`. Upload route
  uses `file-type` for MIME sniff; extension allowlist; 10 MB cap;
  storage key = `attachments/<userId>/<ulid>.<ext>`. Download route
  verifies ownership and sets `Content-Disposition: attachment`.
- **Acceptance:** upload a PDF, see a preview iframe (sandboxed) for
  PDF; download a TXT.
- **Tests:** Vitest with a temp dir; Playwright upload.
- **DoD:** tests green; rejected types return 415.

### T-11 — Search

- **Priority:** P0
- **Files:** `src/server/search/index.ts`, `app/api/search/route.ts`,
  `app/(app)/search/page.tsx`.
- **Depends on:** T-09.
- **Steps:** add a `tsvector` column on `Note` and `Assignment` via
  a generated column from a trigger; GIN index; query via
  `to_tsquery` with `plainto_tsquery` for user input. Debounce 200 ms
  in the UI. The route is rate-limited.
- **Acceptance:** typing 2 chars returns results in < 200 ms (cached)
  on a 5k-row seed; cross-user results never appear.
- **Tests:** Vitest with a seeded DB; Playwright search.
- **DoD:** tests green; `pg_trgm` available as a fuzzy fallback.

## 4. Day 3 — Artifact engine + 6 P0 capabilities

**End-of-day demo:** pick a note, click "Create DOCX", wait, download
a real `.docx` that opens in Word/LibreOffice.

### T-12 — Capability registry + first 6 adapters

- **Priority:** P0
- **Files:** `src/server/capability/registry.ts`,
  `src/server/capability/contract.ts`,
  `src/server/capability/health.ts`,
  `src/server/capability/adapters/<id>/index.ts` (one folder per
  capability; today: `markdown`, `html`, `json`, `csv`, `pdf`, `docx`).
- **Depends on:** T-01, T-13 (the orchestrator — T-13 is being
  scheduled next; in practice T-12 and T-13 are paired).
- **Steps:** the `Capability` interface (see `14 §3`); the
  registry is a Map; the health check is invoked every 60 s; the
  registry's `run()` is what handlers call.
- **Acceptance:** 6 adapters, each with a unit test that produces
  a real file from a fixture and validates it; the registry's
  `run()` returns the validated buffer.
- **DoD:** tests green.

### T-13 — Artifact entity + orchestrator

- **Priority:** P0
- **Files:** `src/server/artifact/orchestrator.ts`,
  `src/server/artifact/validator.ts`,
  `src/server/artifact/queue.ts` (BullMQ),
  `app/api/create/route.ts`,
  `app/api/artifacts/route.ts`,
  `app/api/artifacts/[id]/route.ts`,
  `app/api/artifacts/[id]/download/route.ts`,
  `app/(app)/create/page.tsx`,
  `app/(app)/artifacts/page.tsx`,
  `app/(app)/artifacts/[id]/page.tsx`.
- **Depends on:** T-03 (schema — `Artifact` and `CapabilityRun`
  models), T-10 (blob store), T-12 (registry).
- **Steps:** orchestrator picks an adapter by capabilityId, runs it,
  validates, stores the buffer, writes the `Artifact` row, writes
  the `CapabilityRun` row, returns a `Location` header.
- **Acceptance:** "Create DOCX" works end-to-end; the validator
  parses the DOCX; the download route streams the file; the audit
  log row is written.
- **DoD:** tests green; the E2E "create DOCX, download, open"
  passes.

## 5. Day 4 — Remaining 12 capabilities + AI

**End-of-day demo:** "Create PPTX from these notes" returns a real
PPTX. "Summarize" works on a long note.

### T-14 — PPTX, XLSX adapters

- **Priority:** P0
- **Files:** `src/server/capability/adapters/pptx/`,
  `src/server/capability/adapters/xlsx/`.
- **Acceptance:** a generated PPTX has slides; a generated XLSX has
  sheets. Both validated.

### T-15 — `.ipynb`, `.py`, `.js`, `.ts`, `.sql` adapters

- **Priority:** P0
- **Acceptance:** `.ipynb` validates against the notebook schema; a
  Python file is `python -m py_compile`-clean only if Python is
  present in the worker image (otherwise the validator runs only
  the JSON parse + extension check, and a warning is recorded).

### T-16 — Mermaid SVG, ZIP adapters

- **Priority:** P0
- **Acceptance:** the Mermaid adapter shells out to `mmdc` and
  returns the rendered SVG; the ZIP adapter bundles a list of
  capability outputs into a real `.zip` whose integrity check
  passes.

### T-17 — TSV, NDJSON, SVG adapters

- **Priority:** P0
- **Acceptance:** all validate.

### T-18 — Creator agent

- **Priority:** P0
- **Files:** `src/server/agent/creator.ts`, `src/server/agent/router.ts`,
  `app/api/agent/create/route.ts`.
- **Steps:** the agent takes a prompt + a `sourceNoteId?` and a
  `format?`; the system prompt is pinned; the model returns a
  JSON plan `{ capabilityId, args }`; the router picks the
  capability and runs it; the artifact is created.
- **Acceptance:** Playwright "type prompt, get DOCX" works.

### T-19 — Summarizer agent

- **Priority:** P0
- **Files:** `src/server/agent/summarizer.ts`,
  `app/api/agent/summarize/route.ts`.
- **Acceptance:** a 1k-word note produces a 3-bullet summary; the
  summary is stored on the note.

### T-20 — Breakdown agent

- **Priority:** P0
- **Files:** `src/server/agent/breakdown.ts`,
  `app/api/agent/breakdown/route.ts`.
- **Acceptance:** a 200-word assignment description produces 3–7
  sub-tasks; the sub-tasks are inserted as checklist items.

## 6. Day 5 — Quality, security, restore drill

**End-of-day demo:** CI is green; axe-core is 0 on the primary
screens; the restore drill works; the Playwright suite on the
preview URL is green.

### T-21 — CSP, headers, CSRF, rate limit Redis backend

- **Files:** `next.config.mjs` headers; `src/server/rate-limit/index.ts`;
  swap the in-memory token bucket for Redis.

### T-22 — Secret scan, dep audit, bundle check in CI

- **Files:** `.github/workflows/ci.yml` — add steps from `06 §6`.

### T-23 — Playwright on preview, axe-core, Lighthouse

- **Files:** `tests/e2e/`, `playwright.config.ts`, `lighthouserc.json`.

### T-24 — Backup + restore drill script

- **Files:** `scripts/backup.sh`, `scripts/restore-drill.sh`,
  `fly.toml` cron.

### T-25 — Audit log, health check, error reporting

- **Files:** `src/server/audit/log.ts`, `app/api/health/route.ts`,
  Sentry wiring.

### T-26 — Account export + delete

- **Files:** `src/server/account/export.ts`,
  `src/server/account/delete.ts`, `app/api/account/export/route.ts`,
  `app/api/account/delete/route.ts`, `app/(app)/settings/export/page.tsx`,
  `app/(app)/settings/delete/page.tsx`.

## 7. Day 6 — Stabilization buffer, release

### T-27 — Rollback runbook + on-call

- **Files:** `docs/runbooks/rollback.md`,
  `docs/runbooks/incident.md`.

### T-28 — Release notes

- **Files:** `RELEASE_NOTES.md`.

### T-29 — Post-release smoke test

- **Files:** `scripts/smoke.mjs`, wired into the GitHub Action that
  runs after Vercel promote.

### T-30 — Final stabilization

- Bug triage, doc fixes, small UX nits. No new features after 14:00
  UTC.

## 8. Parallelizable work

- All adapter tasks (T-14..T-17) can be parallelized across
  different files.
- Day 5 quality tasks (T-21..T-26) are mostly independent; pair
  them only on shared infra (e.g., the Sentry wiring).
- Documentation cleanup can run in parallel with code on Day 6.

## 9. What is sequential

- T-12/T-13 are paired.
- T-26 depends on T-04 (auth) and T-25 (audit).
- T-29 depends on T-25 (health check) and T-13 (artifacts).

## 10. Contingency

- **Vercel blocked:** swap to Fly.io static + Node for the web tier
  (1 day cost). The Next.js build is portable; the only Vercel-
  specific feature we use is the preview URL, which Fly has
  equivalents for.
- **Fly.io blocked:** swap to Render or Hetzner. The `fly.toml` is
  the only place we lock in.
- **S3 blocked:** use MinIO in production behind a Cloudflare tunnel.
  The `BlobStore` interface does not change.
- **OpenAI-compatible blocked:** the `noop` and `local-echo`
  providers work without any external service. We can ship the
  product with AI disabled and add the provider later.
- **A specific library is broken:** each adapter is a single
  folder; we can swap a library and re-run the adapter's unit
  test. The contract is the same.
