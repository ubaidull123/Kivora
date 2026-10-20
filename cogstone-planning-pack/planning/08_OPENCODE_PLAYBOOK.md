# 08 — OpenCode Implementation Playbook

> **Audience.** The second AI coding agent (or human pair) that picks
> this up. Read this once before starting the first task. Keep it
> open while you work.

## 0. Source of truth

- **What** to build: `01_PRD.md §5` (FRs) and `12_DEFINITION_OF_DONE.md`.
- **How** to build it: `03_ARCHITECTURE.md` and `04_DATA_MODEL_AND_API.md`.
- **When** to build it: `07_SIX_DAY_EXECUTION_PLAN.md` (this is the schedule).
- **What counts as done:** `12_DEFINITION_OF_DONE.md`.
- **What could block us:** `11_RISK_REGISTER.md`.
- **What we deliberately deferred:** `09_DECISIONS_AND_ASSUMPTIONS.md §C`.

## 1. The five rules

1. **One task at a time.** A task is one numbered entry in
   `07_SIX_DAY_EXECUTION_PLAN.md`. If a task is too big, split it
   in the plan first; do not start a "build the backend" prompt.
2. **The smallest coherent change.** Solve the task's acceptance
   criteria, no more. No drive-by refactors, no "while I'm here…".
3. **Tests with every behavior change.** Unit + integration + (if
   user-visible) Playwright. If a test doesn't exist for the
   behavior you're changing, write it first or in the same PR.
4. **Run the prescribed checks and report the actual output.** No
   "tests pass" without the command and the result.
5. **Never disable or weaken a test to make the build green.** Find
   the underlying bug, fix it, re-run.

## 2. The first task

- Read this file in full.
- Read `_CONTEXT.md` (5 min).
- Read `00_EXECUTIVE_PLAN.md` (5 min).
- Read `01_PRD.md` (10 min).
- Read `03_ARCHITECTURE.md` (15 min).
- Read `07_SIX_DAY_EXECUTION_PLAN.md` and find **T-01** (the first
  task in Day 1).
- Implement T-01 to its acceptance criteria. Run `pnpm dev`. Confirm
  the dev server boots and `curl http://localhost:3000/api/health`
  returns `{ status: "ok" }` (or the T-35 mock).
- Move to T-02.

## 3. The task loop

```
1. Open the task in 07_SIX_DAY_EXECUTION_PLAN.md.
2. Read the related sections of the planning pack (the task
   references the canonical doc).
3. Inspect the current state of the repo. Do not overwrite
   existing work.
4. Make the smallest change that satisfies the acceptance
   criteria.
5. Add or update tests.
6. Run the quality gates (see 06 §5).
7. Update the task index (10_TASKS.json) with the new status.
8. Commit on a branch named `cogstone/T-NN-short-name`.
9. Open a PR. The PR description must list: the FR(s) it covers,
   the test commands run, and the actual command output.
10. Wait for CI. Fix anything red.
11. Merge when green.
```

## 4. Conventions

- TypeScript everywhere. No JavaScript files.
- pnpm. No yarn or npm.
- Tailwind for styling. No CSS-in-JS libraries.
- Server-only code lives under `src/server/**` and is never imported
  from `app/**` UI components.
- All mutating routes check ownership before doing anything else.
- All error responses use a stable error code (`weak_password`,
  `validation_failed`, `not_found`, `rate_limited`, etc.).
- All IDs that go on the wire are ULIDs.

## 5. Reusable prompt templates

### Start a task

```
You are working in the Cogstone repository. The canonical
implementation plan is in /workspace/planning/. Read
07_SIX_DAY_EXECUTION_PLAN.md and pick up **T-NN — <title>**.

Read first:
- /workspace/planning/_CONTEXT.md
- /workspace/planning/00_EXECUTIVE_PLAN.md
- /workspace/planning/01_PRD.md (for the FR you are implementing)
- /workspace/planning/03_ARCHITECTURE.md (for the module map)
- /workspace/planning/04_DATA_MODEL_AND_API.md (for the schema and
  endpoints)
- The artifact doc (`13_ARTIFACT_GENERATION.md`) if your task is an
  adapter.
- The plugin doc (`14_PLUGIN_AND_CAPABILITY_SYSTEM.md`) if your task
  is a capability.

Implement the task to the acceptance criteria listed in
07_SIX_DAY_EXECUTION_PLAN.md. Use the smallest coherent change.
Add or update tests. Run the quality gates listed in
06_TESTING_AND_RELEASE.md §5. Report the actual command output.

When done, update 10_TASKS.json with status "done" and a one-line
note of what shipped. Then exit.
```

