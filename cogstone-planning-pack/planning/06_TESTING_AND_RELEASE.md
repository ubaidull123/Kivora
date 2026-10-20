# 06 — Testing, Quality Gates, and Release Engineering

> **Scope.** Test pyramid, per-FR acceptance criteria, quality gates,
> CI steps, deployment, rollback, backup/restore, and the release
> checklist. Every other doc in this pack is expected to align with
> the FR IDs below. The threat model and privacy controls are in
> `05_SECURITY_PRIVACY_ACCESSIBILITY.md`.

## 1. Test pyramid

| Layer | Tool | Where it runs | Coverage target |
| --- | --- | --- | --- |
| Unit | Vitest | CI, every PR | ≥ 80% on `src/server/**` |
| Integration | Vitest + real Postgres + Redis (docker compose) | CI, every PR | every API handler has at least one happy + one failure test |
| API (handler-level) | Vitest with session mock | CI, every PR | one per route |
| Contract | Vitest + Zod schemas + fixture JSON | CI, every PR | every request/response schema |
| E2E | Playwright on a preview deploy | CI, every PR (preview URL) | critical journeys per §2 |
| Accessibility | axe-core in Playwright | CI, every PR | 0 violations on primary screens |
| Load | k6 | Weekly cron | p95 < 250 ms API, < 800 ms home |
| Restore drill | Bash + pg_restore | Weekly cron | a clean restore into a throwaway DB |

## 2. Acceptance criteria per FR (Given/When/Then)

The full set of FRs is in `01_PRD.md §5`. Here is the testable
form for each. **Every P0 feature must be backed by at least one
E2E test in this list** to be considered done.

### FR-1 — Auth lifecycle

- **G1-W-T:** a new user can submit the signup form with a valid
  email and a 12+ char password; the API returns 201; a session
  cookie is set; the home page renders.
- **G1-W-T (bad):** a weak password (< 12 chars) is rejected with
  400 and a `weak_password` error code.
- **G1-W-T (login):** an existing user can log in; the API returns
  200; a fresh session cookie is set; the previous session is
  rotated.
- **G1-W-T (logout):** clicking logout deletes the session server-
  side and clears the cookie; subsequent requests with the old
  cookie get 401.
- **G1-W-T (reset):** the user can request a reset email; the email
  contains a link with a signed token; clicking the link opens a
  "set new password" form; submitting it deletes the token, sets a
  new hash, and logs the user in.
- **G1-W-T (delete):** account delete soft-deletes the user; the
  user cannot log in; after 30 days the row and blobs are gone.

### FR-2 — Timezone

- **G2-W-T:** the signup form requires a timezone (default = browser
  zone); the user can change it in Settings; all deadline renders
  reflect the chosen zone.

### FR-3 — Courses CRUD

- **G3-W-T:** create, list, edit, soft-delete a course; archived
  courses are not in the default list but are recoverable for 30
  days.

### FR-4 — Assignments CRUD

- **G4-W-T:** create with title, due date+time, course, status,
  priority, description; edit any field; toggle status; reorder
  checklist items; the home page shows the next 7 days.

### FR-5 — Notes CRUD + autosave

- **G5-W-T:** create a note, type, wait 800 ms; the network panel
  shows a `PATCH /api/notes/:id` request and the UI shows
  "Saved…"; refresh the page; the content is there.
- **G5-W-T (offline):** in DevTools "Offline" mode, type; the UI
  shows "Offline — saved locally"; on reconnect, the change
  syncs.

### FR-6 — Attachments

- **G6-W-T:** attach a PDF (≤ 10 MB) to a note; the preview shows
  the first page inline; the attachment is downloadable.
- **G6-W-T (rejection):** attach a 12 MB file → the UI shows
  "Too large" and the API returns 413.

### FR-7/8 — Upcoming + Calendar

- **G7-W-T:** with 5 assignments across 3 days, the Upcoming view
  groups by day; p95 render < 250 ms.
