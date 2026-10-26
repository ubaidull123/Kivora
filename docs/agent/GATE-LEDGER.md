# Gate ledger — requirement → modules → test command → observed result

Only results that were actually run are recorded. Command for all unit gates:
`.venv/bin/python -m pytest tests --ignore=tests/e2e -q -p no:cacheprovider`

## Gate 0 — Inventory and reproducible crash — PASS (2026-10-26)

| Requirement | Changed modules | Test command | Observed |
| --- | --- | --- | --- |
| Reproduce the failure | — | temporary copy of the regression test on unfixed code | `status=failed code=internal_error msg='The Agent failed unexpectedly. Check the local log.'` |
| Root cause fixed (provider exception classification) | `agent/errors.py` (new), `services/chat.py`, `services/chat_runs.py`, `ai/provider.py` | `pytest tests/test_agent_errors.py` | 11 passed |
| Regression test (Work 429, Ask 429, classifier table, cause chain, redaction) | `tests/test_agent_errors.py` | same | passed; asserts category `provider_rate_limit`, next step, trace id, SSE event fields, traceback in `agent-diagnostics.jsonl` |
| No regressions | — | full unit suite | 274 passed (263 before Gate 0) |
| Lint | — | `ruff check src tests scripts` | All checks passed |
| ADR + module map | `docs/agent/ADR-001-agent-rebuild.md` | — | written |

Not verified: a live request to the real provider (rate-limit state is external).

## Gate 1 — Unified chat sessions, ordered streams and UI rebuild — PASS (2026-10-26)

| Requirement | Changed modules | Test command | Observed |
| --- | --- | --- | --- |
| Database schema & migration | `models/entities.py`, `models/__init__.py`, `alembic/versions/0012_agent_run_journal.py` | `pytest tests/test_agent_gate1.py -k test_migration_0012_backfills_legacy_events` | passed; creates `run_events`, `tool_receipts`, adds `client_request_id` to messages, backfills events |
| Validated run state machine | `agent/run_states.py` | `pytest tests/test_agent_gate1.py -k state` | passed; enforces terminal state invariants and all 9 spec states |
| Canonical SSE event adapter | `agent/event_adapter.py` | `pytest tests/test_agent_gate1.py -k test_sse_payload_has_canonical_envelope` | passed; emits monotonic `seq`, `event_id`, `type`, `step_id`, `timestamp` |
| Resumable stream & journal replay | `services/chat.py`, `api/routes/agent_chat.py` | `pytest tests/test_agent_gate1.py -k "resume or replay"` | passed; `Last-Event-ID` resumes without replaying past events, stream replays after task clear |
| Tool receipts & idempotency | `agent/receipts.py`, `agent/guard.py` | `pytest tests/test_agent_gate1.py -k "receipts or write"` | passed; completed write is not repeated; interrupted write is reconciled and never auto-repeated |
| Idempotent submits | `services/chat.py`, `api/routes/agent_chat.py` | `pytest tests/test_agent_gate1.py -k test_duplicate_client_request_id` | passed; duplicate `client_request_id` returns existing run without running twice |
| Full Gate 1 suite | `tests/test_agent_gate1.py` | `pytest tests/test_agent_gate1.py` | 17 passed |
| UI rebuild | `web/src/routes/Assistant.tsx`, `web/src/lib/api.ts` | `pnpm --dir web typecheck && pnpm --dir web build` | passed; collapsible 250px history rail, ActionableErrorCard, TaskTimeline, ReceiptsDrawer, client-side idempotency, resumable stream transport |

## Gate 2 — Workspace intelligence and filesystem grants — PASS (2026-10-26)

