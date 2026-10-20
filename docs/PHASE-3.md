# Phase 3 — Full artifact format set

Status: **complete** (2026-10-20).

## What shipped

The artifact engine now supports **16 formats** end to end:

| Format | Library | Structural validation |
| --- | --- | --- |
| Markdown `.md` | string assembly | UTF-8, title, no script tags |
| HTML `.html` | `markdown` + `bleach` | doctype, body, no scripts/handlers |
| PDF `.pdf` | `reportlab` + `pypdf` | `%PDF-`, pages, first-page text |
| DOCX `.docx` | `python-docx` | reopen, text, core title |
| PPTX `.pptx` | `python-pptx` | reopen, slides, text |
| XLSX `.xlsx` | `openpyxl` | reopen, sheets, first sheet non-empty |
| CSV `.csv` | standard library | parse, header, consistent columns |
| JSON `.json` | standard library | parse, object/array root |
| Jupyter `.ipynb` | `nbformat` | schema validate, cells, cell types |
| Python `.py` | standard library | `ast.parse` |
| JavaScript `.js` | `esprima` | parse |
| TypeScript `.ts` | structural | balanced delimiters (not a full `tsc` check) |
| SQL `.sql` | `sqlparse` | statement types, semicolons |
| ZIP `.zip` | `zipfile` | CRC, file count, size, compression ratio |
| Mermaid SVG `.svg` | browser `mermaid` | SVG parse, root, viewBox, no scripts |
| SVG `.svg` | string assembly | SVG parse, root, viewBox, no scripts |

## Mermaid without a server-side browser

Mermaid is rendered by the **renderer** using `mermaid.js` (dynamically imported,
so it does not weigh down the main bundle). The generated SVG is sent to the
Python API as `options.svg`; the backend validates and stores it. The app is
still fully offline and does not ship Chromium or Puppeteer.

If a Mermaid diagram is submitted through the API without a rendered SVG, the
API returns `422 validation_failed` with a clear message.

## Create UI

- Format chips come from `/api/artifacts/formats`, so the set cannot drift.
- Mermaid shows a dedicated source editor.
- Office and archive artifacts are download-first; text/code/SVG artifacts can
  be previewed inline.
- Downloads use the same validated artifact pipeline and signed/`Content-
  Disposition` rules as before.

## Verification

```bash
uv run ruff check src tests scripts hatch_build.py   # all passed
uv run pyright                                       # 0 errors
uv run pytest -q                                     # 84 passed, 9 E2E skipped

KIVORA_E2E_URL=http://127.0.0.1:5173 uv run pytest tests/e2e -q
# 9 passed

pnpm --dir web lint
pnpm --dir web typecheck
pnpm --dir web build
# green; Mermaid is emitted as lazy chunks

pnpm build
# PyInstaller bundle built

Packaged app + full E2E suite
# 9 passed, zero errors in the packaged log
```

Browser coverage includes:

- generate and download a real `.pptx`;
- generate and download a real `.py`;
- edit a Mermaid source, render it in the browser, download a real `.svg`;
- all Phase 1 and Phase 2 flows still pass.

## Limits

> Tracked in [`BACKLOG.md`](BACKLOG.md).

- TypeScript validation is structural, not a full compiler check, because the
  app does not bundle a Node/TypeScript toolchain.
- Office files have no inline preview; the user downloads them and opens them in
  Word/Excel/PowerPoint.
- Generated code and notebooks are never executed.
- ZIP contains a deterministic README and notes file for the simple Create
  flow; the AI Creator in Phase 4 can supply richer entry lists.
- The Mermaid renderer is a lazy-loaded browser chunk; the initial app bundle
  remains unchanged.

## Next: Phase 4

1. LangChain Summarizer: 3-bullet note summary stored on the note.
2. LangChain Breakdown: 3–7 checklist items from an assignment brief.
3. LangChain Creator: prompt + optional source → structured `Plan` → the right
   artifact adapter, with the deterministic planner as fallback.
4. Per-user quotas, redaction, `AgentRun` records, and AI-off behavior.
5. Tests for structured output, provider failure, prompt injection, and every
   artifact path.