- **G8-W-T:** the Calendar view shows the same data in a month
  grid with badges.

### FR-9 — Home dashboard

- **G9-W-T:** home renders today + next 7 days + recent notes + a
  "Create…" button on a 13" laptop without scrolling.

### FR-10 — Search

- **G10-W-T:** typing 2 characters in the search bar returns
  ranked results from notes and assignment titles within 200 ms
  (debounced); results respect ownership.

### FR-11 — Import

- **G11-W-T:** the user can upload a JSON export from another
  account and a CSV of assignments; on success the rows are
  present; on row errors, the UI lists them and no partial writes
  occur.

### FR-12 — Export + delete

- **G12-W-T:** the user can click "Export everything" and get a
  ZIP with JSON + attachments; the user can click "Delete my
  account" and confirm by typing their email; the session is
  killed and a 30-day soft-delete window starts.

### FR-13 — Create

- **G13-W-T:** the user types "make a DOCX report outline from this
  note", picks a note, the system infers `docx`, the user confirms,
  the worker runs, the artifact row appears in the artifact list,
  the file downloads and opens in Word/LibreOffice.
- **G13-W-T (validation):** the generated DOCX contains the
  expected headings and at least 200 words.

### FR-14 — First-party capabilities

- **G14-W-T:** `/settings/capabilities` lists 18 capabilities with
  status; toggling one off disables it immediately; "Test" returns
  a green check for healthy ones.

### FR-15 — AI

- **G15-W-T (off by default):** a fresh user sees AI features
  disabled; the settings screen has a clear "Enable AI" toggle.
- **G15-W-T (summarize):** on a long note, "Summarize" returns a
  3-bullet summary within 6 s; the summary is stored on the note.
- **G15-W-T (cost cap):** the user's daily cap is enforced; the
  UI shows the remaining budget.

### FR-16 — Audit log

- **G16-W-T:** the user can view their own audit log; the entries
  reflect their actions; cross-user attempts to read the log
  return 404.

### FR-17 — Health

- **G17-W-T:** `GET /api/health` returns `{ status: "ok", checks: { db: "ok", redis: "ok", blob: "ok", ai: "disabled" } }` and the deploy monitor can read it.

## 3. Negative tests

- Invalid Zod input → 400 with `validation_failed` error code.
- Oversized upload → 413.
- Wrong owner (cross-user) → 404.
- Expired session → 401.
- Disabled capability → 422 with `capability_disabled`.
- Rate-limit hit → 429 with `Retry-After`.
- AI provider down → 503 with `ai_unavailable`; the rest of the
  app keeps working.

## 4. Permission tests

- A test per (entity × action) for `owner` rows: succeeds.
- A test per (entity × action) where the row belongs to a
  different user: returns 404.
- A test per (entity × action) where the session is anonymous:
  returns 401 (or 404 for read on collections, to avoid count
  leaks).

## 5. Quality gates (must pass to merge)

1. `pnpm format:check` (Prettier, zero diff).
2. `pnpm lint` (ESLint, zero warnings).
3. `pnpm typecheck` (`tsc --noEmit`, zero errors).
4. `pnpm test:unit` (Vitest, ≥ 80% on `src/server/**`).
5. `pnpm test:integration` (Vitest + docker compose).
6. `pnpm test:contract` (Zod fixtures).
7. `pnpm test:e2e` (Playwright on preview).
8. `pnpm test:a11y` (axe-core, 0 violations on primary screens).
9. `pnpm build` (Next.js production build).
10. `pnpm bundle:check` (main route < 250 kB gz).
11. `pnpm lighthouse` (home score ≥ 90).
12. `pnpm secret:scan` (`gitleaks`, 0 findings).
13. `pnpm dep:audit` (`pnpm audit --prod --audit-level=high`, 0
    high/critical).

## 6. CI steps (GitHub Actions)

Single workflow, on `pull_request` and on push to `main`:

