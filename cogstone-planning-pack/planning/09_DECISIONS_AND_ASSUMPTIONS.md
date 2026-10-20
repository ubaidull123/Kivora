# 09 — Decisions, Assumptions, and Validation

> Every locked decision in the plan lives here too, so this file is
> self-contained. New decisions go at the top of the table.

## A. Decision log (locked unless re-decided in writing here)

| ID | Date | Decision | Choice | Rationale | Alternatives rejected | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| D-01 | 2026-10-20 | Product name | **Cogstone** | Calm, ownable, distinct from Notion/ClickUp. | "Docket", "Studly" (sound flippant), "Hearth" (overused). | Mavis (proposed), owner confirms. |
| D-02 | 2026-10-20 | Primary persona | **Maya (first-year undergraduate)** | Largest segment; most acute pain; fewest prior tools. | Returning adult (P-B) — too small a segment to design around. | Owner. |
| D-03 | 2026-10-20 | Organizing concept | **Course** (top-level) → Assignment / Note (children) | Matches mental model; one extra layer is the max a student will tolerate. | "Project" (too vague), "Inbox" (loses structure), "Semester" (too coarse). | Mavis (proposed), owner confirms. |
| D-04 | 2026-10-20 | Architecture | **Modular monolith, Next.js 14 + Postgres 16** | Single deploy, single repo, no service sprawl. | Microservices (overkill for 6 days), Edge functions (no good fit for auth + DB). | Mavis. |
| D-05 | 2026-10-20 | Auth | **Lucia + Argon2id, HttpOnly cookies, 12+ char passwords** | TypeScript-native, no vendor lock-in, no JWT pitfalls. | NextAuth (heavier than needed), Clerk (vendor lock-in, paid). | Mavis. |
| D-06 | 2026-10-20 | File storage | **Local FS in dev, S3-compatible in prod, behind `BlobStore` interface** | Vendor-portable; trivial to test; cheap. | Vercel Blob (vendor lock-in), DB-stored blobs (bad for size). | Mavis. |
| D-07 | 2026-10-20 | Search | **Postgres `tsvector` + GIN + `pg_trgm`** | No extra service; meets scale target. | Meilisearch (extra service), Algolia (paid, vendor). | Mavis. |
| D-08 | 2026-10-20 | Background work | **BullMQ + Redis** | Standard, well-typed, low ops. | Inngest (vendor), pg-boss (acceptable backup if Redis fails). | Mavis. |
| D-09 | 2026-10-20 | AI provider | **OpenAI-compatible interface with `noop`, `local-echo`, `openai-compat` adapters** | Default to noop; swap by env. | Hard-coded OpenAI (vendor lock-in, can't disable cleanly). | Mavis. |
| D-10 | 2026-10-20 | Plugin model (v1) | **In-process TypeScript modules in a `CapabilityRegistry`** | Typed, fast, no remote trust. | Subprocess plugins (v1.1), public marketplace (later). | Mavis. |
| D-11 | 2026-10-20 | Generated notebook execution | **Generate + validate only in v1; never run** | Safe; testable; v1.1 sandbox is documented. | Docker-in-Docker (too heavy for 6 days), Firecracker (too heavy). | Mavis. |
| D-12 | 2026-10-20 | Future "deep agent" tier | **Designed-but-not-built in v1**; contract in `_CONTEXT.md §5` and `13 §12` | Avoids painting ourselves into a corner. | Build the full planner now (overcommit). | Mavis. |
| D-13 | 2026-10-20 | Shared / collaborative workspaces | **Out of scope v1** | Auth/permissions for groups is a v1.1+ problem. | Build group auth now (overcommit). | Mavis. |
| D-14 | 2026-10-20 | Hosting | **Vercel (web) + Fly.io (Postgres+Redis+worker) as default** | Lowest deploy friction. | Single Hetzner VPS (cheaper but more release-day burden). | Owner. |
| D-15 | 2026-10-20 | Mobile | **Responsive web only** | No time for two apps. | PWA-only (v1.1). | Mavis. |
| D-16 | 2026-10-20 | Format set (P0) | **MD, HTML, PDF, DOCX, PPTX, XLSX, CSV, JSON, `.ipynb`, `.py`, `.js`, `.ts`, `.sql`, `.zip`, Mermaid SVG, static SVG** (TSV, NDJSON, `.sh` = Later) | See `13 §3` for the matrix and rationale. | "Every format" (overcommit). | Mavis. |
| D-17 | 2026-10-20 | Tag system | **None in v1; courses already give structure** | Avoids yet another concept. | Hashtags (later, opt-in). | Mavis. |

## B. Assumptions (with confidence and how to validate)

| ID | Assumption | Confidence | Risk if wrong | Cheap validation |
| --- | --- | --- | --- | --- |
| A-01 | The target student has a personal email and a laptop or phone with a current browser. | High | Product is unusable for them anyway. | We can't validate this; if false, the persona is wrong. |
| A-02 | A modular monolith on Next.js 14 is enough to hit NFR-1, NFR-2, NFR-8 for the expected load (≤ 1k DAU). | High | We need a separate API. | Day 1 vertical slice + a 5-min k6 run on Day 4. |
| A-03 | Lucia Auth supports Argon2id and CSRF protection out of the box in 2026. | High | We swap to `next-auth` (still shippable). | Day 1 spike: scaffold auth and a password reset. |
| A-04 | `docx`, `pptxgenjs`, `exceljs`, `pdfkit`/`puppeteer-core` are production-mature and maintained. | Medium | A generator ships broken; we use a substitute or stage. | Day 2 spike: each format gets a "hello-world" generation + structural check. |
| A-05 | Prisma 5 + Postgres 16 on Fly.io is cheap and reliable. | Medium | Cost or downtime blows the budget. | Day 1 deploy a "hello" DB; run `pg_dump`/`pg_restore` once. |
| A-06 | Vercel's free/Pro tier is enough for v1 traffic. | Medium | We hit the 10s timeout on AI routes. | Day 4: load-test the home + Create page. |
| A-07 | OpenAI-compatible providers (OpenAI, Together, Groq) accept a single system prompt + a tool-call-style JSON plan. | Medium | Creator agent has to re-plan; we add a 2-day buffer. | Day 2 spike: a real Creator run end-to-end. |
| A-08 | Mermaid `mmdc` CLI is installable on the worker image. | Medium | We fall back to a hand-rolled SVG builder for v1. | Day 2 spike: install + render one diagram. |
| A-09 | Sentry free tier covers v1 error volume. | High | We self-host GlitchTip (acceptable). | Day 5: verify the project exists, key installed. |
| A-10 | A student will tolerate one "AI is processing…" spinner for ≤ 12 s. | Low | UI must show progress, not just a spinner. | Day 5: a 3-user hallway test. |
| A-11 | Search relevance with `tsvector` is "good enough" for ≤ 10k rows per user. | High | We add Meilisearch in v1.1. | Day 3: seed 5k rows and check recall on a hand-built query set. |
| A-12 | File uploads ≤ 10 MB are sufficient for v1. | Medium | We add a second file slot (P1). | Ask 3 students. |
| A-13 | DOCX (not ODT) is the most-asked-for student format. | High | We deprioritize DOCX and ship ODT instead. | Day 2 spike + a one-question owner poll. |
| A-14 | Generated `.ipynb` files are valid even without execution. | High | The "validate" spec in `13 §10` is wrong. | Day 2: `jupyter nbformat.validate()` on every generated notebook. |

## C. Open owner decisions (mirrored from `01 §9`)

1. **Persona narrow.** University (default) or upper-secondary?
2. **Hosting.** Vercel + Fly.io (default) or self-hosted on Hetzner?
3. **AI in v1.** (a) none, (b) off-by-default with OpenAI-compatible
   provider (default), (c) plus a local "echo" provider for offline demos.

## D. How to update this file

- New decisions go at the top of section A with a new `D-NN` ID.
- New assumptions go at the top of section B with a new `A-NN` ID.
- Every change to a *downstream* doc (anything else in `planning/`)
  caused by a decision or assumption change must be cross-noted in
  `11_RISK_REGISTER.md` if it affects schedule or scope.
