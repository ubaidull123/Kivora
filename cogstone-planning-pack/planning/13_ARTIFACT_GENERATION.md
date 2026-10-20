# 13 — Artifact Generation: Format Matrix, Adapters, Lifecycle, Validation, Sandbox

> Source of truth for *what files Cogstone can produce*, *how those
> files are produced*, *how they are validated*, and *what the v1.1
> execution sandbox must look like*. Depends on `_CONTEXT.md` and
> `09_DECISIONS_AND_ASSUMPTIONS.md` (D-11, D-12, D-16, A-04, A-14).
> Cross-references: 04 (Artifact entity), 06 (tests), 08 (playbook
> rules), 14 (capability registry).

## 1. Format capability matrix

The matrix is the canonical list. If a format is not here, the
GenerationOrchestrator will refuse to produce it. New rows are added
only by editing this file and bumping a capability registry version.

Columns:

- **Format family** — `doc`, `data`, `code`, `diagram`, `archive`,
  `web`.
- **P0 / P1 / Later** — release priority.
- **Generation method** — the named library or the trivial algorithm
  used by the adapter.
- **Input types** — what the adapter accepts as a structured input
  (plan, IR, raw string, etc.).
- **Output MIME + ext** — exact values; must match the
  `BlobStore.put` content type.
- **Preview strategy** — what the UI does in the preview pane
  (§7).
- **Validation strategy** — concrete structural check (§8).
- **System-package deps** — what must be installed in the worker
  image for the adapter to run.
- **Security risks** — abuse and content-injection notes.
- **Resource limits** — CPU / memory / time caps enforced by the
  worker.
- **First task (T-ID)** — placeholder ID; the ID is assigned when
  the execution plan is locked.

| # | Format | Family | P0? | Generation method | Input types | Output MIME / ext | Preview | Validation | System deps | Security risks | Resource limits | First task |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | Markdown (`.md`) | doc | P0 | string assembly (no library) | `PlanIR` (heading, paragraph, list, code, table, callout) | `text/markdown` / `.md` | inline render (GFM→HTML in iframe) | UTF-8 round-trip, no script tags | none | injection if rendered as HTML server-side without escape | 1 MB / 1 s | T-13-01 `[assigned at execution plan time]` |
| 2 | HTML (`.html`) | web | P0 | string assembly + `DOMPurify` (JSDOM) | `PlanIR` | `text/html` / `.html` | iframe with `sandbox` + CSP | UTF-8, doctype present, no `<script>` referencing remote URLs | none | stored XSS; mitigated by CSP+sandbox | 2 MB / 2 s | T-13-02 `[assigned at execution plan time]` |
| 3 | PDF (`.pdf`) | doc | P0 | `pdfkit` v0.16 (server-side stream) | `PlanIR` (doc-shaped) | `application/pdf` / `.pdf` | in-iframe with `sandbox` + CSP `application/pdf` | `%PDF-` magic, `pdf-parse` page count, first paragraph text extracted | none (pure JS) | embedded JS in PDF; not executable in our viewer but the file can be opened elsewhere | 10 MB / 60 s | T-13-03 `[assigned at execution plan time]` |
| 4 | DOCX (`.docx`) | doc | P0 | `docx` v9.5 (`dolanmiu/docx`) | `PlanIR` (doc-shaped) | `application/vnd.openxmlformats-officedocument.wordprocessingml.document` / `.docx` | force-download (preview via PDF) | unzip → parse `word/document.xml` → count paragraphs ≥ 1 | `unzip` binary in worker | zip-bomb; size cap & ratio check | 10 MB / 60 s | T-13-04 `[assigned at execution plan time]` |
| 5 | PPTX (`.pptx`) | doc | P0 | `pptxgenjs` v3.12 | `PlanIR` (slides[] with title + bullets) | `application/vnd.openxmlformats-officedocument.presentationml.presentation` / `.pptx` | force-download (preview via PDF) | unzip → parse `ppt/presentation.xml` → count `p:sldId` ≥ 1 | `unzip` | zip-bomb | 10 MB / 60 s | T-13-05 `[assigned at execution plan time]` |
| 6 | XLSX (`.xlsx`) | data | P0 | `exceljs` v4.4 | `PlanIR` (sheets[] with rows[][]) | `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet` / `.xlsx` | force-download (preview via CSV dump) | unzip → parse `xl/workbook.xml` → count `sheet` ≥ 1 | `unzip` | formula injection (`=`/`+`/`-`/`@`); prefix `'` on cell text | 10 MB / 60 s | T-13-06 `[assigned at execution plan time]` |
| 7 | CSV (`.csv`) | data | P0 | `csv-stringify` v6 | `PlanIR` (header[] + rows[][]) | `text/csv` / `.csv` | inline render (table) | `csv-parse` round-trip; row count + header match | none | formula injection; same `'` prefix rule | 5 MB / 5 s | T-13-07 `[assigned at execution plan time]` |
| 8 | TSV (`.tsv`) | data | Later | `csv-stringify` v6 with `delimiter: '\t'` | `PlanIR` (header[] + rows[][]) | `text/tab-separated-values` / `.tsv` | inline render (table) | round-trip with `delimiter: '\t'` | none | formula injection | 5 MB / 5 s | T-13-08 `[assigned at execution plan time]` |
| 9 | JSON (`.json`) | data | P0 | `JSON.stringify(value, replacer, 2)` | JS value (validated by schema) | `application/json` / `.json` | inline render (tree) | `JSON.parse` round-trip; optional `ajv` schema check | none | prototype pollution; use `Object.create(null)` in replacer context | 5 MB / 2 s | T-13-09 `[assigned at execution plan time]` |
| 10 | NDJSON (`.ndjson`) | data | Later | line-delimited `JSON.stringify` | array of values | `application/x-ndjson` / `.ndjson` | inline render (lines, ≤ 200 preview) | each line `JSON.parse`-able, count ≥ 0 | none | same as JSON | 5 MB / 2 s | T-13-10 `[assigned at execution plan time]` |
| 11 | Jupyter (`.ipynb`) | code | P0 | hand-built JSON per `nbformat` 4.5 schema | `PlanIR` (cells[]) | `application/x-ipynb+json` / `.ipynb` | inline render (cells as MD/code) | `JSON.parse`; `nbformat` ≥ 4; each cell has `cell_type ∈ {code,markdown,raw}`; `jupyter nbformat.validate` if Python is on the worker | optional `python3` + `jupyter_core` for `nbformat.validate` | arbitrary code in `source`; never executed in v1 | 2 MB / 180 s | T-13-11 `[assigned at execution plan time]` |
| 12 | Python (`.py`) | code | P0 | string assembly | `PlanIR` (code-shaped) | `text/x-python` / `.py` | inline (`text/plain`) | `python3 -m py_compile` if Python is on worker; else length + ASCII check | optional `python3` | arbitrary source; never executed in v1 | 2 MB / 5 s | T-13-12 `[assigned at execution plan time]` |
| 13 | JavaScript (`.js`) | code | P0 | string assembly | `PlanIR` (code-shaped) | `application/javascript` / `.js` | inline (`text/plain`) | `node --check` (parse-only) | `node` 20+ | arbitrary source; never executed in v1 | 2 MB / 5 s | T-13-13 `[assigned at execution plan time]` |
| 14 | TypeScript (`.ts`) | code | P0 | string assembly + `tsc` parse-only | `PlanIR` (code-shaped) | `application/typescript` / `.ts` | inline (`text/plain`) | `tsc --noEmit` (parse + type-check optional) | optional `tsc` | arbitrary source; never executed in v1 | 2 MB / 10 s | T-13-14 `[assigned at execution plan time]` |
| 15 | SQL (`.sql`) | code | P0 | string assembly | `PlanIR` (statements[]) | `application/sql` / `.sql` | inline (`text/plain`) | single-statement split on `;` + identifier regex check | none | injection of multi-statement DDL/DML; only allow-list of statement types | 1 MB / 5 s | T-13-15 `[assigned at execution plan time]` |
| 16 | Shell (`.sh`) | code | Later | string assembly | `PlanIR` (script-shaped) | `application/x-shellscript` / `.sh` | inline (`text/plain`) | `bash -n` parse-only | optional `bash` | arbitrary shell; never executed in v1 | 1 MB / 5 s | T-13-16 `[assigned at execution plan time]` |
| 17 | Mermaid SVG (`.svg`) | diagram | P0 | `@mermaid-js/mermaid-cli` v11 (Puppeteer-driven) | Mermaid source string | `image/svg+xml` / `.svg` | inline render | XML parse, root `<svg>`, ≥ 1 `<g>` group, byte size between 1 KB and 5 MB | Chromium / headless Puppeteer in worker | injection if Mermaid source is unconstrained; escape `<`/`>` in labels | 5 MB / 30 s | T-13-17 `[assigned at execution plan time]` |
| 18 | SVG (static, `.svg`) | diagram | P0 | string assembly (deterministic layout) | `PlanIR` (shapes[]) | `image/svg+xml` / `.svg` | inline render | XML parse, root `<svg>`, no `<script>` | none | script injection; reject if `<script>` found | 5 MB / 5 s | T-13-18 `[assigned at execution plan time]` |
| 19 | ZIP (`.zip`) | archive | P0 | `archiver` v7 | `{path: string, content: Buffer}[]` | `application/zip` / `.zip` | force-download (preview as file list) | `yauzl` integrity check; total uncompressed size ≤ 50 MB; compression ratio sanity (no zip-bomb) | `unzip` binary in worker for spot-check | zip-bomb; ratio + size cap | 50 MB / 30 s | T-13-19 `[assigned at execution plan time]` |
| 20 | diagrams (other) | diagram | **not in v1** | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | T-13-20 `[assigned at execution plan time]` |

