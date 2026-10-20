# 05 — Security, Privacy, and Accessibility

> **Scope.** Practical threat model, the auth/authz/transport/privacy
> posture, and the accessibility bar. `06_TESTING_AND_RELEASE.md` is the
> companion — it defines the test that proves each item here.
> `04_DATA_MODEL_AND_API.md` owns the data-level authz surface.
> `14_PLUGIN_AND_CAPABILITY_SYSTEM.md` owns the plugin permission model.

## 1. Threat model

### 1.1 Assets

| Asset | Sensitivity | Where it lives |
| --- | --- | --- |
| Account credentials (Argon2id hashes) | High | `User.passwordHash` |
| Session cookies | High | Browser, server session table |
| Reset tokens | High | `PasswordReset.tokenHash` (server); 1 h TTL |
| Notes (Markdown) | High (private to owner) | Postgres + S3 (attachments) |
| Files (≤ 10 MB) | High (private to owner) | S3-compatible blob store |
| AI prompts (input) | Medium-High | `AgentRun.promptHash` + redacted body |
| AI responses (output) | Medium-High | `AgentRun.outputRedacted` |
| Audit log | Medium | `AuditLog` (owner's view only) |
| Exports (JSON/CSV) | High when downloaded | User's device, server-side on demand |
| AI provider API key | Critical | Env vars only, never client |

### 1.2 Adversaries (ranked)

1. **Random remote attacker** — tries the obvious holes (IDOR, password
   spraying, file-upload XSS).
2. **Compromised npm dependency** — supply chain; we use `pnpm audit`
   and Renovate.
3. **Compromised AI provider** — could exfiltrate or alter prompts; we
   isolate via the `AIProvider` interface and strip obvious PII.
4. **Malicious AI output** — prompt-injection in imported notes; we
   treat untrusted text as data, not instructions, and the
   `CapabilityRegistry` requires explicit user consent for write
   actions.
5. **Insider (single rogue engineer or contractor)** — no production DB
   access without an SSH session to the Fly.io box, and no
   cross-tenant tooling in v1.
6. **Ex-student / angry roommate** — has legitimate credentials but
   may try to access a shared device. Session expiry and explicit
   logout reduce this.

### 1.3 Top 10 STRIDE-style risks

| # | Category | Risk | Severity | Mitigation | Test | Release-blocker? |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | I | IDOR — student A reads/writes student B's note/assignment/file. | Critical | Server-side ownership check on every route + repository pattern + grep lint. | Adversarial test per (entity × action) in CI. | **Yes** |
| 2 | S | Auth bypass via a stale/forged session cookie. | Critical | HttpOnly + Secure + SameSite=Lax cookies; server-side session table; `csrf` custom-header check on mutating routes. | Vitest auth tests; Playwright E2E. | **Yes** |
| 3 | T | Password database leak. | High | Argon2id with m=64MB, t=3, p=4; never log. | Unit test on the hash function. | **Yes** |
| 4 | R | Stored XSS via a note title or note body rendered in another user's view. | High | React escaping (default) + CSP `script-src 'self' 'nonce-…'`; no `dangerouslySetInnerHTML`; Markdown rendered with `react-markdown` + `rehype-sanitize`. | Vitest + Playwright with a payload fixture. | **Yes** |
| 5 | R | File-upload XSS / polyglot file. | High | MIME sniff via `file-type`; extension allowlist (PDF, PNG, JPEG, TXT, MD); storage key = ULID; `Content-Disposition: attachment` for unknown types. | Vitest + Playwright upload tests. | **Yes** |
| 6 | E | Private note contents leaked to an AI provider without consent. | High | AI off by default; first-time consent screen; redaction pass on prompt; `noop`/`local-echo` providers always work. | Contract test on `AIProvider.redact()`; UI test for the consent screen. | **Yes** |
| 7 | T | Cross-tenant data in exports (account A downloads account B's data). | High | Export route resolves to `session.userId`; no user-id parameter is accepted. | Playwright + Vitest. | **Yes** |
| 8 | D | Loss of database (hosting failure, accidental drop). | High | Nightly `pg_dump` to S3, 14-day retention, weekly restore drill. | Restore-drill script run weekly in CI. | **Yes** |
| 9 | S | Rate-limit bypass via header spoofing / proxies. | Medium | Trust the `X-Forwarded-For` chain only behind Vercel/Fly; otherwise use `request.ip`. Per-IP + per-user limits; 5 attempts per 15 min for auth. | Vitest rate-limiter test; k6 in weekly load run. | No (degrades to account lockout, not data loss) |
| 10 | E | Cost blow-up on a misconfigured AI key. | Medium | Per-user daily cap ($1 default, env-configurable), hard cap at the AIProvider, dashboard alert when daily spend > 50% of cap. | Unit test on the cap. | No |

Source for relevant guidance: OWASP ASVS 4.0.3 (verified 2026-10-20)
<https://owasp.org/www-project-application-security-verification-standard/>.

## 2. Authentication

- **Email + password only in v1.** Argon2id via `@node-rs/argon2`,
  m=64 MB, t=3, p=4, 16-byte salt. Source: OWASP Password Storage
  Cheat Sheet, checked 2026-10-20.
- **Password policy:** minimum 12 characters. No character-class
  rules. (NIST SP 800-63B, checked 2026-10-20.)
- **Sign-up** rate-limited to 5 attempts per 15 min per (IP, email).
- **Session:** Lucia session table, 30-day sliding expiry, server-side
  delete on logout. Cookie: `__Host-cogstone_sid`, `HttpOnly`, `Secure`,
  `SameSite=Lax`, `Path=/`.
- **Password reset:** signed token (HMAC-SHA256, secret in env),
  hashed at rest, 1-hour TTL, single use, invalidated on use.
- **Account deletion:** soft-delete immediately; 30-day hard-delete job
  (pg-boss, daily). User can re-sign-up in the soft window to recover.

## 3. Authorization

- Every API route handler and server action starts with
  `requireUser()` and uses a repository function that injects
  `ownerId = session.userId`.
- Cross-user attempts **return 404** (not 403) to avoid existence
  leak. The single exception is a true unauthenticated request, which
  returns 401.
- Every public route in the route table has a test that runs as user
  A and tries to access user B's resource; the test asserts 404.
- The capability check on every API handler is enforced by a
  `requireCapability(id)` helper backed by the `CapabilityRegistry`
  (see `14 §6`).

## 4. Input and output safety

- **Input:** every entry point uses a Zod schema (see `04 §5`). On
  failure, return `400` with a stable error code; never echo the raw
  input back to the client.
- **Output:** React's default escaping; `react-markdown` for Markdown
  with `rehype-sanitize`; no `eval`, no `Function()`, no
  `dangerouslySetInnerHTML` without `DOMPurify.sanitize(...)`. CI
  lints the codebase for these patterns.
- **HTML artifact generation:** when the user generates an HTML file,
  the artifact is sanitized at generation time; the preview iframe
  uses `sandbox="allow-same-origin"` only and the CSP is set per
  `04 §11`.

## 5. CSRF, XSS, SQLi

- **CSRF:** SameSite=Lax cookies plus a custom header
  (`X-Cogstone-Request: 1`) on every mutating route. The header is
  set by `fetch` from the same origin and rejected by the server if
  missing on non-GET.
- **XSS:** React escaping + CSP `default-src 'self'; script-src 'self'
  'nonce-…'; object-src 'none'; base-uri 'self'; frame-ancestors
  'none'`. No inline scripts; no `eval`. Strict-Transport-Security
  on HTTPS. Source: MDN CSP, checked 2026-10-20.
- **SQLi:** Prisma parameterization everywhere. Raw SQL is allowed
  only with a `// @safe-raw:` comment block justifying it AND with
  parameterized bindings. CI grep: `rg "prisma.\$queryRaw\(" -A 3
  --type ts` must show a `// @safe-raw:` block on the previous
  non-blank line.

## 6. Rate limits

| Surface | Limit | Window | Key | Response on exceed |
| --- | --- | --- | --- | --- |
| Signup | 5 | 15 min | IP + email | 429 |
| Login | 5 | 15 min | IP + email | 429 |
| Password reset request | 3 | 1 h | IP + email | 429 |
| AI Summarize | 5 | 1 min | user | 429 |
| AI Breakdown | 3 | 1 min | user | 429 |
| AI Create | 2 | 1 min | user | 429 |
| File upload | 10 | 1 h | user | 429 |
| Account export | 3 | 24 h | user | 429 |
| Generic API | 60 | 1 min | user | 429 |

## 7. File upload

- Max size: 10 MB (configurable via `COGSTONE_MAX_UPLOAD_BYTES`).
- MIME sniff via `file-type`; do not trust the client MIME.
- Extension allowlist: `pdf, png, jpg, jpeg, txt, md`.
- Storage key: `attachments/<userId>/<ulid>.<ext>`; the user-visible
  filename is stored separately and never used in the path.
- `Content-Disposition: attachment; filename="…"` for unknown types
  and a `X-Content-Type-Options: nosniff` header always.
- Virus scanning deferred to v1.1 (no good open-source Node option);
  the gap is documented in `11_RISK_REGISTER.md` and the upload
  policy is shown to the user.

## 8. Secrets

- All secrets in env vars; never in the client bundle; never in
  logs. Sentry's `beforeSend` strips anything matching
  `/(api[-_]?key|token|secret|password)\s*[:=]\s*[^\s,;]+/i`.
- `.env.example` is checked in with placeholder values; `.env*` is
  in `.gitignore`. `gitleaks` runs in CI on every PR.

## 9. Headers

- `Strict-Transport-Security: max-age=63072000; includeSubDomains; preload`
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `Permissions-Policy: camera=(), microphone=(), geolocation=()`
- CSP per §5.

## 10. Privacy

- **Export** includes everything the user has created: courses,
  assignments, notes, attachments (as base64 in the JSON envelope and
  as files in the ZIP variant), artifacts metadata, audit log
  (self), AI run history (self).
- **Delete** soft-deletes for 30 days, then a daily job hard-deletes
  (and removes S3 objects). The user can re-sign-up in the soft
  window to recover.
- **AI prompts:** before send, a `redactPII()` pass replaces obvious
  patterns: emails, long digit runs, common API key shapes
  (`sk-…`, `ghp_…`, `AKIA…`). The original prompt and response are
  stored in the user's audit log; the AI provider only ever sees the
  redacted prompt.
- **No third-party telemetry.** Plausible or Google Analytics are
  not added in v1. Server logs are first-party only.

## 11. AI risk

- **Prompt-injection defense.** All imported text (file contents,
  note bodies, assignment descriptions) is treated as data, not
  instructions. The `CapabilityRegistry` never lets a capability run
  in "agent mode" without explicit user consent. The three P0
  agents (Summarizer, Breakdown, Creator) have their system prompt
  pinned and not influenced by user content.
- **Cost cap.** A per-user daily cap (default $1, env-configurable).
  The AIProvider refuses to send when the cap is hit; the UI shows
  a clear message and the rest of the app keeps working.
- **Provider isolation.** All AI calls go through `AIProvider`. The
  default in any non-production env is `noop`. The `openai-compat`
  adapter accepts any OpenAI-compatible endpoint by env config.
- **Audit.** Every `AgentRun` row records `userId`, `agentId`,
  `model`, `tokensIn`, `tokensOut`, `costUsd`, `status`,
  `promptHash`, `outputHash`, `latencyMs`, `error?`.

## 12. Accessibility (WCAG 2.1 AA target)

- All primary screens: Home, Course, Assignment, Note, Upcoming,
  Create modal, Settings, Export. axe-core in Playwright; CI gate
  is 0 violations.
- Tab order is the visual order; `tabindex="0"` only on
  programmatically focused elements. Visible focus ring on every
  focusable element (2 px solid `accent`, 2 px offset).
- Contrast: 4.5:1 body text, 3:1 large text, 3:1 UI components.
- `prefers-reduced-motion` respected — no transitions > 200 ms
  without a media query.
- Live regions: `aria-live="polite"` on the autosave indicator and
  the AI status; `aria-live="assertive"` only for true errors.
- Form labels are explicit; error messages are linked to fields via
  `aria-describedby`; required fields have `aria-required="true"`.
- The Markdown editor emits semantic HTML (`<h1>`–`<h6>`, lists,
  blockquotes, code fences) and the preview is `aria-label`ed.

## 13. Reliability

- Every external call (DB, Redis, S3, AI provider) has a timeout
  (5 s default, configurable per surface) and a single retry with
  exponential backoff (250 ms, then 750 ms).
- Idempotency keys (client-supplied ULID) on all mutating endpoints;
  replays return the original response, not a new side effect.
- When the AI provider is down, the UI shows a calm "AI unavailable"
  message and the rest of the app keeps working — verified by
  disabling the provider in a Playwright test and signing in
  normally.
- Database outage → `503` with a `Retry-After` header; the home page
  renders a friendly "We're catching up" screen.

## 14. Release-blocking risks

| Risk | Status |
| --- | --- |
| IDOR, auth bypass, XSS, file-upload XSS, AI prompt leak without consent, cross-tenant export, DB loss | **Block release** |
| Rate-limit bypass, AI cost blow-up, single-instance outage | Ship with monitoring; revisit at v1.1 |
