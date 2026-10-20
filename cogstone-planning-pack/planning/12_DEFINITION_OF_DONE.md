# 12 — Definition of Done

> **Scope.** What it means for the project, and for a single P0
> feature, to be done. The same DoD applies to v1.0 and to v1.1.

## A. Project-level DoD (v1.0 ships only when all of these are true)

1. **All P0 FRs are green.** `01_PRD.md §5` FR-1 through FR-17 each
   have a passing test in `06 §2` (Given/When/Then).
2. **CI is green on the main branch.** All gates in `06 §5` pass
   on the latest commit.
3. **The smoke test is green on the production URL.**
   `scripts/smoke.mjs` runs after the release and all 6 steps pass.
4. **No release-blocking security risk is open.** The list in
   `05 §14` has zero open items.
5. **Authorization is provable.** Every (entity × action) has a
   passing test; cross-user attempts return 404.
6. **Backup is real.** The weekly restore drill succeeded in the
   last 7 days; the row counts match.
7. **The plan and the code agree.** The task index
   (`10_TASKS.json`) and the implementation match; no silent
   deviations from the locked decisions in `09`.
8. **Documentation is complete.** `README.md` (in the repo) links
   to all P0 docs; the runbooks in `docs/runbooks/` are
   reviewable; the OpenCode playbook (`08`) is accurate.
9. **The release is reversible.** A one-click rollback path
   exists for both Vercel and Fly; the runbook is reviewed.
10. **The product is honest.** The UI never claims a feature is
    working when it isn't. The capability registry shows a clear
    "unavailable" state for missing deps.

## B. Feature-level DoD (a single P0 feature is done only when all of these are true)

1. **The implementation matches the planning doc.** The FR ID and
   the task ID are in the PR title.
2. **The acceptance criteria in `07` are met.** Each is asserted
   by an automated test.
3. **Negative tests exist.** For every input, at least one bad
   input has a test that fails the route/handler/UI path
   correctly (400, 401, 403, 404, 409, 413, 415, 422, 429, 5xx
   as appropriate).
4. **Permission tests exist.** A test per (entity × action) for
   the owner; a test that asserts 404 for cross-user attempts.
5. **No secrets in the diff.** CI's `gitleaks` is green.
6. **No `any`, no `// @ts-ignore`, no `eslint-disable`** in the
   diff unless the PR description has a one-line justification.
7. **Bundle size budget respected.** The change does not push the
   main route past 250 kB gz.
8. **Accessibility is intact.** axe-core on the affected screen
   is 0 violations.
9. **Audit log row written for every mutating action.** Verified
   by the test.
10. **The change is documented.** A doc comment for every
    non-obvious decision; a one-line note in the PR for anything
    a future agent will be confused by.

## C. Release DoD (a release is "shipped" only when)

1. The project DoD is green.
2. The post-deploy smoke test is green.
3. The release notes are published.
4. The on-call rotation knows about the release.
5. The Sentry project's "alert" rules cover the new code paths.

## D. What is explicitly NOT a DoD

- A "feature works in my browser once" is not done. The test must
  pass in CI.
- A "we'll add tests later" PR is not mergeable.
- A "the AI feature is mostly working" is not done. Either it
  passes the contract test in `15 §B` or it is marked
  "unavailable" in the UI.
- A "the doc says so" without a test is not done. The doc and
  the test must agree.
- A "we'll fix the migration later" is not done. Forward-only
  migrations are non-negotiable in v1.

## E. Self-check before opening a PR

The implementer runs through this list before requesting review:

- [ ] The task ID and FR IDs are in the PR title.
- [ ] `pnpm format:check` is green.
- [ ] `pnpm lint` is green.
- [ ] `pnpm typecheck` is green.
- [ ] `pnpm test:unit` is green.
- [ ] `pnpm test:integration` is green.
- [ ] `pnpm test:contract` is green.
- [ ] If user-visible: `pnpm test:e2e` is green.
- [ ] If user-visible: `pnpm test:a11y` is green on the affected
      screens.
- [ ] `pnpm bundle:check` is green.
- [ ] `pnpm secret:scan` is green.
- [ ] `pnpm dep:audit` is green.
- [ ] The PR description lists the commands run and the actual
      output.
- [ ] `10_TASKS.json` is updated with the new status.

## F. Reviewer self-check

The reviewer runs through this list before approving:

- [ ] The acceptance criteria in `07` are met.
- [ ] The negative tests exist and pass.
- [ ] The permission tests exist and pass.
- [ ] The cross-user attempt returns 404, not 403.
- [ ] The audit log row is written.
- [ ] The change is documented.
- [ ] The lock-decision alignment in `_CONTEXT.md` is preserved.
- [ ] The plan (`10_TASKS.json`) is consistent.
