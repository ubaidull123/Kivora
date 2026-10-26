# Phase 17 — Assignment Studio: one approval, the whole package

Phase 17 turns an approved work plan into the complete submission set — the
notebook, its executed evidence, the report, and a neutral ZIP package —
without asking for each file. Screenshots: `docs/screenshots/phase17-*.png`.

## The promise

Upload the assignment → extract the plan → approve once → **Produce package**.

Everything after that is evidence-driven:

- Each plan step declares its deliverable (`analysis.ipynb`, `report.docx`), so
  the approved plan is the approval scope.
- A Work run scoped to a step may create exactly the declared formats without a
  second approval. Anything outside the plan still stops for a person.
- A document step completes when the artifact engine validates the file.
- A notebook step completes only after the sandbox actually executed it and the
  evidence was recorded.
- The rubric is never marked met by the Agent; the reviewer gives the verdicts.
- The package is a ZIP with the files and a manifest — with no product name in
  any file, cell, figure, or metadata byte.

## What ships

### Plan deliverables

- Migration `0011_plan_deliverables` adds `deliverable_path` and
  `deliverable_format` to plan steps.
- The planner prompt asks for one deliverable per step, including paired
  documents (DOCX + PDF of the same content) when the assignment needs both.
- Plan, step, and proposal schemas carry the fields; the plan card shows a
  monospace deliverable chip on each step.

### Plan-scoped runs

- `POST /api/agent/conversations/{id}/messages` accepts `plan_step_id`.
- The runtime loads the step's plan, adds an `<approved_plan>` section to the
  Work system prompt, and pre-authorizes only the formats the plan declares.
- Covered approvals are consumed silently — no approval card flash; the run
  continues. Actions outside the plan still raise `approval_required`.
- The run result keeps `plan_step_id`, so an approval resume keeps the scope.

### Evidence-driven completion

- Document artifacts complete their step with
  `{ok, artifact_id, detail}` from the artifact engine.
- `ipynb` steps deliberately wait: the step completes only when an execution
  record from the browser sandbox arrives (`services/execution.py`).
- Steps without a deliverable are completed by the producer with the honest
  label "Completed by the Agent".
- Execution evidence carries the executed artifact's id, so packages include
  what actually ran, not only what was authored.

### The producer

- **Produce package** on the plan card orchestrates the approved plan: it marks
  each step in progress, opens one conversation, sends the step goal with
  `plan_step_id`, waits for the run to finish, runs notebook steps in the WASM
  sandbox, records the execution, and packages when every step is done.
- **Stop producing** cancels the active run and stops between steps.
- Retry-safe: done and skipped steps are skipped, so pressing Produce again
  resumes from the plan's recorded state. The backend stays the authority.

### The package

- `POST /api/plans/{id}/package` builds the ZIP from verified artifacts only.
- Contents: `README.md`, `manifest.json`, and one file per verified artifact
  with safe, unique names.
- Manifest: plan title and goal, assignment, timestamp, per-step status and
  verification, rubric verdicts, unresolved items, and per-file SHA-256, size,
  and validation state.
- 100 MB cap; the ZIP is stored as a normal artifact (download, audit, backup).

### Review gate

- A plan can be completed only when every step is `done` or `skipped` **and**
  every rubric criterion has a real verdict (`met`/`unmet`).
- `unverified` and `needs_review` block completion, so an untouched rubric can
  never look like a pass.

### No branding by construction

- PDF internals were renamed (`BodySans`, `Title`, `Heading`, …), so even the
  font names carry nothing.
- Regression tests scan raw bytes for the product name across Markdown, HTML,
  DOCX, PDF, PPTX, XLSX, notebooks, ZIP packages, and manifests.

### Assignment context

- Files created in a conversation attached to an assignment are stamped with
  that assignment, so the workspace (and the producer) can find them by
  assignment instead of guessing.

## Tests

- `tests/test_plan_runs.py` — a declared deliverable is pre-approved and
  records `artifact_id` evidence; an undeclared format still asks; a run
  without a plan scope still asks; artifacts inherit the assignment context.