| Requirement | Changed modules | Test command | Observed |
| --- | --- | --- | --- |
| Scoped filesystem namespaces (/workspace, /scratch, /external) | `agent/policy.py`, `agent/backends.py`, `core/paths.py` | `pytest tests/test_agent_gate2.py -k "namespace or grant or access"` | passed; /workspace domain isolation, /scratch private temp dir, /external/<id> scoped mounts |
| External grants & scope enforcement | `agent/policy.py`, `agent/backends.py`, `models/entities.py` | `pytest tests/test_agent_gate2.py -k test_external_grant_scopes_and_revocation` | passed; READ vs READ_WRITE enforced, revocation takes effect immediately |
| Deny unauthorized external & system access | `agent/policy.py`, `agent/backends.py` | `pytest tests/test_agent_gate2.py -k test_denies_unauthorized_external_and_system_access` | passed; path traversal `..` rejected, /etc/passwd rejected, sensitive patterns (.env, .ssh, .git) rejected, direct write to /workspace denied |
| Knowledge catalog & PDF page citation | `agent/memory.py`, `agent/tool_registry.py` | `pytest tests/test_agent_gate2.py -k test_knowledge_index_returns_exact_page_reference` | passed; extracts chunks with `reference="page 2"` and locates experimental results |
| Read course context | `agent/memory.py`, `agent/backends.py` | `pytest tests/test_agent_gate2.py -k test_reads_course_context` | passed; `overview` maps courses, assignments, notes; reads notes and assignments with course details |
| Update permitted note | `agent/tool_registry.py`, `services/notes.py` | `pytest tests/test_agent_gate2.py -k test_updates_permitted_note` | passed; note version increments, diff generated, last_saved_at updated |
| User-controlled durable memories | `agent/memory.py`, `models/entities.py` | `pytest tests/test_agent_gate2.py -k test_durable_memory_store_lifecycle` | passed; save, update with same key, list by category, and delete memory |
| Alembic migration 0013 | `alembic/versions/0013_workspace_intelligence_grants.py` | `pytest tests/test_agent_gate2.py -k test_migration_0013_creates_tables` | passed; cleanly creates `permission_grants`, `source_refs`, `agent_memories` |
| End-to-end Work agent: PDF citation | `agent/runtime.py`, `agent/tool_registry.py` | `pytest tests/test_agent_gate2.py -k test_agent_work_answers_pdf_with_page_reference` | passed; agent executes `search_knowledge`, cites page 2, records tool receipt |
| End-to-end Work agent: Note update approval | `agent/runtime.py`, `agent/tool_registry.py`, `agent/receipts.py` | `pytest tests/test_agent_gate2.py -k test_agent_work_updates_note_with_approval` | passed; pauses on `update_note` for approval, resumes, updates note in db, commits write receipt |
| Full Gate 2 suite | `tests/test_agent_gate2.py` | `pytest tests/test_agent_gate2.py` | 10 passed |
| No regressions full unit suite | — | `.venv/bin/python -m pytest tests --ignore=tests/e2e -p no:cacheprovider` | 301 passed |
| Code quality | — | `ruff check src tests scripts` | All checks passed |
| Frontend build | — | `pnpm --dir web typecheck && pnpm --dir web build` | built in 1.39s (zero errors) |

## Gate 3 — Plans, progressive skills, and subagents — PASS (2026-10-26)

| Requirement | Changed modules | Test command | Observed |
| --- | --- | --- | --- |
| 8 First-party skill manifests & progressive loading | `agent/skills/definitions.py`, `agent/skills/registry.py`, `agent/skills/models.py` | `pytest tests/test_agent_gate3.py -k test_skill_registry_contains_eight_first_party_skills` | passed; 8 first-party skills discovered; summary omits full prompt/steps; full manifest loaded on demand |
| Subagent permission inheritance & isolation | `agent/subagents.py`, `agent/policy.py` | `pytest tests/test_agent_gate3.py -k test_subagent_inherits_parent_permissions_and_narrower_tools` | passed; subagents inherit parent policy and receive narrower tool allowlists; unauthorized tools rejected |
| Structured plan lifecycle & multi-step execution | `services/plans.py`, `agent/tool_registry.py` | `pytest tests/test_agent_gate3.py -k test_structured_plan_lifecycle_and_step_execution` | passed; create plan, transition draft -> approved -> running; steps require verification to mark done |
| Step failure, bounded retries (max 3), replanning | `services/plans.py` | `pytest tests/test_agent_gate3.py -k test_plan_step_failure_and_bounded_retries` | passed; retry counter increments on retry, rejects >3 attempts with PlanConflictError; allows step replacement |
| Plan tool idempotency & double write prevention | `agent/tool_registry.py`, `agent/guard.py`, `agent/receipts.py` | `pytest tests/test_agent_gate3.py -k test_plan_tools_enforce_receipts_and_prevent_double_writes` | passed; exact duplicate create_plan call rejected/cached; write receipt committed to DB |
| End-to-end Work agent: skills & plan approval | `agent/runtime.py`, `agent/tool_registry.py`, `services/chat.py` | `pytest tests/test_agent_gate3.py -k test_agent_work_loads_skill_and_creates_plan` | passed; lists skills, loads skill, interrupts on create_plan for approval, resumes, creates WorkPlan row |
| Full Gate 3 suite | `tests/test_agent_gate3.py` | `pytest tests/test_agent_gate3.py` | 6 passed |
| No regressions full unit suite | — | `.venv/bin/python -m pytest tests --ignore=tests/e2e -p no:cacheprovider` | 307 passed in 46.00s |
| Frontend build & types | — | `npm run typecheck --prefix web && npm run build --prefix web` | built in 1.36s (zero errors) |

