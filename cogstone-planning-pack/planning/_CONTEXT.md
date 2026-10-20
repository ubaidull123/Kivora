# Shared Context — Anchor Decisions for the Planning Pack

> **Read this first.** Every other document in `planning/` must align with the
> decisions locked in below. If a specialist agent needs to make a new
> decision, it should record it in `09_DECISIONS_AND_ASSUMPTIONS.md`
> (the change log there) instead of silently diverging from this file.

---

## 1. Project identity

- **Codename:** **Cogstone** — a student-first workspace.
- **Tagline:** *One quiet place for everything a student is carrying.*
- **Promise (one sentence):** A student signs up, types the name of their
  course, adds an assignment with a due date, writes a note, and gets back to
  their day — without learning a "system."

## 2. Mission summary

A simple, student-first alternative to Notion that can be built in a six-day
vibe-coding sprint. The product must help students organize their academic
life without the complexity of a general-purpose workspace. The product must
*also* be able to **produce real downloadable files** (DOCX, PDF, PPTX, XLSX,
`.ipynb`, code, CSV, diagrams) — not just store notes.

## 3. P0 scope (six-day release)

Must work end-to-end on Day 6, with security, isolation, and backup in place.

| Capability | P0 status |
| --- | --- |
| Email + password auth (Argon2id) | **P0** |
| Courses (organizing concept) | **P0** |
| Assignments with due date, status, priority, checklist | **P0** |
| Notes (Markdown editor, autosave) | **P0** |
| Attachments (one file per note, ≤ 10 MB) | **P0** |
| Upcoming-deadlines view (calendar + list) | **P0** |
| Search across notes/assignments | **P0** |
| Home dashboard (today + next 7 days + recent) | **P0** |
| Import/export (JSON + ZIP; CSV for assignments) | **P0** |
| Account export, account deletion | **P0** |
| Single "Create…" prompt → file generation (P0 formats: MD, HTML, PDF, DOCX, PPTX, XLSX, CSV, JSON, `.ipynb`, `.py`, `.js`, `.ts`, `.sql`, `.zip`, Mermaid SVG, static SVG) | **P0** |
| First-party "plugins" as in-process capability modules (PDF, DOCX, PPTX, XLSX, Notebook, Mermaid, ZIP, AI summary) | **P0** (internal extension only) |
| Optional AI: summarize note, break assignment into steps | **P0** (off by default) |
| Audit log, backup, restore, health check | **P0** |

**Explicitly NOT P0:** real-time multiplayer, mobile apps, public plugin
marketplace, third-party plugin install, automated LMS/Teams import, OCR of
scanned PDFs, in-process code execution, Macros/Office add-ins, end-to-end
encryption.

## 4. Locked architectural decisions

These decisions are the spine. Changing one of them invalidates many tasks
downstream. If you need to change one, record it in
`09_DECISIONS_AND_ASSUMPTIONS.md` with the trigger and the replacement.

| Decision | Choice | Why |
| --- | --- | --- |
| Architecture | **Modular monolith** | Six-day budget; one process, one deploy. |
| Frontend | **Next.js 14 App Router + TypeScript + Tailwind** | Single repo, file-based routing, fast to ship, good DX. |
| Backend | **Next.js Route Handlers + Server Actions** | Same repo, same types, no separate service to deploy. |
| DB | **PostgreSQL 16** via **Prisma 5** | Strong typing, migrations, well-trodden. |
| Auth | **Lucia Auth** with Argon2id + HttpOnly cookies | TypeScript-native, no vendor lock-in, no JWT pitfalls. |
| File storage | **Local FS in dev, S3-compatible object store in prod** behind a `BlobStore` interface | Avoids vendor lock-in; easy to swap. |
| Background work | **BullMQ + Redis** for generation jobs | Only Redis dependency; same instance can run workers. |
| Search | **Postgres `tsvector` + GIN index** for v1 | No extra service; trigram fallback for fuzzy. |
| AI | **OpenAI-compatible provider interface** with `noop` and `local-echo` adapters | Provider swap is config; default to off. |
| Notebook execution | **Deferred** — generate and validate only; never run | Safe; ship execution in v1.1. |
| Plugin mechanism (v1) | **In-process TypeScript modules** registered in a `CapabilityRegistry`; subprocess adapters deferred to v1.1 | Simple, fast, typed, no remote plugin trust. |
| Hosting | **Vercel** for web; **Fly.io** for Postgres + Redis + worker | Vercel is the lowest-friction Next.js host; Fly.io gives us a single region with persistent volumes. |
| Observability | **Pino** structured logs + **Sentry** error reporting | Free tier covers v1. |
| Testing | **Vitest** + **Playwright** | Vitest for unit/integration; Playwright for E2E. |

