# Requirements → Evidence Ledger (Gates 0 – 7 Rebuild)

Maps the requirements from `cogstone-planning-pack/KIVORA_AGENT_REBUILD_MASTER_SPEC.md` and `KIVORA_AGENT_REQUIREMENTS_CHECKLIST.md` to implemented code, database migrations, and verified tests.

## Gate Completion Summary

| Gate | Focus | Status | Tests | Evidence |
|---|---|---|---|---|
| **Gate 0** | Baseline stabilization & failure triage | **PASS** | 11 passed | `tests/test_agent_errors.py`; classified OpenRouter 429 rate limit, exponential backoff, diagnostics logging |
| **Gate 1** | Durable conversations & streaming interface | **PASS** | 17 passed | `tests/test_agent_gate1.py`; migration `0012`, SSE `RunEventAdapter`, tool receipts, idempotency keys, dynamic responsive UI |
| **Gate 2** | Filesystem scoping & workspace knowledge index | **PASS** | 10 passed | `tests/test_agent_gate2.py`; migration `0013`, `PermissionPolicy`, `ScopedFilesystemBackend`, `WorkspaceKnowledgeIndex`, `DurableMemoryStore` |
| **Gate 3** | Progressive skills & structured execution plans | **PASS** | 6 passed | `tests/test_agent_gate3.py`; 8 first-party skills in `skills/`, subagent permission inheritance, plan step transitions, bounded retry budgets |
| **Gate 4** | Safe execution gateway & security probe detection | **PASS** | 10 passed | `tests/test_agent_gate4.py`; `ExecutionGateway`, `SecurityProbeDetector`, environment secret scrubbing, OS capability detection |
| **Gate 5** | Format-specific artifact studio & visual QA | **PASS** | 8 passed | `tests/test_agent_gate5.py`; `ArtifactStudio`, `VisualQAPipeline`, multi-page academic PDF report, 10-slide deck, multi-sheet XLSX with formulas, Jupyter notebook |
| **Gate 6** | Learning tools & failure-isolated plugins | **PASS** | 6 passed | `tests/test_agent_gate6.py`; `LearningService`, SM-2 spaced repetition, citation-backed flashcards/quizzes, `PluginManager` with fault isolation |
| **Gate 7** | Ship, polish & 15-scenario benchmark suite | **PASS** | 7 passed | `tests/test_agent_gate7.py`; `scripts/run_benchmarks.py` (15/15 passed, 100%), red team security, backup/restore data integrity, zero branding leakage |

## Detailed Checklist Mapping