```yaml
name: ci
on:
  pull_request: {}
  push:
    branches: [main]
jobs:
  test:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:16
        env: { POSTGRES_USER: cog, POSTGRES_PASSWORD: cog, POSTGRES_DB: cog_test }
        ports: ["5432:5432"]
        options: --health-cmd "pg_isready -U cog" --health-interval 5s --health-timeout 5s --health-retries 5
      redis:
        image: redis:7
        ports: ["6379:6379"]
        options: --health-cmd "redis-cli ping" --health-interval 5s --health-timeout 5s --health-retries 5
      minio:
        image: minio/minio
        env: { MINIO_ROOT_USER: cog, MINIO_ROOT_PASSWORD: cogcogcog }
        ports: ["9000:9000", "9001:9001"]
        options: server /data --console-address ":9001"
    steps:
      - uses: actions/checkout@v4
      - uses: pnpm/action-setup@v4
        with: { version: 9 }
      - uses: actions/setup-node@v4
        with: { node-version: 20, cache: pnpm }
      - run: pnpm install --frozen-lockfile
      - run: cp .env.example .env
      - run: pnpm prisma generate
      - run: pnpm db:push
      - run: pnpm seed:test
      - run: pnpm format:check
      - run: pnpm lint
      - run: pnpm typecheck
      - run: pnpm test:unit
      - run: pnpm test:integration
      - run: pnpm test:contract
      - run: pnpm test:e2e
      - run: pnpm test:a11y
      - run: pnpm build
      - run: pnpm bundle:check
      - run: pnpm lighthouse --url=http://localhost:3000 --only-categories=performance
      - run: pnpm secret:scan
      - run: pnpm dep:audit
```

## 7. Production environment variables (by name, never value)

| Name | Purpose | Where set |
| --- | --- | --- |
| `COGSTONE_ENV` | `development` / `staging` / `production` | Vercel + Fly |
| `COGSTONE_DATABASE_URL` | Postgres connection string | Fly secret |
| `COGSTONE_REDIS_URL` | Redis connection string | Fly secret |
| `COGSTONE_BLOB_ENDPOINT` | S3 endpoint (R2 / AWS / MinIO) | Fly + Vercel |
| `COGSTONE_BLOB_BUCKET` | Bucket name | Fly + Vercel |
| `COGSTONE_BLOB_ACCESS_KEY_ID` | S3 access key | Fly + Vercel |
| `COGSTONE_BLOB_SECRET_ACCESS_KEY` | S3 secret | Fly secret |
| `COGSTONE_SESSION_SECRET` | Session HMAC | Fly + Vercel |
| `COGSTONE_AI_PROVIDER` | `noop` / `local-echo` / `openai-compat` | Vercel + Fly |
| `COGSTONE_AI_BASE_URL` | OpenAI-compatible base URL | Vercel + Fly |
| `COGSTONE_AI_API_KEY` | API key for the provider | Fly + Vercel |
| `COGSTONE_AI_DAILY_CAP_USD` | Per-user daily cap (default 1) | Vercel + Fly |
| `COGSTONE_SENTRY_DSN` | Sentry project DSN | Vercel + Fly |
| `COGSTONE_MAX_UPLOAD_BYTES` | Upload size cap (default 10485760) | Vercel + Fly |
| `COGSTONE_CORS_ORIGIN` | Allowed CORS origin (prod) | Vercel |
| `COGSTONE_BACKUP_BUCKET` | Where `pg_dump` lands | Fly secret |
| `COGSTONE_UPTIMER_URL` | URL the uptime monitor pings | Vercel |

## 8. Deployment process

1. PR merged to `main`.
2. Vercel builds and deploys the web app to a preview URL.
3. CI runs the post-deploy smoke test on the preview URL.
4. On green, the Vercel "promote to production" workflow runs.
5. The Fly.io worker image is built and released; the release
   runs `prisma migrate deploy` (forward-only) before serving
   traffic; health check is the same `/api/health` endpoint.