Format families group related adapters and are useful for code-level
lookup in the registry. `TSV` and `NDJSON` are listed but **not P0**;
they are documented so a future P1 task can implement them by
parameterising the CSV / JSON adapter.

**Notes on the matrix:**

- "First task" is the adapter's first implementation task, not the
  first integration task. Integration into the orchestrator is a
  separate task owned by 14 (plugin registry).
- `validation strategy` is concrete enough to be unit-tested without
  rendering the file in an external app (§8).
- `Resource limits` are enforced by the worker (§9), not by the
  adapter, so they are uniform across the matrix.
- `Security risks` are not exhaustive; the full threat model is in
  `05_SECURITY_PRIVACY_ACCESSIBILITY.md`.
- `P1` rows are listed for traceability but no T-ID has a P1 budget
  in the six-day plan.

## 2. P0 format set

The P0 set is the format list that must be shippable by Day 6,
end-to-end through the orchestrator. It is fixed by `09` decision
**D-16** and reconfirmed in `_CONTEXT.md §3`:

```
MD, HTML, PDF, DOCX, PPTX, XLSX, CSV, JSON, .ipynb, .py, .js, .ts, .sql, .zip, Mermaid SVG
```

### 2.1 Why these fifteen (and not others)

- **MD, HTML** — trivially generated; needed for note export and
  copy-paste-to-blog workflows.
- **PDF** — the universal "hand it in" format; also the export
  target for the Upcoming + Notes bundle.
- **DOCX** — most student deliverables in the humanities and social
  sciences are DOCX. (See `09 §A-13` — high confidence that DOCX,
  not ODT, is the right call.)
- **PPTX** — presentations are part of the assignment surface.
- **XLSX** — data-heavy courses (statistics, biology lab data)
  demand a real spreadsheet.
- **CSV** — data import/export; also the assignment-import format
  (FR-11).
- **JSON** — account export (FR-12) and structured data.
- **`.ipynb`** — a flagship student format (JTBD-4 in persona Maya).
  Generated, validated, **never executed in v1** (D-11).
- **`.py`, `.js`, `.ts`** — most-asked-for code formats; validate
  only.
- **`.sql`** — relational database course work.
- **`.zip`** — bulk export of notes as a folder tree (FR-12) and
  "give me all the code as a zip" use case.
- **Mermaid SVG** — diagrams in any notes/assignment body; renders
  inline; the one "diagram" story for v1.

### 2.2 What is **not** in P0, with reasons

- **TSV, NDJSON, Shell** — easy to add (parameterise CSV / JSON /
  generic text), but no owner demand in the JTBD list; deferred to
  P1.
- **`.ipynb` execution** — explicitly deferred (D-11, A-14). The
  contract for v1.1 is in §10.
- **Other diagram types** (PlantUML, Graphviz, D2) — none are
  required by the JTBD list; deferred to "Later" and the matrix
  row is `not in v1` to make the absence explicit.
- **`.odt`, `.rtf`, `.tex`, `.pages`** — niche; ODT is the only one
  that competes with DOCX, and DOCX wins on student demand (A-13).
- **Audio / video / images** — not artifacts a student *generates*
  with text; out of scope.
- **Encrypted / signed formats** — no JTBD calls for them.

### 2.3 In-or-out of P0 for the heavy "Office" formats

- **DOCX — IN P0.** The "I need to hand in a report" JTBD cannot
  ship without it. Library: `docx` v9.5 (see §4).
- **PDF — IN P0.** Universal format. Library: `pdfkit` v0.16
  (server-side; no headless browser required for v1).
- **PPTX — IN P0.** Common assignment surface. Library:
  `pptxgenjs` v3.12.
- **XLSX — IN P0.** Required for data-heavy courses. Library:
  `exceljs` v4.4.
- **`.ipynb` — IN P0 (generate only, no execution).** Library: none
  in v1; the JSON is hand-built to the `nbformat` 4.5 schema and
  validated with `jupyter nbformat.validate` if the worker has
  Python.

The risk that any of these becomes "fake completion" (a file that
opens but is empty) is mitigated by the structural validation
checks in §8. The OpenCode playbook (`08`) treats fake completion
as a release-blocker.

## 3. Format-adapter architecture

### 3.1 Core types

