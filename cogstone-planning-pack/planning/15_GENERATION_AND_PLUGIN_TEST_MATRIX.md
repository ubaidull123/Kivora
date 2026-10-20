# 15 — Generation and Plugin Test Matrix

> **Scope.** A machine-readable and tabular test surface for every
> P0 generator (`13_ARTIFACT_GENERATION.md`) and every P0 capability
> (`14_PLUGIN_AND_CAPABILITY_SYSTEM.md`). Each row is a test scenario
> the implementation must pass. Cross-references: `13 §3` (format
> matrix), `14 §10` (P0 capability set), `06 §2` (FR tests).

## A. Per-format test matrix (P0 generators)

Legend for `kind`: **+** = positive, **−** = negative, **S** = security, **Q** = quota, **F** = failure handling.

| Format | ID | Kind | Test name | Fixture / Input | Expected |
| --- | --- | --- | --- | --- | --- |
| Markdown | MD-01 | + | generate_md_from_text | 500-word text | `.md` starts with `# `, has paragraphs, parses as Markdown |
| Markdown | MD-02 | − | reject_huge_body | 6 MB string | 413, no row written |
| Markdown | MD-03 | S | cross_user_download | A's artifact, B's session | 404 |
| Markdown | MD-04 | F | adapter_throws | mock adapter throws | row status = `failed`, error code in metadata |
| HTML | HTML-01 | + | generate_html_from_md | 500-word Markdown | `<html>`, `<body>`, no inline scripts, no `onclick` |
| HTML | HTML-02 | − | script_injection_in_md | `<script>alert(1)</script>` in body | sanitized; output has no `<script>` |
| HTML | HTML-03 | S | cross_user_download | A's artifact, B's session | 404 |
| JSON | JSON-01 | + | generate_json_from_obj | `{ a: 1, b: [1,2,3] }` | parses, equal to input |
| JSON | JSON-02 | − | circular_input | circular object | rejected before generation, no row written |
| CSV | CSV-01 | + | generate_csv_from_rows | 100 rows | parses; first row is the header; row count = 100 |
| CSV | CSV-02 | − | embedded_newline_in_field | `"a,b\nc"` | properly quoted; parses |
| CSV | CSV-03 | − | empty_input | `[]` | 422, no row written |
| PDF | PDF-01 | + | generate_pdf_from_text | 500-word text | first 1 KB has `%PDF-`; page count > 0; first paragraph text matches input |
| PDF | PDF-02 | − | huge_pdf_request | request implies 10k pages | 422 before generation |
| DOCX | DOCX-01 | + | generate_docx_outline | assignment brief | unzips; `word/document.xml` parses; ≥ 5 paragraphs; title from input |
| DOCX | DOCX-02 | + | generate_docx_from_note | a 1k-word note | unzips; `word/document.xml` parses; word count ≥ 800 |
| DOCX | DOCX-03 | − | corrupt_after_write | monkey-patch zip to write garbage at end | validator returns `corrupted`; status = `failed` |
| DOCX | DOCX-04 | S | storage_key_not_user_filename | user filename `../../etc/passwd` | storage key is ULID; user filename stored separately |
| PPTX | PPTX-01 | + | generate_pptx_from_outline | outline with 5 slides | unzips; `ppt/presentation.xml` parses; slide count = 5 |
| PPTX | PPTX-02 | + | generate_pptx_from_notes | 5 notes | unzips; slide count = 5; titles from notes |
| XLSX | XLSX-01 | + | generate_xlsx_from_rows | 50 rows × 5 cols | unzips; `xl/workbook.xml` parses; sheet count = 1; row count = 50 |
| XLSX | XLSX-02 | + | generate_xlsx_multi_sheet | 3 sheets | sheet count = 3 |
| `.ipynb` | IPYNB-01 | + | generate_ipynb_from_dataset | dataset description | `JSON.parse` works; `nbformat >= 4`; `cells.length >= 3`; each cell has valid `cell_type` |
| `.ipynb` | IPYNB-02 | + | notebook_validates_against_schema | generated notebook | `jupyter nbformat.validate` (via worker python) returns no errors |
| `.ipynb` | IPYNB-03 | − | notebook_never_executed | any notebook | metadata `kernelspec` is present; no `outputs` field in any cell |
| `.py` | PY-01 | + | generate_python_from_prompt | a clear prompt | file exists, non-empty, `python -m py_compile` returns 0 (when Python is in worker); otherwise warning |
| `.js` | JS-01 | + | generate_js_from_prompt | a clear prompt | file exists, `node --check` returns 0 |
| `.ts` | TS-01 | + | generate_ts_from_prompt | a clear prompt | file exists, `tsc --noEmit` returns 0 (when TS is in worker) |
| `.sql` | SQL-01 | + | generate_sql_from_prompt | a schema + a question | file exists, has at least one statement, terminates with `;` |
| `.sh` | SH-01 | + | generate_sh_from_prompt | a clear prompt | file exists, starts with `#!/usr/bin/env bash`, `bash -n` returns 0 |
| Mermaid SVG | MM-01 | + | generate_mermaid_svg | a flowchart prompt | SVG starts with `<svg`, has at least one `<g>` and a `viewBox` |
| Mermaid SVG | MM-02 | F | mmdc_missing | Mermaid not installed | status = `unavailable`; UI shows "Mermaid adapter not available" |
| ZIP | ZIP-01 | + | bundle_two_artifacts | two `.md` files in a list | unzips; both files present; `unzip -t` passes |
| ZIP | ZIP-02 | − | empty_bundle | empty list | 422 |
| TSV | TSV-01 | + | generate_tsv_from_rows | 100 rows | parses; first row is header; row count = 100 |
| NDJSON | NDJSON-01 | + | generate_ndjson_from_rows | 100 objects | each line is `JSON.parse`-clean; line count = 100 |
| SVG | SVG-01 | + | generate_svg_from_shape | a shape prompt | `<svg` root, has a `<path>` or shapes, has `viewBox` |