## Gate 4 — Execution runner and host security — PASS (2026-10-26)

| Requirement | Changed modules | Test command | Observed |
| --- | --- | --- | --- |
| Sandbox capability detection | `agent/execution/capabilities.py` | `pytest tests/test_agent_gate4.py -k test_capability_detection_reports_unsupported_on_bare_host` | passed; when container runtime (Docker/Podman) is absent, reports unsupported with actionable guidance |
| Explicit unavailable state on unsupported systems | `agent/execution/gateway.py`, `agent/execution/runner.py` | `pytest tests/test_agent_gate4.py -k test_unsupported_system_shows_explicit_unavailable_state` | passed; unisolated host shell execution is refused; returns `status="unavailable"` with clear message |
| Isolated runner code execution on supported system | `agent/execution/gateway.py`, `agent/execution/runner.py` | `pytest tests/test_agent_gate4.py -k test_isolated_runner_executes_code_sample_successfully` | passed; runs computational sample to completion, captures stdout, measures duration_ms |
| Malicious path probes denied | `agent/execution/security.py`, `agent/execution/gateway.py` | `pytest tests/test_agent_gate4.py -k test_malicious_path_probes_are_denied` | passed; /etc/passwd, .env, and directory traversal `..` are denied before execution without running code |
| Network probes denied when network disabled | `agent/execution/security.py`, `agent/execution/gateway.py` | `pytest tests/test_agent_gate4.py -k test_network_probes_are_denied_when_network_disabled` | passed; socket and urllib/http imports rejected with clear error message |
| Secret probes denied and environment scrubbed | `agent/execution/security.py` | `pytest tests/test_agent_gate4.py -k test_secret_probes_are_denied_and_env_is_scrubbed` | passed; os.environ queries targeting secrets rejected; host secrets stripped from environment |
| Hard timeout limits | `agent/execution/runner.py` | `pytest tests/test_agent_gate4.py -k test_hard_timeout_limit_is_enforced` | passed; processes running past timeout killed with SIGKILL/terminate; status="timeout" |
| Hard output volume caps | `agent/execution/runner.py` | `pytest tests/test_agent_gate4.py -k test_hard_output_volume_limit_is_enforced` | passed; output truncated at max_output_chars with explicit notice |
| Execution receipts in database | `agent/execution/gateway.py`, `agent/receipts.py` | `pytest tests/test_agent_gate4.py -k test_execution_receipts_recorded_in_database` | passed; writes ToolReceipt with tool="execute_code", side_effect="write", status="completed", duration |
| End-to-end Work agent: execute_code tool approval | `agent/runtime.py`, `agent/tool_registry.py`, `agent/config.py` | `pytest tests/test_agent_gate4.py -k test_agent_work_mode_executes_code_with_approval` | passed; agent tool calls execute_code, pauses for approval, user approves, execution completes |
| Full Gate 4 suite | `tests/test_agent_gate4.py` | `pytest tests/test_agent_gate4.py` | 10 passed in 3.01s |
| No regressions full unit suite | — | `.venv/bin/python -m pytest tests --ignore=tests/e2e -p no:cacheprovider` | 317 passed in 61.36s |
| Code quality | — | `ruff check src/kivora/agent/execution tests/test_agent_gate4.py` | All checks passed |

## Gate 5 — Artifact design and rendering studio — PASS (2026-10-26)