### Review an implementation

```
You are reviewing a change in the Cogstone repository. The change
claims to implement T-NN from 07_SIX_DAY_EXECUTION_PLAN.md.

Verify independently:
- The acceptance criteria are met (run the listed tests).
- The change does not introduce a tenant isolation bug. Run the
  permission tests; try a cross-user access manually if the task
  is a handler.
- The change does not introduce a secret leak. Grep the diff for
  `process.env.*`, `api[-_]?key`, `password`.
- The change does not break the bundle size budget.
- The change is documented (inline comment for non-obvious choices).

Report PASS or FAIL with line-numbered evidence.
```

### Debug a failing test

```
A test in the Cogstone repository is failing. The test is
<path>:<line>. The failure message is:
<paste verbatim>

Do not weaken the test. Investigate:
1. What is the test asserting?
2. What is the code actually doing?
3. Is the bug in the code, the test, or the fixture?

If the bug is in the code, fix the code. If the test fixture is
out of date, regenerate it. If the test is asserting the wrong
contract, open an issue, do not silently change the assertion.
```

### Conduct a security review

```
You are doing a security review of a change in the Cogstone
repository. Use the checklist in
/workspace/planning/05_SECURITY_PRIVACY_ACCESSIBILITY.md as the
bar.

For each item in the threat model's top 10 (05 §1.3), answer:
- Does this change affect this risk? Yes / No / N/A.
- If yes, what is the mitigation? Cite a line in the diff.
- Is there a test that proves the mitigation? Yes / No.
- If no, write one.

Report a 10-row table. Fail if any "yes" row has a "no" test.
```

### Complete a milestone handoff

```
End of Day N for the Cogstone build. Produce a one-page handoff:

1. Files changed (paths only).
2. Tests added or modified (paths only).
3. The exact commands you ran and their actual output.
4. Known failures, with the smallest workaround and the decision
   needed.
5. The next task ID and a one-sentence description.

If anything is blocking, include the evidence and the smallest
useful workaround. Do not silently move on.
```

## 6. Hard rules

- **No fake completion.** A test only counts as passing if you ran
  it and the output said so.
- **No commit of secrets.** `.env` is gitignored; `.env.example`
  has placeholders only.
- **No destructive DB operations without an explicit human "go".**
- **No claims of features not in this plan.** If the product owner
  asks for a feature outside scope, surface the cost and the
  schedule impact before starting.
- **No silent conflict resolution.** If two branches touched the
  same file, re-run the full test suite after the merge.

## 7. When to stop and ask

- The task is blocked by an external service (Vercel, Fly, Sentry,
  OpenAI).
- The locked decision in `_CONTEXT.md` looks wrong for the
  problem.
- The acceptance criteria in `07` are unreachable without a
  design change.
- A security check in `05` cannot be satisfied without violating
  a UX constraint.

When in doubt, produce a 1-paragraph "evidence + smallest
workaround + decision needed" note in the PR and continue with
the next independent task.

## 8. Artifact and plugin rules (additional)

1. One folder per format adapter, behind a typed `Capability`
   contract. No "generate anything" function.
2. Every P0 adapter has fixture-based tests that assert the
   generated file's structure (not "the file opens").
3. The user-visible filename is never used in the storage key.
4. The download route verifies ownership and streams from the
   `BlobStore`. No path concatenation.
5. Generated source code, notebook cells, and plugin-supplied
   scripts are **never executed** in v1.
6. The capability registry shows a clear "unavailable" state when
   a dependency is missing; the UI never claims a feature is
   working when it isn't.
7. Each `CapabilityRun` has a job ID, a lifecycle status, a
   bounded runtime, and a structured result. No leaking of private
   document contents into logs.
8. For plugins: test permission denial, revocation, disabled
   state, timeout, malformed output, dependency failure, and
   attempts to access another user's records.
9. User files survive retries, failures, updates, and plugin
   removal. Destructive cleanup needs explicit ownership.