```ts
// File: src/lib/artifact/types.ts
// Style: TypeScript 5.x; matches the rest of the codebase.

import { z } from "zod";

export type CapabilityId =
  | "cap.md"        | "cap.html"      | "cap.pdf"
  | "cap.docx"      | "cap.pptx"      | "cap.xlsx"
  | "cap.csv"       | "cap.tsv"       | "cap.json"
  | "cap.ndjson"    | "cap.ipynb"     | "cap.py"
  | "cap.js"        | "cap.ts"        | "cap.sql"
  | "cap.sh"        | "cap.mermaid"   | "cap.svg"
  | "cap.zip";

export type Format = "md" | "html" | "pdf" | "docx" | "pptx"
  | "xlsx" | "csv" | "tsv" | "json" | "ndjson" | "ipynb"
  | "py"  | "js"  | "ts"  | "sql" | "sh"
  | "mermaid" | "svg" | "zip";

export type Mime = string; // e.g. "text/markdown"

export interface ArtifactRequest {
  /** Client-supplied ULID; idempotency key. */
  idempotencyKey: string;
  /** Owning user. */
  ownerId: string;
  /** Capability id used to pick an adapter. */
  capabilityId: CapabilityId;
  /** Optional source note / assignment to reference. */
  sourceNoteId?: string;
  sourceAssignmentId?: string;
  /** Plan IR produced by the Creator agent. */
  plan: PlanIR;
  /** Human-readable title; may be auto-derived. */
  title: string;
  /** Per-request client hints (e.g. page size, theme). */
  options?: Record<string, unknown>;
}

export interface PlanIR {
  /** Top-level format-shaped document. */
  format: Format;
  /** Title (separate from request title for clarity). */
  title?: string;
  /** Generic blocks; adapters normalise. */
  blocks: PlanBlock[];
  /** Format-specific sub-structures, e.g. slides[], sheets[]. */
  slides?: SlideBlock[];
  sheets?: SheetBlock[];
  cells?: NotebookCell[];
  entries?: ZipEntry[];
  meta?: Record<string, unknown>;
}

export type PlanBlock =
  | { type: "heading"; level: 1|2|3|4|5|6; text: string }
  | { type: "paragraph"; text: string }
  | { type: "list"; ordered: boolean; items: string[] }
  | { type: "code"; language: string; text: string }
  | { type: "table"; rows: string[][] }
  | { type: "callout"; tone: "info"|"warn"|"success"; text: string }
  | { type: "mermaid"; source: string };

export interface SlideBlock {
  title: string;
  bullets: string[];
  notes?: string;
}

export interface SheetBlock {
  name: string;
  header: string[];
  rows: string[][];
}

export interface NotebookCell {
  cell_type: "code" | "markdown" | "raw";
  source: string;          // joined lines per nbformat
  metadata?: Record<string, unknown>;
  outputs?: unknown[];     // empty in v1; never executed
  execution_count?: number | null;
}

export interface ZipEntry {
  path: string;            // e.g. "report.md"
  content: Buffer | string;
}

export interface ArtifactResult {
  /** Storage key in the BlobStore. */
  storageKey: string;
  /** Detected format; must match the capability. */
  format: Format;
  mimeType: Mime;
  extension: string;
  size: number;
  checksumSha256: string;
  /** Wall-clock duration of the adapter call. */
  durationMs: number;
  /** Adapter-emitted preview descriptor (e.g. first 1 KB text). */
  preview?: PreviewDescriptor;
}

export interface ValidationResult {
  ok: boolean;
  /** Format-specific structural details; always present even on success. */
  details: Record<string, unknown>;
  /** Human-readable errors, if any. */
  errors?: string[];
}

export interface PreviewDescriptor {
  kind: "text" | "html" | "json" | "image" | "pdf" | "iframe" | "none";
  /** Inline payload for `text`/`json`/`image` (base64). */
  body?: string;
  /** URL of an already-stored preview artefact (e.g. PDF page 1 PNG). */
  url?: string;
  /** For `iframe`, an absolute URL to the signed download route. */
  downloadUrl?: string;
  /** Max bytes used to build this preview. */
  maxBytes: number;
}

export interface AdapterContext {
  /** Pre-allocated temp dir for this run. Cleaned every 60 s. */
  tmpDir: string;
  /** Storage client for any auxiliary artefacts (preview PNGs). */
  blob: BlobStore;
  /** Pino-bound logger. */
  log: import("pino").Logger;
  /** Wall-clock budget. Adapter must abort if exceeded. */
  deadlineMs: number;
  /** Cancellation signal. */
  signal: AbortSignal;
  /** Redaction helpers (see 05). */
  redact: (s: string) => string;
}
```

### 3.2 `ArtifactAdapter` interface

```ts
// File: src/lib/artifact/adapter.ts

export interface ArtifactAdapter {
  /** Stable name for logs and metrics. */
  readonly name: string;
  /** Capability id; matches `CapabilityRegistry`. */
  readonly capabilityId: CapabilityId;
  /** Format produced. */
  readonly format: Format;
  /** Output MIME; checked against the registry. */
  readonly mimeType: string;
  /** Output file extension including the leading dot. */
  readonly extension: string;

  /** Fast, pure predicate for orchestrator routing. */
  canHandle(req: ArtifactRequest): boolean;

  /** Generate the artifact. Must be side-effect-free outside `ctx.tmpDir`. */
  generate(req: ArtifactRequest, ctx: AdapterContext):
    Promise<ArtifactResult>;

  /** Validate a buffer produced by `generate` (or reloaded from storage). */
  validate(buf: Buffer): Promise<ValidationResult>;

  /** Best-effort preview descriptor; may return `null` to skip preview. */
  preview(buf: Buffer, ctx: AdapterContext):
    Promise<PreviewDescriptor | null>;
}
```

Implementations live in `src/lib/artifact/adapters/<name>.ts`. The
registry, routing, and capability registration are in
`14_PLUGIN_AND_CAPABILITY_SYSTEM.md §4`.

### 3.3 `GenerationOrchestrator`

```ts
// File: src/lib/artifact/orchestrator.ts
// Pseudo-implementation. Real code lives in the worker.

import { Queue, Worker } from "bullmq";
import { ulid } from "ulid";
import { createHash } from "node:crypto";
import { createReadStream } from "node:fs";

export class GenerationOrchestrator {
  constructor(
    private registry: CapabilityRegistry,
    private queue: Queue,
    private store: BlobStore,
    private audit: AuditWriter,
  ) {}

  /** Idempotent: same `idempotencyKey` returns the existing artifact. */
  async enqueue(req: ArtifactRequest): Promise<{ jobId: string; artifactId: string }> {
    const existing = await this.audit.findByIdempotencyKey(
      req.ownerId, req.idempotencyKey,
    );
    if (existing) return { jobId: existing.jobId, artifactId: existing.id };

    const artifactId = ulid();
    const jobId = await this.queue.add("generate", { req, artifactId }, {
      attempts: 2,                 // 1 retry, per §9
      backoff: { type: "exponential", delay: 1_500 },
      removeOnComplete: 1_000,
      removeOnFail: 1_000,
    });
    return { jobId: String(jobId), artifactId };
  }

  /** Worker entry point. */
  async runJob(payload: { req: ArtifactRequest; artifactId: string }) {
    const { req, artifactId } = payload;
    const adapter = this.registry.pickAdapter(req);
    if (!adapter) throw new Error("no adapter for capability");

    const start = Date.now();
    const buf = await adapter.generate(req, /* ctx with deadlineMs, etc. */);
    const validation = await adapter.validate(buf);
    if (!validation.ok) throw new ValidationError(validation.errors);

    const checksum = createHash("sha256").update(buf).digest("hex");
    const storageKey = `artifacts/${req.ownerId}/${artifactId}${adapter.extension}`;
    await this.store.put(storageKey, buf, adapter.mimeType);

    const row = await this.audit.write({
      id: artifactId,
      ownerId: req.ownerId,
      title: req.title,
      format: adapter.format,
      mimeType: adapter.mimeType,
      extension: adapter.extension,
      size: buf.length,
      checksumSha256: checksum,
      sourcePromptHash: hashPrompt(req),
      sourceRequestId: req.idempotencyKey,
      capabilityId: req.capabilityId,
      agentRunId: req.options?.agentRunId,
      status: "ready",
      version: 1,
      storageKey,
      createdAt: new Date(),
      updatedAt: new Date(),
    });

    return row;
  }
}
```

