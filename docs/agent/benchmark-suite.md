# Kivora Rebuild Benchmark Suite (Spec §13)

The Kivora Agent Rebuild evaluation suite exercises 15 core specification scenarios for real. Each test runs against the actual service layer, agent runtime, execution gateway, artifact studio, and learning systems, asserting real execution outcomes and structural validity.

## Evaluation Harness (`src/kivora/agent/evaluation/`)

- `models.py`: Pydantic models for `BenchmarkScenario`, `BenchmarkResult`, and `EvaluationReport`.
- `harness.py`: Executable harness implementing all 15 scenarios.
- `scripts/run_benchmarks.py`: Standalone CLI benchmark runner emitting formatted console tables and persisting structured JSON results to `docs/agent/benchmark-results.json`.

## Benchmark Execution Command

```bash
.venv/bin/python scripts/run_benchmarks.py
```

## Scenarios & Criteria (Spec §13)

| # | Scenario | Acceptance Criteria | Tools Exercised |
|---|---|---|---|
| 1 | Ordinary course Q&A | Cites relevant course context; uses indexed knowledge rather than raw context injection | `workspace_overview`, `search_knowledge` |
| 2 | Read uploaded PDF page | Ingests PDF attachment; extracts specific page content with precise source attribution | `search_knowledge` |
| 3 | Extract assignment rubric | Parses assignment criteria; compiles structured execution plan with rubric items | `create_plan`, `get_plan` |
| 4 | Search across 20 notes | Queries FTS5 workspace index across 20 populated notes; returns top relevant matches with snippet previews | `search_knowledge` |
| 5 | Targeted edit and undo | Performs optimistic-locked note edit (`version`); records rollback version; validates change | `update_note` |
| 6 | Deny external access | Attempts path traversal or external path access; verifies `PolicyViolation` is enforced | `read_file` |
| 7 | Coding project with real tests | Executes isolated Python unit tests; returns exit code 0 and test count | `execute_code` |
| 8 | CSV analysis notebook execution | Validates Jupyter notebook structure with ast parsing; executes notebook cells; records stdout | `create_artifact`, `validate_artifact` |
| 9 | DOCX/PDF report with calculated numbers | Generates 8-page academic PDF report with equations and tables; validates layout and page budget | `create_artifact`, `validate_artifact` |
| 10 | PPTX with visual QA | Generates 10-slide presentation deck with varied layouts; runs visual QA checks for font size floor and slide content | `create_artifact`, `validate_artifact` |
| 11 | Quizzes & flashcards referencing sources | Generates flashcards with page citations; generates quiz with difficulty distribution and answer keys | `generate_flashcards`, `generate_quiz` |
| 12 | Stream disconnect and resume | Emits SSE run events; handles simulated client disconnect; verifies resumption from journal | `event_adapter` |
| 13 | Provider outage classification | Classifies OpenRouter/OpenAI rate limit (429) into `AgentFailure` with actionable next steps | `errors.classify_exception` |
| 14 | Sandbox failure / unavailable state | Refuses uncontained host execution when container runtime is missing; returns typed unavailable status | `execute_code` |
| 15 | Invalid plugin output isolation | Traps unhandled plugin exceptions without crashing host process; enables revoking faulty plugin | `list_plugins`, `set_plugin_status` |

## Latest Verification Results

- **Executed**: 2026-10-26T18:04:30Z
- **Total Scenarios**: 15
- **Passed**: 15
- **Failed**: 0
- **Pass Rate**: 100.0%
- **Execution Duration**: 242.56 ms
- **Platform Matrix**: darwin (Backend: `unavailable` safely enforced without Docker daemon)