## 5. Naming and style

- **Product name in copy:** "Cogstone" (capital C).
- **Variable / file names:** `cogstone_*` for internal modules
  (e.g. `cogstone_capability`, `cogstone_artifact`).
- **Database:** snake_case tables, camelCase columns in Prisma.
- **API routes:** kebab-case, plural nouns (`/api/courses`,
  `/api/artifacts`).
- **Time:** always UTC in DB; render in the user's IANA timezone on the
  client. Capture timezone once on user creation.
- **IDs:** ULIDs for application entities; UUIDv7 acceptable too. Never
  expose a sequential integer.
- **Money:** none in v1.
- **Tone in UI:** calm, second-person, no exclamation marks, no emoji in
  core copy.

## 6. File map (what lives where)

```
/workspace/planning/
├── _CONTEXT.md                              ← this file (shared anchor)
├── 00_EXECUTIVE_PLAN.md                     ← thesis, scope, top risks
├── 01_PRD.md                                ← goals, non-goals, JTBD, FR/NFR
├── 02_USER_JOURNEYS_AND_UX.md               ← flows, IA, screens, wireframes
├── 03_ARCHITECTURE.md                       ← stack, modules, repo, diagrams
├── 04_DATA_MODEL_AND_API.md                 ← ER, schema, REST contract
├── 05_SECURITY_PRIVACY_ACCESSIBILITY.md     ← threat model, a11y, privacy
├── 06_TESTING_AND_RELEASE.md                ← pyramid, CI, deploy, rollback
├── 07_SIX_DAY_EXECUTION_PLAN.md             ← day-by-day milestones
├── 08_OPENCODE_PLAYBOOK.md                  ← second-agent instructions
├── 09_DECISIONS_AND_ASSUMPTIONS.md          ← log of decisions + assumptions
├── 10_TASKS.json                            ← machine-readable task index
├── 11_RISK_REGISTER.md                      ← top risks + contingencies
├── 12_DEFINITION_OF_DONE.md                 ← project-wide DoD
├── 13_ARTIFACT_GENERATION.md                ← format matrix + adapter design
├── 14_PLUGIN_AND_CAPABILITY_SYSTEM.md       ← plugin taxonomy + contract
├── 15_GENERATION_AND_PLUGIN_TEST_MATRIX.md  ← tests per format/plugin
└── README.md                                ← reading order + handoff
```

## 7. Cross-reference map (each doc links *to* these)

- 02 depends on → 01 (personas), 03 (routes referenced)
- 03 depends on → 09 (locked decisions), 13 (artifact modules), 14 (plugin modules)
- 04 depends on → 03 (auth/middleware), 13 (Artifact entity), 14 (Capability entity)
- 05 depends on → 04 (authz surface), 03 (deployment topology)
- 06 depends on → 04 (API surface), 13 + 14 (adapter tests)
- 07 depends on → 06 (test gates), 04 (schema tasks), 13 + 14 (format tasks)
- 08 depends on → 07 (task IDs), 09 (conventions)
- 13 depends on → 03 (worker placement), 09 (no-exec policy)
- 14 depends on → 03 (registry placement), 05 (permission model)
- 15 depends on → 13, 14
- 10 depends on → 07, 13, 14
- 11 depends on → 09, 05, 06
- 12 depends on → 06
- README depends on → all of the above

## 8. How specialists should behave

- **Read `_CONTEXT.md` first.** Do not re-derive decisions already locked.
- **If you must deviate:** open a new entry in
  `09_DECISIONS_AND_ASSUMPTIONS.md` *first*, then write the rest of the doc
  to match the deviation. Note the deviation at the top of the doc that
  uses it.
- **Do not duplicate content.** Link to the canonical doc instead.
- **Cite sources.** Any external claim (vendor doc, pricing, capability)
  must carry a URL + date checked.
- **Mark assumptions clearly.** Use the form: `**Assumption (confidence:
  medium):** …` and a one-line validation method.

## 9. Six-day calendar anchor

Today (the plan is written on): **2026-10-20** (UTC).
The 6-day window ends: **2026-10-26** (UTC).
Day 0 = plan day. Day 1 starts when OpenCode begins implementation.
Stabilization buffer = last 6 hours of Day 6.