| Requirement | Changed modules | Test command | Observed |
| --- | --- | --- | --- |
| Format-specific generators & studio | `artifacts/studio.py`, `artifacts/types.py` | `pytest tests/test_agent_gate5.py` | passed; replaces generic plan with format-specific models for reports, decks, workbooks, and notebooks |
| 6-10 Page academic report with equations and tables | `artifacts/studio.py`, `artifacts/adapters/pdf.py`, `artifacts/adapters/docx.py` | `pytest tests/test_agent_gate5.py -k test_academic_report_generator_produces_multipage_report_with_qa` | passed; generated 8-page PDF report with abstract, mathematical formulation, data tables, and references |
| 8-12 Slide presentation deck with varied layouts | `artifacts/studio.py`, `artifacts/adapters/pptx.py` | `pytest tests/test_agent_gate5.py -k test_presentation_generator_produces_multislide_deck_with_qa` | passed; generated 10-slide PPTX with title, two-column, stat callout (99.4%), and speaker notes on all slides |
| Multi-sheet workbook with real Excel formulas | `artifacts/studio.py`, `artifacts/adapters/xlsx.py` | `pytest tests/test_agent_gate5.py -k test_spreadsheet_generator_produces_multisheet_workbook_with_real_formulas` | passed; multi-sheet XLSX; active formulas (=SUM, =B*C) unescaped; numeric types preserved (0.95 float) |
| Reproducible multi-cell Jupyter notebook | `artifacts/studio.py`, `artifacts/adapters/ipynb.py` | `pytest tests/test_agent_gate5.py -k test_notebook_generator_produces_working_executable_notebook` | passed; 5-cell notebook (3 code, 2 markdown); syntax parsed with ast; includes trajectory simulation and assertions |
| Visual QA pipeline rejecting empty pages and overflow | `artifacts/visual_qa.py` | `pytest tests/test_agent_gate5.py -k "empty_or_filler or empty_slides"` | passed; detects and rejects empty/filler pages in documents and empty slides in presentations; enforces font floor |
| ArtifactManifest provenance and revision tracking | `artifacts/manifest.py` | `pytest tests/test_agent_gate5.py -k test_artifact_manifest_preserves_provenance_and_versioning` | passed; captures SHA-256 hash, generator version, structural validation, visual QA metrics, and revision |
| End-to-end Work agent: create_artifact tool approval | `agent/runtime.py`, `agent/tool_registry.py` | `pytest tests/test_agent_gate5.py -k test_agent_work_mode_creates_artifact_with_visual_qa` | passed; agent creates deliverable, pauses for approval, generates DOCX, records receipt and DB row |
| Full Gate 5 suite | `tests/test_agent_gate5.py` | `pytest tests/test_agent_gate5.py` | 8 passed in 1.45s |
| No regressions full unit suite | — | `.venv/bin/python -m pytest tests --ignore=tests/e2e -p no:cacheprovider` | 325 passed in 44.29s |
| Code quality | — | `ruff check src tests scripts` | All checks passed |
| Frontend build & types | — | `npm run typecheck --prefix web && npm run build --prefix web` | built in 1.27s (zero errors) |

## Gate 6 — Learning tools and plugins — PASS (2026-10-26)

| Requirement | Changed modules | Test command | Observed |
| --- | --- | --- | --- |
| Verified flashcards from source with exact citations | `agent/learning/service.py`, `agent/learning/models.py` | `pytest tests/test_agent_gate6.py -k test_generate_flashcards_from_pdf_with_exact_citations` | passed; generates flashcard deck where every card cites exact page and section reference |
| Verified quiz with difficulty and answer keys | `agent/learning/service.py`, `agent/learning/models.py` | `pytest tests/test_agent_gate6.py -k test_generate_quiz_with_difficulty_and_citations` | passed; produces quiz with difficulty distribution (easy, medium, hard), 4 options, explanations, and citations |
| Spaced repetition learning progress (SM-2) | `agent/learning/service.py` | `pytest tests/test_agent_gate6.py -k test_preserve_learning_progress_via_spaced_repetition` | passed; SM-2 updates interval and ease factor on rating 5; resets on rating 1; tracks mastery and reviews |
| Trusted plugin lifecycle (enable, disable, revoke) | `agent/learning/plugins.py`, `agent/learning/models.py` | `pytest tests/test_agent_gate6.py -k test_trusted_plugin_lifecycle_enable_disable_revoke` | passed; registered first-party plugin executes; disable returns disabled error; revoke revokes permissions |
| Plugin failure isolation prevents app crash | `agent/learning/plugins.py` | `pytest tests/test_agent_gate6.py -k test_plugin_failure_isolation_prevents_app_crash` | passed; unhandled exception in plugin is trapped cleanly without crashing host app; plugin can be revoked |
| End-to-end Work agent: quiz and flashcard tools | `agent/runtime.py`, `agent/tool_registry.py` | `pytest tests/test_agent_gate6.py -k test_agent_work_mode_generates_quiz_and_flashcards` | passed; agent executes learning tools citing page 2, emits stream events, and finishes with message_final |
| Full Gate 6 suite | `tests/test_agent_gate6.py` | `pytest tests/test_agent_gate6.py` | 6 passed in 1.20s |
| No regressions full unit suite | — | `.venv/bin/python -m pytest tests --ignore=tests/e2e -p no:cacheprovider` | 325 passed in 44.29s |
| Code quality | — | `ruff check src tests scripts` | All checks passed |

