# Cogstone — Planning Pack

> **Audience:** the product owner and the implementation agent (human
> or AI) that will pick this up. This README is the entry point.
> The planning pack is the source of truth for the six-day build of
> **Cogstone**, a student-first workspace.

## How to read this pack

Read in this order. Total time: ~60 minutes.

| # | Doc | Time | Why |
| --- | --- | --- | --- |
| 1 | [`_CONTEXT.md`](_CONTEXT.md) | 5 min | Locked decisions; every other doc builds on this. |
| 2 | [`00_EXECUTIVE_PLAN.md`](00_EXECUTIVE_PLAN.md) | 6 min | Thesis, scope, top risks, the six-day outcome. |
| 3 | [`01_PRD.md`](01_PRD.md) | 10 min | Goals, non-goals, personas, JTBD, FRs, NFRs, the feature matrix. |
| 4 | [`03_ARCHITECTURE.md`](03_ARCHITECTURE.md) | 15 min | Stack, module map, deployment, the request and generation lifecycles. |
| 5 | [`04_DATA_MODEL_AND_API.md`](04_DATA_MODEL_AND_API.md) | 12 min | ER diagram, Prisma schema, REST contract, authz. |
| 6 | [`13_ARTIFACT_GENERATION.md`](13_ARTIFACT_GENERATION.md) | 12 min | Format matrix, adapter contract, validation, sandbox, journeys. |
| 7 | [`14_PLUGIN_AND_CAPABILITY_SYSTEM.md`](14_PLUGIN_AND_CAPABILITY_SYSTEM.md) | 12 min | Plugin taxonomy, contract, registry, permission model, test harness. |
| 8 | [`02_USER_JOURNEYS_AND_UX.md`](02_USER_JOURNEYS_AND_UX.md) | 10 min | IA, screen specs, flows, design system, a11y. |
| 9 | [`05_SECURITY_PRIVACY_ACCESSIBILITY.md`](05_SECURITY_PRIVACY_ACCESSIBILITY.md) | 8 min | Threat model, auth, CSRF/XSS/SQLi, rate limits, privacy, a11y. |
| 10 | [`06_TESTING_AND_RELEASE.md`](06_TESTING_AND_RELEASE.md) | 8 min | Test pyramid, per-FR tests, quality gates, CI, deploy, rollback, release checklist. |
| 11 | [`07_SIX_DAY_EXECUTION_PLAN.md`](07_SIX_DAY_EXECUTION_PLAN.md) | 10 min | Day-by-day milestones and the T-01..T-30 task list. |
| 12 | [`08_OPENCODE_PLAYBOOK.md`](08_OPENCODE_PLAYBOOK.md) | 6 min | How the implementation agent works, with prompt templates. |
| 13 | [`09_DECISIONS_AND_ASSUMPTIONS.md`](09_DECISIONS_AND_ASSUMPTIONS.md) | 5 min | The decision log and the assumptions + how to validate them. |
| 14 | [`10_TASKS.json`](10_TASKS.json) | 5 min | Machine-readable task index; updated as work progresses. |
| 15 | [`11_RISK_REGISTER.md`](11_RISK_REGISTER.md) | 5 min | Top risks and contingencies. |
| 16 | [`12_DEFINITION_OF_DONE.md`](12_DEFINITION_OF_DONE.md) | 3 min | Project-wide and per-feature DoD. |
| 17 | [`15_GENERATION_AND_PLUGIN_TEST_MATRIX.md`](15_GENERATION_AND_PLUGIN_TEST_MATRIX.md) | 5 min | Per-format and per-capability test matrix. |

## What this is and what it isn't

- This is a **planning pack**, not a product. The product does not
  exist yet; this is the brief for the agent that will build it.
- The 17 documents in this pack are **internally consistent**. If
  you find a contradiction, log it in `09_DECISIONS_AND_ASSUMPTIONS.md`
  and resolve in favor of the locked decision in `_CONTEXT.md §4`.
- The product ships on **Day 6 (2026-10-26 UTC)**. "Production
  quality" means reliable, secure, tested, observable, deployable,
  and backed up — not feature-complete.

## The three product decisions the owner must make

These are in `09_DECISIONS_AND_ASSUMPTIONS.md §C` and `01_PRD.md §9`.
The defaults are strong; the owner only needs to confirm or override.