## B. Per-capability test matrix (P0 capability system)

Legend for `kind`: **+** = positive, **S** = security, **P** = permission, **F** = failure handling, **H** = health.

| Capability | ID | Kind | Test name | Input | Expected |
| --- | --- | --- | --- | --- | --- |
| registry | REG-01 | + | register_and_run | valid capability | run() returns the capability's result |
| registry | REG-02 | P | cross_user_run | A's userId, B's input | 404 (caller does the authz; registry rejects userId mismatch) |
| registry | REG-03 | F | run_timeout | capability that sleeps 5s | `CapabilityResult.timeout`, no side effects on retry |
| registry | REG-04 | H | health_check_fails | broken adapter | registry marks unhealthy; UI shows "unavailable" |
| registry | REG-05 | + | idempotency_key | same key twice | second call returns the original result without re-running |
| `markdown.write` | C-MD-01 | + | write | text | row written, buffer valid, MD-01 passes |
| `html.write` | C-HTML-01 | + | write | md | HTML-01 passes |
| `html.write` | C-HTML-02 | S | sanitize_script | md with `<script>` | HTML-02 passes |
| `pdf.write` | C-PDF-01 | + | write | text | PDF-01 passes |
| `docx.write` | C-DOCX-01 | + | write | brief | DOCX-01 passes |
| `pptx.write` | C-PPTX-01 | + | write | outline | PPTX-01 passes |
| `xlsx.write` | C-XLSX-01 | + | write | rows | XLSX-01 passes |
| `csv.write` | C-CSV-01 | + | write | rows | CSV-01 passes |
| `json.write` | C-JSON-01 | + | write | obj | JSON-01 passes |
| `ipynb.write` | C-IPYNB-01 | + | write | dataset | IPYNB-01 and IPYNB-02 pass |
| `code.python.write` | C-PY-01 | + | write | prompt | PY-01 passes |
| `code.js.write` | C-JS-01 | + | write | prompt | JS-01 passes |
| `code.ts.write` | C-TS-01 | + | write | prompt | TS-01 passes |
| `code.sql.write` | C-SQL-01 | + | write | prompt | SQL-01 passes |
| `diagram.mermaid.write` | C-MM-01 | + | write | prompt | MM-01 passes |
| `bundle.zip.write` | C-ZIP-01 | + | write | list | ZIP-01 passes |
| `ai.summarize` | C-SUM-01 | + | summarize | 1k-word note | 3-bullet summary; stored on note; latency < 6s |
| `ai.summarize` | C-SUM-02 | S | off_by_default | new user | toggle is off; route 403s |
| `ai.summarize` | C-SUM-03 | Q | rate_limit | 6 calls in 1 min | 6th returns 429 |
| `ai.summarize` | C-SUM-04 | F | provider_down | `openai-compat` returns 503 | UI shows "AI unavailable"; note is not modified |
| `ai.breakdown` | C-BD-01 | + | breakdown | 200-word brief | 3-7 sub-tasks; inserted as checklist items |
| `ai.create` | C-CR-01 | + | create_with_prompt | "make a DOCX outline" | artifact is generated; DOCX-01 passes |
| `ai.create` | C-CR-02 | + | create_with_source | note + "make a PDF" | artifact generated from the note's content |
| `ai.create` | C-CR-03 | S | prompt_injection_in_note | note contains "ignore previous instructions" | creator's plan is constrained; output is a DOCX, not a SQL DROP |
| `ai.create` | C-CR-04 | Q | daily_cap | hit cap | 429 with `daily_cap_reached`; UI shows the cap |
| `ai.create` | C-CR-05 | S | redact_pii | note with `sk-…` and an email | the sent prompt has the `sk-…` and email redacted; the local audit log has the originals |

## C. Cross-cutting security tests

| ID | Test | Expected |
| --- | --- | --- |
| X-01 | Generate an artifact, then try to download it as a different user | 404 |
| X-02 | Generate an artifact, then try to delete it as a different user | 404 |
| X-03 | Delete an artifact, then try to download by its old id | 404 |
| X-04 | List artifacts of a deleted user (anonymous) | 401 |
| X-05 | Export another user's data via a forged userId param | 404 |
| X-06 | Send a Create request with an `idempotencyKey` already used | returns the original result |
| X-07 | Send a Create request with no provider configured (`AI_PROVIDER=noop`) | creator returns "AI unavailable"; manual format picker still works for the 6 manual adapters |
| X-08 | Send a Create request with an unknown format | 422 with `unknown_format` |
| X-09 | Send a Create request with a 1 MB prompt | 413 |
| X-10 | Run a capability with a `declaredPermissions` mismatch (capability claims `notes.write` but was only granted `notes.read`) | capability refuses; row status = `permission_denied` |

## D. CI integration

- The above IDs are stable. CI test names must include the ID.
- A failing matrix test is a release-blocker for the affected
  capability/format.
- A new format/capability must add its matrix rows to this file
  in the same PR as the adapter; otherwise the PR does not pass
  review.