| Checklist ID | Specification Area | Status | Code Module | Verification Command |
|---|---|---|---|---|
| **AG-001** | Structured work plans | Shipped | `src/kivora/services/plans.py` | `pytest tests/test_agent_gate3.py` |
| **AG-003** | Approval & verification loop | Shipped | `src/kivora/agent/receipts.py`, `src/kivora/services/plans.py` | `pytest tests/test_agent_gate1.py` |
| **AG-004** | Step lifecycle & retry budgets | Shipped | `src/kivora/services/plans.py` | `pytest tests/test_agent_gate3.py` |
| **AG-005** | Tool budgets & error classification | Shipped | `src/kivora/agent/errors.py`, `src/kivora/agent/guard.py` | `pytest tests/test_agent_errors.py` |
| **AG-007** | Step restart & approval interrupt | Shipped | `src/kivora/agent/runtime.py`, `src/kivora/agent/config.py` | `pytest tests/test_agent_gate5.py` |
| **TOOL-001** | Scoped filesystem access | Shipped | `src/kivora/agent/backends.py`, `src/kivora/agent/policy.py` | `pytest tests/test_agent_gate2.py` |
| **TOOL-002** | Workspace knowledge index & attachments | Shipped | `src/kivora/agent/memory/knowledge.py` | `pytest tests/test_agent_gate2.py` |
| **TOOL-003** | Isolated execution gateway | Shipped | `src/kivora/agent/execution/gateway.py` | `pytest tests/test_agent_gate4.py` |
| **TOOL-004** | Format-specific artifact studio | Shipped | `src/kivora/artifacts/studio.py` | `pytest tests/test_agent_gate5.py` |
| **TOOL-005** | Progressive skills system | Shipped | `src/kivora/agent/skills/` | `pytest tests/test_agent_gate3.py` |
| **TOOL-006** | Subagent permission inheritance | Shipped | `src/kivora/agent/subagents.py` | `pytest tests/test_agent_gate3.py` |
| **TOOL-007** | Extensible plugin lifecycle | Shipped | `src/kivora/agent/learning/plugins.py` | `pytest tests/test_agent_gate6.py` |
| **SAFE-001** | Path traversal & sensitive pattern defense | Shipped | `src/kivora/agent/policy.py` | `pytest tests/test_agent_gate7.py` |
| **SAFE-002** | Execution probe detector & env scrubbing | Shipped | `src/kivora/agent/execution/security.py` | `pytest tests/test_agent_gate4.py`, `gate7` |
| **SAFE-003** | Safe refusal when sandbox unavailable | Shipped | `src/kivora/agent/execution/runner.py` | `pytest tests/test_agent_gate4.py` |
| **SAFE-004** | Host secrets protection in execution | Shipped | `src/kivora/agent/execution/security.py` | `pytest tests/test_agent_gate4.py` |
| **DOC-001** | Multi-page academic PDF report | Shipped | `src/kivora/artifacts/adapters/pdf.py` | `pytest tests/test_agent_gate5.py` |
| **DOC-002** | Varied layout presentation deck (PPTX) | Shipped | `src/kivora/artifacts/adapters/pptx.py` | `pytest tests/test_agent_gate5.py` |
| **DOC-003** | Multi-sheet workbook with real Excel formulas | Shipped | `src/kivora/artifacts/adapters/xlsx.py` | `pytest tests/test_agent_gate5.py` |
| **DOC-004** | Validated executable Jupyter notebook | Shipped | `src/kivora/artifacts/adapters/ipynb.py` | `pytest tests/test_agent_gate5.py` |
| **DOC-005** | Visual QA pipeline for deliverable standards | Shipped | `src/kivora/artifacts/visual_qa.py` | `pytest tests/test_agent_gate5.py` |
| **DOC-006** | Artifact provenance & manifest tracking | Shipped | `src/kivora/artifacts/manifest.py` | `pytest tests/test_agent_gate5.py` |
| **LRN-001** | Flashcard generation with page citations | Shipped | `src/kivora/agent/learning/service.py` | `pytest tests/test_agent_gate6.py` |
| **LRN-002** | Quiz generation with difficulty & explanations | Shipped | `src/kivora/agent/learning/service.py` | `pytest tests/test_agent_gate6.py` |
| **LRN-003** | Spaced repetition progress tracking (SM-2) | Shipped | `src/kivora/agent/learning/service.py` | `pytest tests/test_agent_gate6.py` |
| **LRN-004** | Plugin failure isolation & crash protection | Shipped | `src/kivora/agent/learning/plugins.py` | `pytest tests/test_agent_gate6.py` |
| **UIA-001** | Typed SSE streaming run events | Shipped | `src/kivora/agent/event_adapter.py` | `pytest tests/test_agent_gate1.py` |
| **UIA-002** | Readable tool activity & side-effect badges | Shipped | `web/src/routes/Assistant.tsx` | `npm run build --prefix web` |
| **UIA-003** | Interactive approvals & plan status cards | Shipped | `web/src/routes/Assistant.tsx` | `npm run build --prefix web` |
| **UIA-004** | Actionable failure diagnosis with retry advice | Shipped | `src/kivora/agent/errors.py`, `Assistant.tsx` | `pytest tests/test_agent_errors.py` |
| **EVAL-001** | 15-scenario specification benchmark harness | Shipped | `src/kivora/agent/evaluation/harness.py` | `.venv/bin/python scripts/run_benchmarks.py` |
| **DATA-001** | Zero-data-loss database backup & restore | Shipped | `src/kivora/services/data.py` | `pytest tests/test_agent_gate7.py` |
| **PKG-001** | Submission packaging without branding leaks | Shipped | `src/kivora/services/packaging.py` | `pytest tests/test_agent_gate7.py` |

## Regression Suite Record

- Command: `.venv/bin/python -m pytest tests --ignore=tests/e2e -p no:cacheprovider`
- Results: **338 passed in 52.14s (100% pass rate, 0 failures, 0 regressions)**
- Code Linting: `.venv/bin/python -m ruff check src tests scripts` (All checks passed)
- Frontend Build: `npm run typecheck --prefix web && npm run build --prefix web` (Built in 1.77s)