The orchestrator is the only place that:

1. Picks the adapter (`registry.pickAdapter`).
2. Runs generation under a deadline and an `AbortSignal`.
3. Validates the buffer.
4. Stores the buffer via the `BlobStore` interface.
5. Writes the `Artifact` row and the `AgentRun` row.

The HTTP layer (`/api/artifacts`) only knows the orchestrator; it
never touches an adapter directly. This keeps preview, download,
and queue progression consistent regardless of which format is
generated.

## 4. Adapter contracts

Each P0 adapter has a one-paragraph contract. The library name and
version are the *default*; a capability may be replaced at runtime
via the registry, but the contract below is the public surface.

### 4.1 `MarkdownAdapter` — `cap.md`

- **Library:** none (string assembly).
- **Validation:** UTF-8 round-trip + no `<script>` substrings.
- **Preview:** in-iframe via the same GFM→HTML pipeline the note
  editor uses (kept in sync by sharing a helper).
- Source: built-in; no third-party dep.

### 4.2 `HtmlAdapter` — `cap.html`

- **Library:** `dompurify` v3.2 + `jsdom` v25 (server-side sanitise).
- **Validation:** UTF-8, doctype present, no `<script>` referencing
  remote URLs.
- **Preview:** iframe with `sandbox="allow-same-origin"` and a CSP
  of `default-src 'none'; img-src data:; style-src 'unsafe-inline'`.