6. The release is complete when `/api/health` returns `200` for
   2 consecutive minutes.

The smoke test is a Node script (`scripts/smoke.mjs`) that hits
`/api/health`, signs up a test user, creates a course, creates an
assignment, runs a "Create DOCX from a note" job, and downloads
the file. Each step asserts a shape; failure aborts the deploy.

## 9. Rollback

- **Vercel:** "Promote previous deployment" in the dashboard is the
  one-click rollback. The previous deployment's URL is preserved.
- **Fly.io:** `fly releases rollback` is the one-click rollback.
  Fly auto-rolls back on health-check failure (3 consecutive
  failures within 60 s).
- **Database migrations** are forward-only; a bad migration is
  followed by a forward-fix migration in the next release. We do
  not run destructive migrations without a confirmation step in
  CI.
- **Runbook** in `docs/runbooks/rollback.md` (to be authored on
  Day 1 by the implementation agent).

## 10. Backup and restore

- Nightly `pg_dump --format=custom --no-owner` to the backup
  bucket, 14-day retention.
- A weekly cron runs `pg_restore` into a throwaway DB and asserts
  row counts against the live DB (a smoke check, not a full
  diff).
- The exact commands live in `scripts/backup.sh` and
  `scripts/restore-drill.sh`; they are run on a `cron` schedule
  inside the Fly app.
- The restore drill is the proof that backups are real. A failed
  drill pages the on-call via Sentry.

## 11. Release checklist

### Pre-release (T-24 h)

- [ ] All P0 FRs have green tests.
- [ ] `pnpm dep:audit` clean.
- [ ] Lighthouse ≥ 90 on home.
- [ ] axe-core 0 violations.
- [ ] Backup of production DB taken.
- [ ] Release notes drafted; preview URL linked.

### At release

- [ ] Vercel promote-to-prod green.
- [ ] Fly release green.
- [ ] Smoke test green on production URL.
- [ ] `/api/health` green for 2 min.

### Post-release (T+1 h)

- [ ] Sentry error rate < 0.1%.
- [ ] p95 home < 800 ms (synthetic).
- [ ] No new audit-log anomalies.
- [ ] Status page updated.

## 12. Post-deployment smoke test

`scripts/smoke.mjs` runs after every release. Six steps:

1. `GET /api/health` → 200, `status: "ok"`.
2. `POST /api/auth/signup` with a random email → 201.
3. `POST /api/courses` → 201, course id returned.
4. `POST /api/assignments` linked to the course → 201.
5. `POST /api/create` with `{ prompt: "make a DOCX outline", sourceNoteId: <seeded>, format: "docx" }` → 202, then poll until `status: "ready"`, then `GET /api/artifacts/:id/download` returns a real `.docx` file that opens in Word/LibreOffice.
6. `GET /api/artifacts/:id` → metadata, owner = the signed-up user.

Steps 1–4 are CI on every preview. Steps 5–6 are run after each
production release.

## 13. Six-day realism

- **Day 1:** skeleton + auth + 1 vertical slice (signup → course → assignment → home).
- **Day 2:** notes + autosave + search + attachments.
- **Day 3:** artifact engine + 6 of 18 P0 capabilities (md, html, docx, pdf, csv, json).
- **Day 4:** remaining 12 capabilities + AI (Summarizer, Breakdown, Creator) + tests.
- **Day 5:** security/quality (CSP, rate limits, secret scan, restore drill, Playwright on preview).
- **Day 6:** stabilization buffer, rollback runbook, release notes, on-call rotation, post-release smoke.

Source: "OWASP Top 10 for Web Application Security", checked 2026-10-20, <https://owasp.org/www-project-top-ten/>.
Source: "NIST SP 800-63B Digital Identity Guidelines", checked 2026-10-20, <https://pages.nist.gov/800-63-3/sp800-63b.html>.
Source: "Prisma docs — production migrations", checked 2026-10-20, <https://www.prisma.io/docs/orm/prisma-migrate/workflows>.
