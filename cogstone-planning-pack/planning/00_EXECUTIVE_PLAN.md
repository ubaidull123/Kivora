# 00 — Executive Plan: Cogstone

> **Audience:** the product owner reading first, and every other planning
> document that needs to know what we're actually building and why.
> Length budget: ~6 minutes to read.

## 1. Product thesis

**Cogstone is a calm, single-purpose workspace for university and
upper-secondary students who are tired of "productivity tools" that turn
their coursework into a configuration project.**

It does four things well, and refuses to do a fifth:

1. **Holds** the few entities a student actually has: courses,
   assignments, notes, and a few files.
2. **Shows** the next deadline in under two seconds after opening the
   app, with no clicks.
3. **Generates** the real, downloadable file a student needs to hand in
   (DOCX report, PDF study guide, `.ipynb` notebook, PPTX slides, CSV
   data, ZIP of code) from a plain-language request.
4. **Stays out of the way** — no infinite sidebar, no nested databases,
   no perms matrix, no AI interruptions unless the student asks.

## 2. The six-day outcome

By the end of Day 6 (2026-10-26 UTC), a deployed Cogstone instance at
`https://cogstone.app` (placeholder) must let any new student:

- sign up with email + password in <60 s;
- create a course in <15 s;
- add an assignment with a due date in <10 s;
- write a note with autosave in <5 s after first keystroke;
- open the app and see the next 7 days of deadlines in <2 s;
- type *"make a DOCX report outline from this note"* and download a
  real, validated `.docx` file linked to that note;
- export or delete their entire account.

The app must be **useful without AI on** and **safe with AI on** (off by
default, opt-in, rate-limited, redacted, audited).

## 3. What is intentionally not in the first release

- Real-time collaboration / multiplayer cursors.
- Mobile native apps (responsive web only).
- Public third-party plugin install.
- Microsoft Teams, Moodle, Canvas, or Google Classroom adapters (only
  manual CSV/JSON import for v1).
- In-process execution of generated code or notebook cells.
- OCR for scanned PDFs.
- End-to-end encryption.
- Macro/Office add-in support.
- A free public API.

A short, honest rationale is in `01_PRD.md §Non-Goals`. The "too broad"
warning sign is if any one day's tasks list more than six P0 tasks.

## 4. Key decisions (locked in this plan)

See `_CONTEXT.md §4` for the table. The most consequential ones:

- **Modular monolith on Next.js 14 (App Router) + Postgres 16 + Prisma 5.**
- **Authentication via Lucia + Argon2id.** No third-party login in v1.
- **In-process capability modules** (typed interfaces in a `CapabilityRegistry`).
  No subprocess plugins in v1. No public plugin marketplace in v1.
- **Generated notebooks are validated, never executed.** The execution
  sandbox is v1.1. The contract is in `13_ARTIFACT_GENERATION.md §10`.
- **AI is optional, off by default**, with `noop` and `local-echo` providers
  that always work, and an OpenAI-compatible provider for production.

## 5. The agents inside the product

Cogstone ships with **three internal agents** in v1, all optional and
rate-limited. They are the only AI surfaces a student can use; there is
no general-purpose chatbot in v1.

| Agent | Purpose | Trigger | Output | Limits |
| --- | --- | --- | --- | --- |
| **Summarizer** | Compress a long note into a 3-bullet summary. | "Summarize" button on a note. | Stored on the note as a new field; shown inline. | 8k input tokens, 400 output tokens, 5/min/user. |
| **Breakdown** | Turn an assignment brief into 3–7 sub-tasks. | "Break it down" button on an assignment. | Sub-tasks inserted as checklist items. | 4k input, 600 output, 3/min/user. |
| **Creator** | Take a natural-language request and a target format, plan the artifact, and dispatch to a generator. | The "Create…" affordance on the home page and inside any note. | A real downloadable file plus an `Artifact` record. | 6k input, 2k output, 2/min/user, 20/day/user. |

All three go through one `AgentRouter` that:
- enforces per-user quotas and global rate limits,
- redacts obvious secrets (API keys, emails, long digits) before send,
- records a `AgentRun` row with prompt hash, model, tokens, duration,
  and outcome,
- fails closed: if the provider errors, the UI shows a calm "AI
  unavailable, try again" message and the rest of the app keeps
  working.

A future "deep agent" tier (a multi-step planner that can call
generators, search, and reason) is **not** in v1. Its design contract
is sketched in `09_DECISIONS_AND_ASSUMPTIONS.md §D-12` so we don't
accidentally paint ourselves into a corner.

## 6. Top five risks (full register in `11_RISK_REGISTER.md`)

1. **Scope creep on artifacts.** Adding a generator for every file
   type would blow the schedule. *Mitigation:* the format matrix in
   `13_ARTIFACT_GENERATION.md` is explicit; if it's not in the P0 set,
   it's not built.
2. **Generated DOCX/PPTX/XLSX are not real files.** The demo must
   download a file that opens in Word/Excel/Keynote. *Mitigation:*
   per-format structural validation tests; "fake completion" is
   explicitly forbidden by the OpenCode playbook.
3. **Auth and IDOR regression.** A single missed ownership check is a
   data-breach-class bug. *Mitigation:* every API handler has a
   permission test; cross-user access attempt is a release-blocker.
4. **AI prompts leaking private content.** *Mitigation:* default-off,
   redaction, opt-in toggle, audit log, per-user cost cap, and a
   dedicated `AIProvider` interface that can be swapped for a
   `NoopProvider` in any environment.
5. **Six days isn't enough.** *Mitigation:* a Day 1 vertical slice
   (sign-up → course → assignment → upcoming view) plus a 6-hour
   stabilization buffer on Day 6; daily "is this still P0?" review.

## 7. How to read this plan

- Read `_CONTEXT.md` first (5 min).
- Then `00_EXECUTIVE_PLAN.md` (this doc, 6 min).
- Then `01_PRD.md` for the requirements frame.
- Then jump to whatever you're implementing — every doc links back to
  its dependencies at the top.
- `07_SIX_DAY_EXECUTION_PLAN.md` is the day-by-day roadmap.
- `08_OPENCODE_PLAYBOOK.md` is the brief for the implementation agent.
- `10_TASKS.json` is the machine-readable task index.

## 8. Handoff anchor

The exact first OpenCode prompt, the first task ID, and the command that
proves the Day 1 slice works are in `README.md §Handoff`.