- Source: `dompurify` v3.2 docs, checked 2026-10-20
  (https://github.com/cure53/DOMPurify).

### 4.3 `PdfAdapter` — `cap.pdf`

- **Library:** `pdfkit` v0.16 (server-side streaming).
- **Validation:** magic check (`%PDF-`), page count via
  `pdf-parse` v1.1, first paragraph text extraction.
- **Preview:** in-iframe with `Content-Type: application/pdf` and a
  CSP of `default-src 'none'; plugin-types application/pdf`.
- Source: `pdfkit` v0.16 docs, checked 2026-10-20
  (http://pdfkit.org/).
- Source: `pdf-parse` v1.1 docs, checked 2026-10-20
  (https://www.npmjs.com/package/pdf-parse).

### 4.4 `DocxAdapter` — `cap.docx`

- **Library:** `docx` v9.5 (the `dolanmiu/docx` npm package).
- **Validation:** unzip → parse `word/document.xml` → paragraph
  count ≥ 1; `docProps/core.xml` present.
- **Preview:** force-download; the UI offers a "preview as PDF"
  button that calls a separate `docx → pdf` shim only when
  available (out of v1 scope, marked as a P1 in §2.3).
- Source: `docx` v9.5 docs, checked 2026-10-20
  (https://docx.js.org/).

### 4.5 `PptxAdapter` — `cap.pptx`

- **Library:** `pptxgenjs` v3.12.
- **Validation:** unzip → parse `ppt/presentation.xml` → count of
  `p:sldId` ≥ 1; `ppt/presentation.xml.rels` present.
- **Preview:** force-download; thumbnailing is P1.
- Source: `pptxgenjs` v3.12 docs, checked 2026-10-20
  (https://gitbrent.github.io/PptxGenJS/).

### 4.6 `XlsxAdapter` — `cap.xlsx`

- **Library:** `exceljs` v4.4.
- **Validation:** unzip → parse `xl/workbook.xml` → `sheet`
  elements ≥ 1; `xl/sharedStrings.xml` or inline strings present.
- **Preview:** force-download; a separate `?preview=csv` query
  returns the first sheet as CSV via the same adapter's
  `toCsv` helper.
- Source: `exceljs` v4.4 docs, checked 2026-10-20
  (https://github.com/exceljs/exceljs).

### 4.7 `CsvAdapter` — `cap.csv`

- **Library:** `csv` v6 (the standard library, both `csv-parse`
  and `csv-stringify`).
- **Validation:** round-trip parse → write → parse byte-equal;
  header count matches first-row cell count.
- **Preview:** inline table (max 200 rows, max 50 cols).
- Source: `csv` v6 docs, checked 2026-10-20
  (https://csv.js.org/).

### 4.8 `JsonAdapter` — `cap.json`

- **Library:** none (native `JSON.parse`/`JSON.stringify`).
- **Validation:** `JSON.parse` round-trip; `Object.hasOwn` is used
  to prevent prototype-pollution via `__proto__` keys (the
  replacer function strips them).
- **Preview:** inline tree (truncated to 5,000 nodes).

### 4.9 `IpynbAdapter` — `cap.ipynb`

- **Library:** none in v1 (hand-built per `nbformat` 4.5 schema);
  optional `jupyter nbformat.validate` if Python is on the worker.
- **Validation:** `JSON.parse`; root has `nbformat ≥ 4`, `cells`
  array; each cell's `cell_type ∈ {code, markdown, raw}`; each
  cell's `source` is a string or string[]; outputs is an array
  (always `[]` in v1, never executed).
- **Preview:** inline render of `markdown` cells (sanitised) and
  collapsed `code` cells; `raw` cells hidden behind a toggle.
- Source: `nbformat` 4.5 schema, checked 2026-10-20
  (https://nbformat.readthedocs.io/en/latest/format_description.html).

### 4.10 `PythonAdapter` — `cap.py`

- **Library:** none (string assembly).
- **Validation:** `python3 -m py_compile` if `python3` is on the
  worker; else a length + ASCII + shebang check.
- **Preview:** `text/plain` with line numbers; max 1,000 lines.
- **Execution:** never, in v1 (§10).

### 4.11 `JavaScriptAdapter` — `cap.js`

- **Library:** none.
- **Validation:** `node --check` (parse-only; no execution).
- **Preview:** `text/plain`; max 1,000 lines.
- **Execution:** never, in v1.

### 4.12 `TypeScriptAdapter` — `cap.ts`

- **Library:** optional `typescript` v5.6 for `tsc --noEmit`.
- **Validation:** if `tsc` is present, parse + type-check against
  ambient `lib` only (no project); else a parse via `@swc/wasm`
  fallback, or just `node --check` on the transpiled output if a
  Babel-style transform is present (worker decides once at boot).
- **Preview:** `text/plain`; max 1,000 lines.
- **Execution:** never, in v1.

### 4.13 `SqlAdapter` — `cap.sql`

- **Library:** none.
- **Validation:** split on `;` (with quoting-aware splitter), allow
  only statement types `SELECT`, `INSERT`, `UPDATE`, `DELETE`,
  `CREATE TABLE`, `CREATE VIEW`, `CREATE INDEX`, `DROP TABLE`,
  `DROP VIEW`, `DROP INDEX`. Anything else is rejected with a
  list of offending statements.
- **Preview:** `text/plain`; max 1,000 lines.
- **Execution:** never, in v1.

### 4.14 `ZipAdapter` — `cap.zip`

- **Library:** `archiver` v7.
- **Validation:** `yauzl` v3.2 integrity check (no CRC errors),
  uncompressed total size ≤ 50 MB, ratio per file ≤ 100 (zip-bomb
  guard).
- **Preview:** file list only; no extraction in the UI.
- Source: `archiver` v7 docs, checked 2026-10-20
  (https://github.com/archiverjs/node-archiver).
- Source: `yauzl` v3.2 docs, checked 2026-10-20
  (https://github.com/thejoshwolfe/yauzl).

### 4.15 `MermaidAdapter` — `cap.mermaid`

- **Library:** `@mermaid-js/mermaid-cli` v11 (`mmdc`).
- **Validation:** XML parse; root `<svg>`; ≥ 1 `<g>` group; byte
  size in [1 KB, 5 MB].
- **Preview:** inline `<img src="data:image/svg+xml;base64,...">` or
  direct SVG embed (CSP allows `data:` for `image/svg+xml`).
- System dep: headless Chromium via Puppeteer in the worker image.
- Source: `@mermaid-js/mermaid-cli` v11 docs, checked 2026-10-20
  (https://github.com/mermaid-js/mermaid-cli).

### 4.16 `SvgAdapter` — `cap.svg`

- **Library:** none (string assembly with a tiny layout helper).
- **Validation:** XML parse; root `<svg>`; no `<script>`; no
  `on*` attributes.
- **Preview:** inline embed.
- Source: `xmldom` v0.9 used by validator, checked 2026-10-20
  (https://github.com/xmldom/xmldom).

## 5. Lifecycle state machine

### 5.1 States

| State | Meaning | Owner | Allowed transitions |
| --- | --- | --- | --- |
| `requested` | Request enqueued; no worker touched it yet. | queue | `planned`, `failed` |
| `planned` | Creator agent produced a `PlanIR`; about to dispatch. | orchestrator | `generating`, `failed` |
| `generating` | An adapter is producing bytes. | worker | `validating`, `failed`, `cancelled` |
| `validating` | `validate(buf)` running. | worker | `ready`, `failed` |
| `ready` | Stored; downloadable. | storage | `revised`, `exported`, `deleted` |
| `failed` | Terminal error. | queue | `requested` (only if retry allowed) |
| `cancelled` | User aborted before `ready`. | user | `deleted` |
| `revised` | A new version of the same artifact exists; this row is version N+1. | orchestrator | `ready` (after store) |
| `versioned` | A row that has been superseded by a newer version; retained for history. | storage | `exported`, `deleted` |
| `exported` | User downloaded at least once in this row's lifetime. | client | `deleted` |
| `deleted` | Soft-deleted; hard-deleted after 30 days. | sweeper | terminal |

`requested` and `planned` may be merged in v1 if latency budget
allows; they are kept separate here so we can tell apart
"queued behind a slow job" from "AI still planning" in the UI.

### 5.2 Mermaid diagram

```mermaid
stateDiagram-v2
    [*] --> requested
    requested --> planned: Creator agent produced PlanIR
    requested --> failed: planner error
    planned --> generating: adapter picked
    planned --> failed: no adapter / no quota
    generating --> validating: bytes produced
    generating --> failed: deadline / uncaught error
    generating --> cancelled: user aborts
    validating --> ready: structural checks pass
    validating --> failed: validation failed
    failed --> requested: retry (1x, exponential backoff)
    cancelled --> deleted: user confirms
    ready --> revised: same idempotencyKey resubmitted with new plan
    revised --> ready: new version stored, v=N+1
    ready --> versioned: superseded by revised
    versioned --> exported
    versioned --> deleted
    ready --> exported
    ready --> deleted
    exported --> deleted
    deleted --> [*]
```

### 5.3 Cancellation points

The user can cancel a generation at three points:

1. **`requested` / `planned`** — cheap; the queue removes the job
   before any worker picks it up. The `Artifact` row never appears.
2. **`generating`** — the worker checks `ctx.signal.aborted` at
   every block boundary. The current block completes, the buffer
   is discarded, and the row moves to `cancelled`.
3. **`validating`** — same; validation is sub-second, so this is
   rare. If abort arrives mid-validation, the row is `cancelled`
   and no `ready` row is written.

After `ready`, the only user actions are download, supersede, or
delete. There is no "cancel a finished download" state.

### 5.4 Idempotency key

- The client supplies a `idempotencyKey` (ULID) per logical request.
- Two requests with the same `(ownerId, idempotencyKey)` pair map
  to the same `Artifact.id` and the same `version`. The second
  request is a no-op if the first is `ready`, or a re-attempt if
  the first is `failed`.
- If the second request carries a *new* `PlanIR`, the orchestrator
  treats it as a `revised` row: the original `Artifact` becomes
  `versioned`, a new row with `version = v+1` is created, and
  the storage key changes (`.../<id>_v<n>.<ext>`).
- `idempotencyKey` is exposed in the `sourceRequestId` column for
  traceability (§6).

## 6. Storage metadata

Every row in the `Artifact` table (see 04 for the column-level
schema) carries the following metadata. The list is exhaustive for
v1; no field may be added without a registry-version bump.

| Field | Type | Notes |
| --- | --- | --- |
| `id` | ULID | Primary key. |
| `ownerId` | ULID → `User.id` | Owner; immutable. |
| `title` | string (≤ 200) | Human-readable; may be edited. |
| `format` | `Format` enum | Matches adapter. |
| `mimeType` | string | e.g. `application/pdf`. |
| `extension` | string | e.g. `.pdf`; always with leading dot. |
| `size` | int (bytes) | Final stored size. |
| `checksumSha256` | hex(64) | Of the final buffer. |
| `sourcePromptHash` | hex(64) | SHA-256 of the redacted prompt. |
| `sourceRequestId` | ULID | The client's `idempotencyKey`. |
| `capabilityId` | `CapabilityId` | The adapter that produced it. |
| `agentRunId?` | ULID → `AgentRun.id` | Set if produced via an AI agent. |
| `status` | enum | One of the lifecycle states (§5.1). |
| `version` | int (≥ 1) | 1 for first version; incremented on `revised`. |
| `storageKey` | string | Opaque key into the `BlobStore`. |
| `createdAt` | timestamptz | UTC. |
| `updatedAt` | timestamptz | UTC. |

Cross-link: the column-level schema (types, indexes, constraints)
lives in `04_DATA_MODEL_AND_API.md` §3 ("Artifact entity"). This
section is the *semantic* contract; 04 is the *physical* contract.

Indexes (defined in 04):

- `UNIQUE (ownerId, sourceRequestId, version)` — prevents duplicate
  versions; lets the orchestrator answer "does this idempotency key
  exist for this owner" with one lookup.
- `(ownerId, createdAt DESC)` — drives the "recent artifacts" panel.
- `(ownerId, format)` — drives the "show my PDFs" filter in the
  upcoming view.
- `(status)` partial index on rows in `ready` — only those need
  fast listing.

The `BlobStore` interface is defined in 03 (`BlobStore.put`,
`BlobStore.getStream`, `BlobStore.delete`). The `storageKey` is
**opaque** to clients; download URLs are signed per-request and
last 5 minutes (§7).

## 7. Preview & download

### 7.1 Per-format preview policy

| Format | Policy | Mechanism |
| --- | --- | --- |
| `md` | inline render in iframe with `sandbox="allow-same-origin"` | GFM→HTML via shared helper; same as note editor. |
| `html` | iframe with strict CSP and `sandbox` (no `allow-scripts`) | CSP `default-src 'none'; img-src data:; style-src 'unsafe-inline'`. |
| `pdf` | iframe with `Content-Type: application/pdf`, `sandbox="allow-same-origin"`, CSP `default-src 'none'; plugin-types application/pdf` | The download route streams the stored buffer with the correct `Content-Type`. |
| `svg`, `mermaid.svg` | inline `<svg>` embed inside a sanitised wrapper | Inline embed only after a CSP that allows `data:` for `image/svg+xml` and forbids scripts. |
| `json` | inline tree view, max 5,000 nodes | Renderer truncates; no eval. |
| `csv`, `tsv` | inline table, max 200 rows × 50 cols | No download needed. |
| `code` (`.py`, `.js`, `.ts`, `.sql`, `.sh`) | `text/plain` block with line numbers | No syntax highlighting in v1 (P1). |
| `.ipynb` | inline list of cells; markdown rendered (sanitised); code shown as `text/plain` | No execution; outputs are always `[]` in v1. |
| `docx`, `pptx`, `xlsx`, `zip` | **force-download** | A button in the preview pane opens the signed download URL. |

For `docx`/`pptx`/`xlsx`, the preview pane shows a "this format
opens in Word / Keynote / Excel" hint and a download button. A
server-side `libreoffice` headless conversion to PDF is *not* in
v1; it is documented as a P1 candidate in §2.3.

### 7.2 Download route

```
GET /api/artifacts/:id/download
  -> verify session
  -> load artifact row, check ownerId === session.userId
  -> if !ready: 409 Conflict
  -> storageKey -> signed URL or stream
  -> Content-Type: row.mimeType
  -> Content-Disposition: attachment; filename="<title><ext>"
  -> stream from BlobStore.getStream(storageKey)
  -> write audit row "downloaded"
```

Hard rules:

1. **Ownership is always checked** against the session, not against
   a path or query parameter. Cross-tenant access is a release
   blocker (06 §NFR-6).
2. **Streaming from storage, not from disk.** The route does not
   accept a `path` query parameter; it accepts only an `id`. The
   server resolves `id → storageKey` and asks `BlobStore.getStream`
   to stream. Disk-path concatenation is forbidden by `08`
   (playbook rule "no path joins").
3. **Filename is server-derived** from the row's `title` plus
   `extension`, both already validated. The client cannot inject
   a filename.
4. **Signed URLs are short-lived (5 min)** and only used when the
   preview is delivered as a same-origin URL (PDF, SVG). For
   force-download formats, the route is the source of truth.

## 8. Structural validation per format

The bar for "ready" is that the file is a *real* file. We do not
trust "it opened in Word once on the engineer's laptop" — we run a
concrete, programmatic structural check. The list is the test
contract for `15_GENERATION_AND_PLUGIN_TEST_MATRIX.md §2`.

### 8.1 Common checks (run for all formats)

- `size > 0` and `size ≤ 10 MB` (or 50 MB for ZIP; see matrix).
- `checksumSha256` is computed and stored.
- `mimeType` matches the buffer's first bytes (the
  `file-type` v19 library is used; see
  https://www.npmjs.com/package/file-type, checked 2026-10-20).

### 8.2 Per-format checks

- **MD**: UTF-8 round-trip; the byte sequence `<script` does not
  appear (we never embed raw HTML server-side).
- **HTML**: doctype is `<!doctype html>` or `<!DOCTYPE html>`;
  every `<a href="…">` is either relative or starts with
  `https://`; no `<script src="http://…">` (CSP also enforces
  this at preview time).
- **PDF**: first 4 bytes are `%PDF`; `pdf-parse` returns a
  positive page count; the extracted first paragraph text is
  non-empty and shorter than 2,000 characters (sanity).
- **DOCX**: unzip; `word/document.xml` exists; root `<w:document>`
  has at least one `<w:p>`; `docProps/core.xml` exists; total
  uncompressed size ≤ 20 MB.
- **PPTX**: unzip; `ppt/presentation.xml` exists; root
  `<p:presentation>` has at least one `p:sldId` child.
- **XLSX**: unzip; `xl/workbook.xml` exists; root `<workbook>`
  has at least one `<sheet>`; for every cell whose value starts
  with `=`, `+`, `-`, or `@`, the cell `t` (type) is forced to
  `inlineStr` and the value is prefixed with `'` (formula
  injection guard).
- **CSV**: `csv-parse` round-trip succeeds; first row's cell count
  matches the header row; row count > 0 unless the plan
  explicitly requested an empty file.
- **JSON**: `JSON.parse(buf)` succeeds; if the plan declared a
  `meta.schemaId`, `ajv` v8 validates against the schema and the
  result is included in the `details` map.
  Source: `ajv` v8 docs, checked 2026-10-20
  (https://ajv.js.org/).
- **NDJSON**: `buf.toString('utf8').split('\n')` produces lines;
  every non-empty line `JSON.parse`s; trailing newline tolerated.
- **`.ipynb`**: `JSON.parse`; `nbformat ≥ 4`; `nbformat_minor`
  is a number; `cells` is an array; each cell has
  `cell_type ∈ {code, markdown, raw}`; each cell's `source` is
  a string or a string[] (joined per nbformat rules); `outputs`
  is an array (always `[]` in v1); if `python3 + jupyter_core` are
  on the worker, `jupyter nbformat.validate(path)` returns 0.
- **`.py`**: if `python3` is on the worker, `python3 -m py_compile`
  exits 0; else the file is non-empty, starts with optional
  shebang then a printable-ASCII run, and the last byte is `\n`.
- **`.js`**: `node --check` exits 0 (parse-only; no execution).
- **`.ts`**: if `tsc` is on the worker, `tsc --noEmit --target es2022 --module nodenext --allowJs --skipLibCheck path.ts`
  exits 0; else `@swc/wasm` parse succeeds; else fall back to a
  "looks like TS" regex check and mark the row with
  `validation.warnings += ["tsc not available; used heuristic"]`.
- **`.sql`**: statement splitter yields ≥ 1 statement; every
  statement's first keyword is in the allow-list (§4.13); no
  semicolon inside string literals (the splitter is quoting-aware).
- **`.sh`**: `bash -n` exits 0 (parse-only; no execution).
- **SVG**: `xmldom` parses the document; root is `<svg>`; no
  `<script>`; no `on*` attribute on any element; the `viewBox`
  attribute is present.
- **Mermaid SVG**: same as SVG, plus the `<svg>` contains at
  least one `<g>` and the byte size is in `[1 KB, 5 MB]`.
- **ZIP**: `yauzl.open` succeeds; iterating every entry reports
  no CRC errors; total uncompressed size ≤ 50 MB; per-file
  ratio `uncompressed / compressed ≤ 100`; the file count ≤
  1,000.

All checks write their results into `ValidationResult.details`,
which is persisted on the `Artifact` row (`validation_details` JSONB
column, defined in 04). That column is what the test matrix (`15`)
asserts against.

## 9. Quotas and abuse controls

Quotas are enforced by the worker before generation, by the HTTP
layer before enqueue, and by the sweeper after deletion.

| Quota | Value | Where enforced |
| --- | --- | --- |
| Artifacts per user per day | **50** | HTTP layer (`/api/artifacts` POST) and worker |
| Total artifact bytes per user | **100 MB** | HTTP layer + worker |
| Single artifact size | **10 MB** (50 MB for ZIP) | Adapter, at `validate` |
| Generation timeout (documents) | **60 s** | Orchestrator `deadlineMs` |
| Generation timeout (notebooks) | **180 s** | Orchestrator `deadlineMs` |
| Generation timeout (Mermaid) | **30 s** | Orchestrator `deadlineMs` |
| Retries | **1** (i.e. 2 attempts total) | BullMQ `attempts: 2` |
| Backoff | **exponential**, base 1.5 s | BullMQ `backoff` |
| Temp dir cleanup | every **60 s** | Worker-side sweeper |
| Tmp dir per-job cap | **50 MB** | Adapter context |
| Worker CPU per job | **2 vCPU·s** (measured) | Adapter context, advisory |
| Worker memory per job | **512 MB RSS** | Adapter context, advisory |

Rules:

1. The HTTP layer returns `429 Too Many Requests` (with
   `Retry-After`) when the user has hit the daily count. The body
   is plain JSON: `{ "code": "QUOTA_EXCEEDED", "resetAt": "..." }`.
2. The worker re-checks the count after dequeue to close the
   race where two requests pass the HTTP check at the same time.
3. The retry policy is "1 retry with exponential backoff" — a
   second transient failure becomes `failed` and the user must
   resubmit. We do not retry past two attempts.
4. The temp dir is wiped by a single `setInterval` sweeper in the
   worker; the per-job `tmpDir` is created with
   `fs.mkdtemp(os.tmpdir() + '/cogstone-')` and `rm -rf`'d in a
   `finally`.
5. The total-bytes quota is the **stored** size, not the
   in-memory size, so the worker can't bypass it.
6. AI calls (Creator agent) are double-bounded: the orchestrator's
   deadline **and** the `AIProvider` per-call timeout (see 05).
7. `idempotencyKey` collisions across users are impossible because
   the unique key is `(ownerId, sourceRequestId, version)`.

## 10. Sandbox boundary (v1.1 contract)

**v1 ships without notebook or code execution.** The contract below
locks the shape v1.1 must satisfy. Departing from it requires a
new entry in `09_DECISIONS_AND_ASSUMPTIONS.md`.

### 10.1 What "sandbox" means here

A sandboxed subprocess per execution request. One process, one
user, one job. No network, no filesystem persistence, no
secrets, no nested execution.

### 10.2 Resource caps (per execution)

| Cap | Default | Why |
| --- | --- | --- |
| Wall time | **60 s** for code, **300 s** for notebooks | Long enough for a small script; short enough to bound cost. |
| CPU time | **30 s** | Prevents a tight loop from eating the wall budget. |
| RSS memory | **512 MB** | Enough for pandas on a small CSV; not enough for "real" training. |
| Output bytes | **10 MB** | Truncated at this size; the cell is marked `outputs_truncated: true`. |
| Open file descriptors | **64** | Generous for a notebook; tight enough to detect leaks. |
| Processes / threads | **64** | Symmetric with the FD cap. |

### 10.3 Filesystem

- **tmpfs only.** The working directory is a 256 MB tmpfs mounted
  at `/sandbox/<jobId>`. Writes are lost when the process exits.
- **No host mounts.** `/`, `/etc`, `/home`, `/var` are not visible.
- **No secrets mounted.** The worker does not pass env vars other
  than a per-job `JOB_ID` and the cell source.
- **Cell-local state only.** A cell cannot read another cell's
  filesystem; cells share a single tmpfs but each cell's writes
  are visible to subsequent cells in the same run.

### 10.4 Network

- **No network by default.** All outbound sockets are blocked at
  the seccomp / nsswitch level. The user may opt in *per
  notebook* to a domain allow-list, persisted on the `Artifact`
  row as `networkPolicy.allowDomains`. Anything outside the
  allow-list is blocked.

### 10.5 Approval

- **Explicit user approval is required before the first execution.**
  The UI shows a panel:
  > "This notebook will run in a sandbox. Network is off. No
  > files are saved. Outputs are capped at 10 MB. By clicking
  > 'Run', you accept that any output is your responsibility to
  > review."
  The approval is per-`Artifact` and per-session; subsequent runs
  on the same artifact do not re-prompt.
- **Per-cell re-approval is required for `raw` cells** (in v1.1+).
  In v1 all cells are untrusted code; approval is whole-notebook.

### 10.6 Cleanup

- **Process cleanup on exit.** The runtime reaps the subprocess
  group on `signal.aborted`, on `deadlineMs` expiry, and on
  worker shutdown. A child that ignores SIGTERM is sent SIGKILL
  after 5 s.
- **Tmpfs cleanup on exit.** The tmpfs is unmounted; the job
  directory is removed.
- **Resource accounting.** CPU, memory, wall time, output bytes
  are recorded on the `AgentRun` row.

### 10.7 What v1.1 explicitly does **not** ship

- GPU execution.
- Distributed / multi-host execution.
- Persistent user-controllable environments.
- Outbound network to anything outside an explicit per-notebook
  allow-list.
- Mounting user-provided files outside the sandbox.
- Hot-reloading the runtime (PyPI / npm install inside the
  sandbox). Packages are pinned at worker-image build time.

This contract is the v1.1 acceptance test for the "Run" button.
The acceptance test is a Playwright scenario in
`15_GENERATION_AND_PLUGIN_TEST_MATRIX.md §4`.

## 11. Sample user journeys

Three end-to-end scenarios. Each is the smallest realistic trip
through the orchestrator, the HTTP layer, and the UI.

### 11.1 "Turn this assignment brief into a DOCX report outline."

- **Input shape.** A note with the brief text. The user clicks
  "Create…" and types: *"Turn this brief into a DOCX report
  outline with three sections."* The plan UI shows the chosen
  format (`DOCX`), the inferred title, and a "Generate" button.
- **Plan output.** Creator agent returns a `PlanIR` with
  `format: "docx"`, `title: "CS 101 — Problem Set Outline"`,
  `blocks: [heading × 3, paragraph × 3, list × 3]`. The plan is
  shown to the user with an "Edit" affordance.
- **Generator pick.** Orchestrator maps `format: "docx"` →
  `DocxAdapter` (`cap.docx`). The adapter is `registered: true`
  in the `CapabilityRegistry`.
- **Validation result.** `validate(buf)` returns
  `{ ok: true, details: { paragraphs: 12, sections: 3, coreXmlPresent: true } }`.
  The row is `ready`.
- **Preview behavior.** The preview pane shows a "this file opens
  in Word, Pages, or Google Docs" hint with a download button.
  Inline preview is not available.
- **Download URL.** `GET /api/artifacts/<id>/download`, returning
  `application/vnd.openxmlformats-officedocument.wordprocessingml.document`
  with `Content-Disposition: attachment; filename="CS 101 — Problem Set Outline.docx"`.
- **Failure mode.** If `validate` returns `ok: false` (e.g.
  `word/document.xml` missing), the row moves to `failed`, the
  user sees a calm "this didn't finish; try again or change the
  plan" message, and a 1-retry exponential backoff has already
  been attempted. The plan is preserved so the user can re-run
  without re-typing.

### 11.2 "Create a Jupyter notebook for this dataset."

- **Input shape.** A note describing a dataset (or an attached
  CSV). The user clicks "Create…" and picks "Jupyter notebook".
  The plan UI shows the inferred cells: an intro markdown cell,
  a `pandas.read_csv` cell, a `df.head()` cell, and a closing
  markdown cell.
- **Plan output.** `PlanIR` with
  `format: "ipynb"`, `cells: [markdown, code, code, markdown]`,
  `meta.pythonVersion: "3.12"`, `meta.kernel: "python3"`.
- **Generator pick.** `IpynbAdapter` (`cap.ipynb`).
- **Validation result.** `JSON.parse` succeeds;
  `nbformat === 4`; cells are well-formed;
  `jupyter nbformat.validate` returns 0 (worker has Python). The
  row is `ready`.
- **Preview behavior.** Inline cell-by-cell: markdown cells
  rendered (sanitised), code cells shown as `text/plain` with
  line numbers. A "Download .ipynb" button is also visible. **No
  "Run" button** in v1; the §10 contract is shown as an info
  tooltip ("Running notebooks is coming in v1.1").
- **Download URL.** Same `/api/artifacts/<id>/download` route.
- **Failure mode.** If `nbformat.validate` returns non-zero, the
  row is `failed` with a `validation.errors` entry pointing to
  the offending cell index. The plan is preserved; the user can
  edit the cell and re-run.

### 11.3 "Export these notes as a single PDF."

- **Input shape.** The user selects three notes in the
  "Recent notes" panel, clicks "Create…", and picks "PDF" with
  the hint "combine all selected". The plan UI shows the inferred
  document: title page → 3 sections (one per note) → table of
  contents.
- **Plan output.** `PlanIR` with `format: "pdf"`,
  `blocks: [heading, ..., page-break, heading, ...]`,
  `meta.pageSize: "A4"`, `meta.font: "Inter"`.
- **Generator pick.** `PdfAdapter` (`cap.pdf`).
- **Validation result.** `%PDF-` magic present; `pdf-parse`
  reports 6 pages; first paragraph text extracted and
  non-empty. The row is `ready`.
- **Preview behavior.** Inline iframe with `Content-Type:
  application/pdf` and the strict CSP from §7. The user can flip
  pages inside the preview; the download button offers a
  printable version.
- **Download URL.** Same route. Filename is
  `CS 101 — Week 5 Notes.pdf`.
- **Failure mode.** If `pdf-parse` reports 0 pages or the
  extracted text is empty, the row is `failed`; the plan UI shows
  the offending section ("Section 2 was empty; add a heading or
  paragraph").

## 12. Future deep-agent tier contract

The "deep agent" tier is a multi-step planner that can call
generators, search notes, read a note's body, and compose a plan
across multiple turns. **It is not built in v1**; this section
locks the contract so we don't paint ourselves into a corner.

### 12.1 Inputs

```ts
interface DeepAgentRequest {
  ownerId: string;
  /** The student's free-text goal. */
  goal: string;
  /** Hard constraints, e.g. "no more than 8 pages". */
  constraints?: Record<string, unknown>;
  /** Optional context the user explicitly attached. */
  attachments?: { noteId?: string; assignmentId?: string }[];
  /** Budget: max generator calls, max wall time. */
  budget: {
    maxGeneratorCalls: number;   // default 5
    maxToolCalls: number;         // default 20
    wallTimeMs: number;           // default 180_000
  };
}
```

### 12.2 Outputs

```ts
interface DeepAgentResult {
  /** The final artifact, or `null` if the planner ended without one. */
  artifact?: { id: string; storageKey: string; format: Format };
  /** The plan that was actually executed; same shape as PlanIR. */
  executedPlan: PlanIR;
  /** Ordered trace of every tool call. */
  trace: AgentTraceEntry[];
  /** Wall time used. */
  wallTimeMs: number;
}

type AgentTraceEntry =
  | { kind: "llm"; prompt: string; completion: string; tokensIn: number; tokensOut: number; at: number }
  | { kind: "tool"; tool: "search"|"readNote"|"listAssignments"|"generate"|"validate"|"preview"; args: unknown; result: unknown; at: number }
  | { kind: "decision"; note: string; at: number };
```

### 12.3 Sequence (one possible multi-step planner)

```mermaid
sequenceDiagram
    participant U as User
    participant API as /api/agent/deep
    participant O as Orchestrator
    participant L as LLM (planner)
    participant T as Tools
    participant S as BlobStore
    participant DB as Postgres

    U->>API: DeepAgentRequest{goal, budget}
    API->>DB: insert AgentRun (status=running)
    API->>O: enqueue deep-agent job
    O->>L: system prompt + goal + tools
    loop until L returns "final" or budget exhausted
        L-->>O: tool_call{tool, args}
        alt tool = search
            O->>DB: tsvector search
            DB-->>O: hits
        else tool = readNote
            O->>DB: load note (ownership check)
        else tool = listAssignments
            O->>DB: list (ownership check)
        else tool = generate
            O->>O: enqueue GenerationOrchestrator.runJob
            O->>S: put bytes
            O->>DB: insert Artifact row
        else tool = validate
            O->>O: adapter.validate(buf)
        end
        O-->>L: tool result
    end
    L-->>O: final { executedPlan, artifact? }
    O->>DB: update AgentRun (status=done)
    O-->>API: DeepAgentResult
    API-->>U: 200 OK
```

### 12.4 Invariants the v1 planner must respect

1. **Every tool call is ownership-checked.** The planner cannot
   bypass the permission layer; this is enforced at the tool
   boundary, not by the prompt.
2. **The budget is enforced in the orchestrator**, not in the
   prompt. The LLM is told the remaining budget at every step.
3. **The planner may not generate a file in a format not in
   the P0 matrix.** If a student asks for a "Word" file, that's
   DOCX. If they ask for "PowerPoint", that's PPTX. We do not
   invent a format.
4. **The final artifact is exactly one** (or zero, if the planner
   decided the goal was informational). Multiple artifacts are
   allowed only as a deliberate P1 evolution and would require
   a new contract here.
5. **The trace is durable.** Every tool call is recorded on
   `AgentRun.traceJson` (column defined in 04) and is visible
   to the user under "Why did the AI do this?".

## 13. Cross-references

- **04 — Data Model and API:** the column-level schema for the
  `Artifact` table, the `AgentRun` table, and the
  `/api/artifacts/*` routes. Every field in §6 of this document
  is a column in 04. The BlobStore interface is in 03.
- **06 — Testing and Release:** the validation tests in §8 are
  the per-format tests defined in
  `15_GENERATION_AND_PLUGIN_TEST_MATRIX.md §2`. NFR-6 (no
  cross-tenant reads/writes) is the ownership-test gate for
  §7.2.
- **08 — OpenCode Playbook:** "no fake completion" is the
  release-blocker that this document's per-format validation
  is the implementation of. "No path joins in the download
  route" is a playbook rule that §7.2 enforces.
- **14 — Plugin and Capability System:** the `CapabilityRegistry`
  and the `ArtifactAdapter` interface here are registered in
  14's `registerCapability(...)` flow. The mapping
  `capabilityId → ArtifactAdapter` is owned by 14.
- **05 — Security, Privacy, Accessibility:** the redaction
  helper on the adapter context (`ctx.redact`) is defined in
  05; the `Content-Security-Policy` headers in §7 are
  consolidated in 05.
- **09 — Decisions and Assumptions:** D-11 (notebook execution
  deferred) and D-16 (P0 format set) are the source of the
  scope here. A-04 (library maturity) is the validation
  assumption for §4. A-14 (`.ipynb` validity) is the validation
  assumption for §8.

---

*End of 13_ARTIFACT_GENERATION.md. Word count target: under
14,000 — measured at write time.*