1. **Persona narrow.** University (default) or upper-secondary.
2. **Hosting.** Vercel + Fly.io (default) or self-hosted on Hetzner.
3. **AI in v1.** (a) none, (b) off-by-default with an OpenAI-
   compatible provider (default), (c) plus a local "echo" provider
   for offline demos.

If the owner has not replied by the end of Day 1, the defaults
hold.

## Handoff to the implementation agent

### Environment

```bash
# Required
node 20+
pnpm 9+
docker + docker compose
psql 16 client (for `pg_isready` and `pg_dump`)
redis-cli

# Cloud accounts (owner must provide before Day 5)
vercel.com account
fly.io account
s3-or-r2 bucket + access key
sentry.io project + DSN
uptime monitor (any free service)

# Optional (owner can defer)
openai.com (or any openai-compatible) API key — for AI features
mail provider (resend.com, postmark) — for password reset emails;
  the dev console adapter covers v1
```

### First OpenCode prompt

```
You are working in the Cogstone repository. The canonical
implementation plan is in /workspace/planning/. Read
07_SIX_DAY_EXECUTION_PLAN.md and pick up T-01 — Repository
skeleton and config.

Read first:
- /workspace/planning/_CONTEXT.md
- /workspace/planning/00_EXECUTIVE_PLAN.md
- /workspace/planning/01_PRD.md
- /workspace/planning/03_ARCHITECTURE.md

Implement T-01 to its acceptance criteria. Use the smallest
coherent change. Add the test stubs called out in 10_TASKS.json.
Run pnpm install; pnpm dev. Confirm the dev server boots and
curl http://localhost:3000/api/health returns 200 (the T-35
mock). Then commit on a branch named cogstone/T-01-skeleton,
open a PR, and report the actual command output.
```

### First task ID

**T-01** — Repository skeleton and config. See
`07_SIX_DAY_EXECUTION_PLAN.md §2`.

### Day 1 vertical slice — proof it works

```bash
# After T-01..T-08 land on Day 1:
pnpm install
bash scripts/dev-up.sh
pnpm db:push
pnpm seed
pnpm dev

# In a browser, sign up, create a course, create an assignment
# with a due date, and verify it shows on the home page.
# Then:
pnpm test:e2e -- tests/e2e/day1-vertical-slice.spec.ts
# All steps green.
```

The single command that proves the Day 1 slice works is:

```bash
pnpm test:e2e -- --grep "vertical slice"
```

## Quick reference: the locked decisions

See `_CONTEXT.md §4` for the full table. The five most
consequential:

1. **Modular monolith on Next.js 14 (App Router) + Postgres 16 +
   Prisma 5.** No microservices, no K8s.
2. **Auth: Lucia + Argon2id + HttpOnly cookies.** No third-party
   login in v1.
3. **In-process TypeScript modules in a `CapabilityRegistry`.**
   No public plugin marketplace in v1.
4. **Generated notebooks are validated, never executed.** v1.1
   sandbox is documented but not built.
5. **AI is optional, off by default**, with `noop`, `local-echo`,
   and `openai-compat` adapters. No silent opt-in.

## Quick reference: the P0 format set

From `13_ARTIFACT_GENERATION.md §3` and `09_D-16`:

`MD, HTML, PDF, DOCX, PPTX, XLSX, CSV, JSON, .ipynb, .py, .js,
.ts, .sql, Mermaid SVG, ZIP, TSV, NDJSON, SVG`

If a file type is not in this list, it is not in v1.0.

## Update rules for this pack

- A new decision: add a row at the top of section A in `09`.
- A new assumption: add a row at the top of section B in `09`.
- A change in scope: update `01_PRD.md` *and* the FR list in
  `06 §2` *and* the task index in `10_TASKS.json` *and* the test
  matrix in `15`. All four, in the same commit.
- A risk realized: file a postmortem, move the risk to
  "Triggered" in `11_RISK_REGISTER.md`, link to the postmortem.

## Contact and ownership

- **Product owner:** the person who handed you this brief. They
  answer the three decisions in `01_PRD.md §9`.
- **Implementation agent:** the AI or engineer who will execute
  the playbook in `08`.
- **This plan:** authored by the planning agent on 2026-10-20 UTC,
  in a single pass with parallel deep-agent tracks for the
  technical docs and a synthesis pass for the day-by-day
  schedule.
