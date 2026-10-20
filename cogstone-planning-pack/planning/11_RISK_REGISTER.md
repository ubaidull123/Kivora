# 11 — Risk Register

> **Scope.** The top risks that could prevent a usable release, with
> probability, impact, mitigation, owner, trigger, and contingency.
> Linked to the threat model in `05_SECURITY_PRIVACY_ACCESSIBILITY.md`
> (security risks) and the assumptions in
> `09_DECISIONS_AND_ASSUMPTIONS.md` (uncertainty risks).

## A. Top 5 schedule/correctness risks

| # | Risk | P | Impact | Mitigation | Owner | Trigger | Contingency |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | **Scope creep on artifacts** — adding a generator for every file type blows the schedule. | M | High | Format matrix in `13` is explicit. New formats are added by editing the matrix first, not the code. | Mavis (this plan) | A PR that adds an adapter not in the matrix. | Defer to v1.1; document the decision in `09`. |
| 2 | **Generated files are not real files** — a DOCX that "opens" but is empty, or a PDF that is a single broken page. | M | High | Per-format structural validators in `13 §8`; "the file opens" is explicitly forbidden in `08`. | Implementation | A generator's tests don't assert structure. | Demote the format to P1 and ship without it. |
| 3 | **Auth/IDOR regression** — a single missed ownership check is a data-breach-class bug. | L | Critical | Repository pattern + grep lint in `05 §3`; permission tests per (entity × action) in `04 §6`. | Implementation | A handler added without `requireUser()`. | Release-blocker until fixed. |
| 4 | **AI prompt leak** — student notes are sent to an external model without consent or redaction. | M | High | Default-off; redaction pass; consent screen; `noop` provider; per-user cost cap. | Implementation | AI toggle found enabled in a fresh DB. | Disable the provider via env; ship with AI off. |
| 5 | **Six days isn't enough** — discovery happens too late. | M | High | Day 1 vertical slice + 6-hour stabilization buffer; daily "is this still P0?" review. | Mavis | End of Day 3 without a vertical slice. | Cut P1 features first, then defer P0 non-core, then cut hard. |

## B. Top 5 security risks (summary; full list in `05 §1.3`)

| # | Risk | Severity | Mitigation | Release-blocker? |
| --- | --- | --- | --- | --- |
| S1 | IDOR | Critical | `requireUser()` + repository + grep lint + tests | Yes |
| S2 | Auth bypass via forged cookie | Critical | HttpOnly+Secure+SameSite=Lax; server session; custom header | Yes |
| S3 | Stored XSS via note body | High | React escaping + CSP + `react-markdown`+`rehype-sanitize` | Yes |
| S4 | File-upload XSS / polyglot | High | MIME sniff + allowlist + storage key = ULID + nosniff | Yes |
| S5 | AI prompt leak | High | Default-off + redaction + consent + cap | Yes |

## C. Top 5 operational risks

| # | Risk | P | Impact | Mitigation | Contingency |
| --- | --- | --- | --- | --- | --- |
| O1 | **Vercel deploy fails or is rate-limited** | L | High | All Vercel-specific features have a portable fallback in `03 §1.1`. | Swap to Fly.io static + Node (1-day cost). |
| O2 | **Fly.io region is degraded** | L | High | Single region; `pg_dump` to S3 nightly; restore drill weekly. | Switch region; restore from backup into a new region. |
| O3 | **A specific npm library is broken or unmaintained** | M | Medium | Adapters are isolated; contract tests; a swap is local. | Replace with a maintained alternative; bump version. |
| O4 | **A specific OpenAI-compatible provider is unavailable** | M | Medium | `noop` and `local-echo` providers always work. | Ship with AI off; flip on per user. |
| O5 | **Disk fills up on the blob store** | L | High | Lifecycle policy: artifacts older than 90 days are soft-deleted (the user can re-create them from the prompt). | Alerting; manual cleanup. |

## D. Top 5 data risks

| # | Risk | P | Impact | Mitigation | Contingency |
| --- | --- | --- | --- | --- | --- |
| D1 | **DB loss** | L | Critical | Nightly `pg_dump` + weekly restore drill. | Restore from latest dump; lose ≤ 24 h. |
| D2 | **Blob loss** | L | High | S3 versioning; soft-delete window; user export includes blobs. | Restore from versioned S3. |
| D3 | **Cross-tenant data leak via export bug** | L | Critical | Export route resolves to `session.userId`; no user-id parameter is accepted; the route is in the permission test matrix. | Disable export; fix; re-enable. |
| D4 | **Audit log tampering** | L | High | Append-only table; no UPDATE/DELETE in the application's repository; monthly check on row counts. | Investigate; alert; restore from backup if necessary. |
| D5 | **AI response corrupts the database** | L | High | AI output is never written to the DB without an explicit user action (e.g., "Save as note"). | Disable AI; review; re-enable. |

## E. Risk re-evaluation cadence

- **Daily (Days 1-5, end of each day):** review the day's "known
  failures" and update this register.
- **Day 6 morning:** full review with the product owner; cut P1
  features if any P0 is still red.
- **Post-release (Day 6 + 7 days):** re-evaluate S1–S5 and the top
  5 schedule/correctness risks; archive the release.

## F. How to use this register

- New risks: add at the top of the relevant section with a
  `RISK-NN` ID.
- A risk that triggers: move it to a "Triggered" subsection and
  link to the PR / runbook entry.
- A risk that is realized: file a postmortem template
  (`docs/templates/postmortem.md`).
