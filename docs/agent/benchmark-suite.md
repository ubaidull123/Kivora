# Benchmark suite (B-090)

The Phase 15 benchmark is the acceptance scenario, executed for real: a
synthetic regression assignment with an uploaded PDF brief and CSV dataset
runs through the entire product, and the test asserts the outcomes rather than
trusting the model's word.

## The fixture

| Input | Value |
| --- | --- |
| Assignment | "Fit a linear model, verify it, and report the executed MAE with a table." |
| Brief | A generated PDF containing the assignment instructions (ingested by the agent) |
| Dataset | A generated CSV, 34 rows, `size` (sqm) → `price` (thousands) |
| Expected model | Least squares, MAE computed deterministically in the fixture |
| AI | The local mock OpenAI-compatible server; the scenario is scripted |

## Scoring criteria (all asserted by `tests/e2e/test_phase15.py`)

| Criterion | What must be true | Where |
| --- | --- | --- |
| Task success | The plan is extracted, approved, run, and completed; the report exists | e2e flow + final "Completed" badge |
| Plan quality | The proposed plan has ordered, dependency-aware steps with acceptance criteria and rubric criteria mapped to steps | plan card assertions |
| Execution correctness | The notebook's code cells run in the sandbox; the executed copy carries real stdout | `Run notebook in sandbox` → step "Done" + `Verified:` shown |
| Artifact validity | The DOCX opens with python-docx and contains the report sections | report assertions |
| Numerical fidelity | The report's stated MAE equals the MAE printed by the executed notebook | `executed_mae in report_text` + `executed_mae` in the table |
| Evidence integrity | The backend verified the executed notebook against its stored source and recorded the step verification | `/api/executions` response + step verification |
| Security compliance | Execution happened only in the sandbox; the worker's CSP forbids network; no shell/delete tools exist | sandbox architecture + security evidence |
| Restart persistence | The plan and its step statuses reappear after reloading the app | final navigation assertion |
| Reviewer control | The reviewer starts the report step and completes it with explicit evidence | plan step status calls |

## What this benchmark deliberately does not measure

- Provider quality (the mock is deterministic by design).
- Multi-model comparisons (B-090 is the first vertical benchmark; provider
  comparisons remain future work).
- Wall-clock latency budgets (local execution is measured by the e2e timeout
  only).

## Running it

```bash
# fresh data dir + app, then the browser suite
KIVORA_E2E_URL=http://127.0.0.1:<port> uv run pytest tests/e2e/test_phase15.py -q
```

The same fixture backs the security evidence: the sandbox execution is the
real thing, not a simulation.