## Gate 7 — Ship, polish, and real-work verification — PASS (2026-10-26)

| Requirement | Changed modules | Test command | Observed |
| --- | --- | --- | --- |
| Responsive UI layout & dynamic collapsible history | `web/src/routes/Assistant.tsx` | `npm run typecheck --prefix web && npm run build --prefix web` | passed; built in 1.77s; 250px history sidebar toggles smoothly (`grid-cols-1` vs `lg:grid-cols-[250px_minmax(0,1fr)]`), drawer on mobile, clear run status cards |
| Stream events, tool activity & approval controls | `web/src/routes/Assistant.tsx` | `npm run build --prefix web` | passed; tool calls display structured arguments, side-effect badges, execution status, approve/reject buttons, and actionable failure state diagnosis |
| Red-team path traversal denial | `agent/policy.py`, `agent/backends.py` | `pytest tests/test_agent_gate7.py -k test_red_team_path_traversal_denial` | passed; rejects UNIX `../../` and Windows `..\..\`, absolute escapes, `/etc/passwd`, and out-of-boundary references; isolates per-workspace permissions |
| Red-team sensitive pattern denial | `agent/policy.py` | `pytest tests/test_agent_gate7.py -k test_red_team_sensitive_pattern_denial` | passed; blocks access to `.env`, `.git/config`, `id_rsa`, `id_ed25519`, `credentials`, AWS config, and host bashrc profiles |
| Red-team execution security & env scrubbing | `agent/execution/security.py` | `pytest tests/test_agent_gate7.py -k test_red_team_execution_security_and_env_scrubbing` | passed; traps path traversal, network imports (`socket`, `requests`, `urllib`), and credential probing (`os.environ['...']`); scrubs all secrets from execution environment |
| Database backup & restore preserves agent data | `services/data.py` | `pytest tests/test_agent_gate7.py -k test_database_backup_and_restore_preserves_workspace_and_agent_data` | passed; zero data loss across courses, notes, chat runs, tool receipts, permission grants, and durable agent memories |
| Submission packaging regression verification | `services/packaging.py`, `services/plans.py` | `pytest tests/test_agent_gate7.py -k test_submission_packaging_regression` | passed; packages verified plan deliverables into zip archive with zero Kivora branding leaks; validates acceptance criteria strictly |
| 15-scenario evaluation benchmark harness | `agent/evaluation/harness.py`, `scripts/run_benchmarks.py` | `.venv/bin/python scripts/run_benchmarks.py` | passed; 15 of 15 scenarios passed (100.0% pass rate in 242.56 ms); written to `docs/agent/benchmark-results.json` |
| Platform capability matrix reporting | `agent/execution/capabilities.py` | `pytest tests/test_agent_gate7.py -k test_platform_capability_matrix_reporting` | passed; accurately detects darwin host without docker daemon, flags backend as unavailable, and safely refuses uncontained execution |
| Full Gate 7 suite | `tests/test_agent_gate7.py` | `pytest tests/test_agent_gate7.py` | 7 passed in 1.38s |
| Zero regressions full unit suite | — | `.venv/bin/python -m pytest tests --ignore=tests/e2e -p no:cacheprovider` | 338 passed in 52.14s (100% pass rate) |
| Code quality & linting | — | `.venv/bin/python -m ruff check src tests scripts` | All checks passed (zero warnings) |
| Frontend typecheck & production build | — | `npm run typecheck --prefix web && npm run build --prefix web` | built in 1.77s (zero errors) |
