# 01 — Product Requirements Document: Cogstone

> Source of truth for *what* we build. Source of truth for *how* is
> `03_ARCHITECTURE.md`. Source of truth for *when* is
> `07_SIX_DAY_EXECUTION_PLAN.md`.

## 1. Goals

- **G1.** A new student can sign up, create a course, add an assignment,
  write a note, and see their next deadline — in under 2 minutes total,
  on a phone or laptop, with no tooltip required.
- **G2.** A student can describe a deliverable in plain language and
  download a real, valid, hand-in-ready file in under 90 seconds for
  documents and 3 minutes for notebooks.
- **G3.** A student can leave Cogstone cleanly: full export, full
  deletion, in under 30 seconds each, with a confirmation record.
- **G4.** Cogstone is genuinely useful with AI completely disabled.
- **G5.** Cogstone survives the first 1,000 sign-ups on a single $30/mo
  VPS plus free-tier managed Postgres and Redis.

## 2. Non-goals (six-day release)

- **NG1.** Not a general-purpose workspace. No databases, no boards,
  no wikis, no relations between arbitrary entities.
- **NG2.** Not a multi-tenant SaaS for schools. Single workspace per
  user, no shared workspaces in v1.
- **NG3.** Not a real-time collab tool. No cursors, no live presence,
  no live document sync.
- **NG4.** Not a mobile-native app. Responsive web only.
- **NG5.** Not a public plugin platform. Plugins are first-party,
  in-process, versioned with the app.
- **NG6.** Not an LMS. No automatic ingestion from Canvas, Moodle,
  Google Classroom, Teams, or SIS. Manual CSV/JSON import only.
- **NG7.** Not an execution environment. We do not run user code, run
  notebook cells, or run macros. We generate and validate files.
- **NG8.** Not a research database. Citation management is a later
  milestone; v1 has reference import (BibTeX/RIS) and storage, not
  inter-citation.

## 3. Personas

The brief is opinionated: the *first* persona is the working student.
We deliberately do not design for the "I run a 200-person engineering
team" persona.

### P-A — Maya, first-year undergraduate (primary)

- 19, three courses this term, no prior productivity system.
- Uses a phone between classes and a laptop at home.
- Pain: "I have the syllabi in three different places, the deadlines
  in my head, and I keep missing the small ones."
- Success: opens the app on the bus, sees *CS 101 problem set due
  Friday*, taps the note from last week, and turns it into a DOCX
  outline on the way home.

### P-B — Tomás, returning student (secondary)

- 27, part-time, one online course and one in-person course.
- Already uses Notion, hates it. "I spend more time setting up pages
  than studying."
- Pain: needs something he can drop *into* without learning a system.
- Success: imports a CSV of his existing assignments, immediately has
  a working calendar view, and uses "Create…" once for a study-guide
  PDF.

### P-C — Aisha, study-group coordinator (out of scope for v1)

- 22, runs a 6-person study group. Would love shared notes. **Not in
  v1** — see `09_DECISIONS_AND_ASSUMPTIONS.md §D-13`. We do not design
  for her in this release.

## 4. Jobs to be done

- **JTBD-1.** When a syllabus lands in my inbox, I want to turn it into
  a course with assignments in under a minute, so I never lose a date.
- **JTBD-2.** When I open the app, I want to see what's due in the
  next week, so I can plan my week in one glance.
- **JTBD-3.** When I'm in class, I want to take a note in plain text
  that doesn't lose a single keystroke, so I can stop worrying about
  the editor.
- **JTBD-4.** When an assignment brief asks for a deliverable, I want
  to describe it in plain English and get a real file, so I'm not
  fighting Word at midnight.
- **JTBD-5.** When the term ends, I want to export or delete
  everything in one click, so I trust the app with my data.
- **JTBD-6.** When I want to find that one thing from three weeks ago,
  I want to type two words and get to it, so I don't have to remember
  the title.

## 5. Functional requirements (P0)

| ID | Requirement | Notes |
| --- | --- | --- |
| FR-1 | Sign up, log in, log out, password reset, account deletion. | Argon2id, HttpOnly cookies, 12+ char passwords. |
| FR-2 | Timezone captured at signup; all due dates in user's TZ. | IANA zone string, immutable unless user edits. |
| FR-3 | CRUD on Courses (name, code, term, color, optional notes). | Soft delete; recoverable for 30 days. |
| FR-4 | CRUD on Assignments (title, due date+time, course, status, priority, description, checklist). | Status: `todo / doing / done`. Priority: `low / med / high`. |
| FR-5 | CRUD on Notes (title, Markdown body, attached course, linked assignment). | Autosave every 800 ms idle, 5 s ceiling. |
| FR-6 | Attach one file (≤ 10 MB) to a note; preview only for safe types. | Allowed: PDF, PNG, JPEG, TXT, MD. Others force download. |
| FR-7 | "Upcoming" view: today + next 7 days, grouped by day, sorted by time. | Server-rendered, ≤ 2 s on cold start. |
| FR-8 | "Calendar" view: month grid with badges per day. | Same data as Upcoming. |
| FR-9 | Home dashboard: today's list, next 7 days, recent notes, "Create…" button. | One screen, no scroll on a 13" laptop. |
| FR-10 | Search: full-text on notes + assignment titles + course names. | Postgres `tsvector`, ranked results, debounced 200 ms. |
| FR-11 | Import: JSON (full Cogstone export) and CSV (assignments only). | Validate schema, report row errors, no partial writes. |
| FR-12 | Export: full JSON; assignments-only CSV; account delete. | All include a "what's in here" preview. |
| FR-13 | "Create…" affordance: type a request, pick a format, generate, download. | P0 formats per `13_ARTIFACT_GENERATION.md §3`. |
| FR-14 | First-party capability modules in a `CapabilityRegistry`. | See `14_PLUGIN_AND_CAPABILITY_SYSTEM.md §4`. |
| FR-15 | AI: Summarizer, Breakdown, Creator agents with per-user quotas. | Default off; opt-in in Settings. |
| FR-16 | Audit log: who did what, when, with what. | 90-day retention, queryable by user for own data. |
| FR-17 | Health check: `/api/health` returns DB + Redis + storage ping. | Used by uptime monitor and the deploy smoke test. |