- `tests/test_package.py` — package contents, manifest, hashes, unmatched
  rubric surfacing, no-verified-files error, unknown plan, and a raw-byte
  no-branding scan.
- `tests/test_report_rendering.py` — full-byte scans for every format.
- `tests/test_plans.py` — the completion gate blocks open steps and unresolved
  criteria, then completes after review.
- `tests/e2e/test_phase17.py` — upload an assignment, extract, approve once,
  press Produce package, then assert: all steps done, the ZIP downloads, the
  manifest lists DOCX and notebook, the executed MAE matches the report text
  and table, no product bytes, progress survives reload, and the plan completes
  after review.
- `tests/e2e/test_phase15.py` — the manual slice, updated for the review gate.
- `tests/e2e/test_a11y.py` — the plan card (with Produce package) has no WCAG AA
  violations in light or dark.

## Limits and decisions

- **The producer runs in the browser.** The sandbox is browser-side by design
  (B-086/B-087), so closing the tab stops the run. Reload and press Produce
  again; finished steps are skipped. Server-side continuation is B-099.
- **Steps run sequentially**, one Agent run per step; dependencies are honored
  by position and checked before each step.
- **Notebooks are standard library only** until the science runtime pack
  (B-100) lands; assignments that need NumPy/pandas are out of scope today.
- **The Agent does not score the rubric.** Verdicts are a human decision; a
  dedicated review screen remains B-096.
- **Packages contain verified plan artifacts only** — not every file in the
  workspace. Repackaging creates a new artifact; lineage is B-101.
- The package timestamp is provenance, not branding: it names no product and
  is required for auditability.

## QA pass — critical defects fixed

An adversarial pass over plans, evidence, packaging, and the producer found
these defects. Each is pinned by a regression test in
`tests/test_phase17_qa.py` or `tests/e2e/test_phase17.py`.

- **Done without passing evidence.** A step could be marked `done` with
  `verification.ok = false`. `done` now requires `ok: true`.
- **Failed attempts shipped.** A failed step's earlier draft was packaged. The
  package now includes files only from `done` steps.
- **Branding in generated files.** The Agent could write the product name into
  a file, and the direct-content path fell back to the title "Kivora document".
  Model-originated plans are scanned before anything is written; the fallback
  title is now "Untitled document".
- **Planner casing stalled runs.** A planner value such as `DOCX` (or `.docx`,
  or an unknown format) silently disabled auto-approval and step completion.
  Formats are normalized to lowercase ids, a missing format is inferred from
  the extension, and unsupported formats are rejected (dropped for planner
  output so one bad step cannot fail the whole plan).
- **Silent step failure.** A run that ended without its file left the step
  `in progress` with no reason. The step is now marked `failed` with the
  reason, the producer stops there, and Produce retries from that step.
- **Duplicate runs after approval.** Pressing Produce again after approving a
  held action started a second run for the same step, duplicating the file.
  The producer now checks the step's latest run first: awaiting approval stops
  with a message, a running run is awaited, a finished run is checked for its
  evidence without rerunning.
- **Corrupted package on extraction.** The ZIP could contain two `README.md`
  entries, and names differing only by case (`Report.docx` / `report.docx`)
  collided on macOS and Windows. Names are unique case-insensitively, and the
  generated `README.md` and `manifest.json` are reserved.

Lower-severity fixes made in the same pass: the manifest `created_at` is the
package build time (it was the plan's last edit), and an edit to step
dependencies cannot create a cycle.

## Found and deliberately left open

- A provider rate-limit error currently counts as a failed attempt, so
  repeated limits can exhaust a step's retries. Tracked as a backlog item.
- `kivora-export` and `kivora-backup` identifiers remain in exported files.
  They are data-format identifiers that the import validator depends on, so
  changing them is a contract decision, not a branding fix.
- The package card lives in page state, so a reload hides it. The package
  itself persists as an artifact.