## 6. Non-functional requirements (P0)

| ID | Requirement | Target | Test |
| --- | --- | --- | --- |
| NFR-1 | Cold-start to first byte on home page | < 800 ms p75 | Synthetic check, weekly. |
| NFR-2 | API p95 latency (non-AI) | < 250 ms | Synthetic check, weekly. |
| NFR-3 | AI request p95 | < 6 s for documents, < 12 s for notebook plan | Synthetic check, weekly. |
| NFR-4 | Uptime | 99.5% (good enough for v1) | Uptime monitor, monthly report. |
| NFR-5 | Data export correctness | 100% rows present, 100% blobs downloadable | Contract test, every release. |
| NFR-6 | Cross-user data access | 0 successful cross-tenant reads/writes | Adversarial test in CI. |
| NFR-7 | WCAG 2.1 AA on all primary screens | pass | axe-core in Playwright. |
| NFR-8 | Lighthouse performance score on home | ≥ 90 | CI gate. |
| NFR-9 | Backups | nightly, 14-day retention, restore-tested | Weekly restore drill. |
| NFR-10 | Dependency update SLA | patch within 14 days, minor within 30 | Dependabot + weekly triage. |
| NFR-11 | Log retention | 30 days hot, 1 year cold | Sentry + log sink. |
| NFR-12 | Bundle size | main route < 250 kB gzipped | CI gate. |

## 7. Feature matrix (P0 / P1 / Later)

| Feature | Priority | Note |
| --- | --- | --- |
| Email + password auth | P0 | |
| Magic-link sign-in | P1 | defer; password is enough for v1. |
| OAuth (Google) | Later | not needed for the v1 mission. |
| Courses (CRUD) | P0 | |
| Assignments (CRUD + checklist) | P0 | |
| Notes (Markdown + autosave) | P0 | |
| Attachments | P0 | one file per note, ≤ 10 MB. |
| Multiple files per note | P1 | |
| Upcoming + calendar | P0 | |
| Today widget | P1 | later; covered by Upcoming. |
| Search | P0 | |
| Tags / labels | Later | courses already give structure. |
| Shared / collaborative notes | Later | out of scope; see D-13. |
| Import JSON + CSV | P0 | |
| Export JSON + CSV | P0 | |
| Markdown export per note | P1 | |
| Real-time collab | Later | out of scope. |
| Mobile apps | Later | responsive web only. |
| AI Summarize / Break down / Create | P0 (off by default) | |
| General chat | Later | explicitly not in v1. |
| Plugin SDK | P1 (internal only) | see `14 §10`. |
| Public plugin marketplace | Later | not in v1. |
| Generated code/notebook execution | Later | generate-only in v1. |
| LMS adapters | Later | manual import only in v1. |
| Teams integration | Later | not in v1. |
| Citation manager (BibTeX) | Later | not in v1. |

## 8. Acceptance criteria (project-level)

A feature is "P0 done" only when:

1. Its automated tests pass in CI (unit, integration, E2E).
2. Its permission tests pass for at least the listed roles.
3. Its a11y checks (axe-core) pass for the involved screens.
4. The Day 1 vertical slice still passes its smoke test.
5. The release checklist in `06_TESTING_AND_RELEASE.md §7` is green.

## 9. Open owner decisions (3, not 30)

We deliberately ask the owner for only three things, because they
materially change implementation:

1. **Primary target.** University (Maya) or upper-secondary
   (16–18-year-old)? We default to university; confirm or override.
2. **Hosting.** Vercel + Fly.io (our default) or self-hosted on a
   single VPS (Hetzner) with Caddy + Postgres + Redis? Defaults to
   the first; the second saves ~$30/mo but adds a release-day burden.
3. **AI in v1.** Three "yes" options — (a) no AI in v1, (b) AI
   off-by-default with a single OpenAI-compatible provider, (c) AI
   with a second on-device "echo" provider for offline demos. We
   default to (b); confirm or override.

Everything else is decided in `09_DECISIONS_AND_ASSUMPTIONS.md`.
