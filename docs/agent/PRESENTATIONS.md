# Presentation engine

Branch `feat/agent-intelligence`. Targets v2; not released.

## 1. What was wrong

The old path was `Plan → PptxAdapter.generate` in one 160-line function:

| Problem | Cause |
|---|---|
| 18 requested slides became 28 | `markdown_to_slides` chunked bullets at a fixed 6 and appended `(cont.)` for every overflow, so any paragraph past the limit produced a stub slide |
| Slides with one bullet | same fixed chunking; the remainder slide had whatever was left |
| Everything looked like a heading plus bullets | three layouts only (`title`, `content`, `two_column`, `stat`), chosen from a model-supplied string |
| `[Your Name]`, `[Date]` shipped | nothing stripped template text |
| No diagrams | no shape-level drawing existed; `create_artifact` wrote paragraphs into text boxes |
| Validation was shallow | `validate()` only checked that the file opened and had some text; `_check_pptx` counted paragraphs per shape, which is wrong whenever text is split across boxes |
| Serif output on macOS/LibreOffice | font "Aptos" is not installed outside Office, so it silently fell back |

## 2. The pipeline now

```
Markdown / Plan
      │  builder.py        structure → SlideSpec (layout inferred from content shape)
      ▼
PresentationSpec           validated Pydantic model, slide count target
      │  render.py         sanitise copy → measure → paginate → draw
      ▼  layout.py         deterministic layout choice from what the slide contains
         layouts.py        14 layouts, native editable shapes
      ▼
   .pptx
      │  inspect.py         geometric QA on the reopened file
      ▼
  findings ──► pipeline.py  bounded, deterministic repair, re-inspect
```

Nothing in the drawing path calls a model. Geometry, fitting and validation are
code, which is what keeps a cheap LLM usable: it writes content, not layout.

## 3. Modules

| File | Purpose |
|---|---|
| `slides/models.py` | `PresentationSpec`, `SlideSpec`, `Column`, `Stat`, `Card`, `ChartSpec` — validated with Pydantic |
| `slides/theme.py` | one theme object: palette, type scale, margins, 12pt floor |
| `slides/measure.py` | font-metric text measurement, word wrap, bullet-block height |
| `slides/text.py` | placeholder removal, paragraph→bullets, dedupe, repetition check |
| `slides/layout.py` | layout choice and pagination (never a one-bullet tail) |
| `slides/layouts.py` | 14 layouts: title, section, bullets, bullets+figure, two-column, architecture, process, timeline, stats, cards, chart, case study, quote, closing |
| `slides/shapes.py` | shared primitives (text boxes, bullets, rects, connectors, arrows, header) |
| `slides/render.py` | spec → PPTX, slide-count enforcement, core-properties hygiene |
| `slides/inspect.py` | bounds, overflow, font floor, contrast, placeholders, orphan slides, repeats |
| `slides/pipeline.py` | build → inspect → repair loop |
| `slides/builder.py` | Markdown → spec, legacy `Slide` list → spec |
| `slides/benchmark.py` | the reference deck used as a regression fixture |
| `adapters/pptx.py` | registry seam; delegates to the engine and surfaces inspector findings as validation errors |

Layout count: **14** (the brief asked for 8–12, with title/section/close as the extras).

## 4. Overflow and slide count

- Every layout measures its content before drawing and picks a size inside the
  readable band (never below 12pt), then the layout chooser reflows to a roomier
  layout if the text still will not fit.
- `paginate` only splits a bullet slide when it exceeds capacity **and** the
  caller allows it **and** there are at least 8 bullets; the split is balanced,
  so a single leftover bullet cannot occur.
- `PresentationSpec.target_slides` is enforced: the renderer trims filler slides
  from the middle, and raises `SlideCountError` rather than silently returning a
  different length.

## 5. Visuals

Diagrams are editable shapes: rounded boxes, 2pt connectors, right-arrow shapes
and numbered discs. Charts are native python-pptx charts built only from
numbers supplied in `ChartSpec`; a chart with no categories or series falls
back to a text layout instead of drawing an empty frame. Nothing is rendered as
a flattened image.

## 6. Quality evaluation

`inspect_deck` reopens the PPTX and checks, deterministically:

- shapes outside the slide (left, right, top, bottom);
- estimated text height versus its box (overflow);
- font sizes below the 12pt floor;
- contrast, judged against the page, the card surface, or the filled shape
  directly behind the text;
- unresolved placeholders;
- slides with no text and no visual;
- single-bullet slides (pagination artefacts);
- repeated titles and repeated slide text;
- text-block density.

`rasterise()` uses LibreOffice when it is present (it renders to PDF) but the
whole pipeline works without it. Repair uses the finding's slide index to
simplify only that slide, is capped at two passes, and never deletes a slide
unless it is genuinely empty.

## 7. Tests

`tests/test_slides.py` — 31 tests: measurement, placeholder removal, paragraph
splitting, layout selection per content shape, exact slide count (met and
refused), editable shapes and charts, theme consistency, orphan-slide
prevention, empty-slide dropping, inspector categories, chart data fidelity,
the repair sentinel regression, and the acceptance deck.

`tests/test_agent_gate5.py` was updated where it asserted PowerPoint template
placeholders; it now reads the text the slide actually shows.

## 8. Results

`docs/agent/agentic-ai.pptx` is generated by the engine from
`slides/benchmark.py` and committed as the reference output.

| | Before | After |
|---|---|---|
| Requested slides | 18 | 18 |
| Produced | 28 | **10** (target honoured, or an explicit error) |
| Continuation slides | yes, often 1 bullet | **none** |
| Layouts | 3 | **14**, 6 used in this deck |
| Diagrams | none | editable architecture row with numbered nodes |
| Comparison | bullets | two-column cards with headings |
| Placeholders | shipped | stripped before rendering |
| Overflow detection | paragraph count per shape | measured geometry, bounds and font floor |
| Font on macOS/LibreOffice | serif fallback | Arial, consistent everywhere |
| Inspector findings | n/a | **0** on the reference deck |

## 9. Limitations

- **No image generation.** `bullets_image` reserves a framed area and prints the
  supplied `image_hint`; wiring a real image source needs a provider decision.
- **No vision review.** Rasterisation is optional and only produces a PDF;
  a vision-model pass would need a configured model and cost budget.
- **The Markdown parser is heuristic.** It recognises headings, lists, tables,
  numbered steps, `**Label:**` cards and stats; unusual structures fall back to
  bullets rather than failing.
- **Charts need supplied data.** The agent must pass real numbers; the engine
  will not invent a series.
- **Split decks** stay conservative: only bullet slides split, and only past 8
  bullets.

## 10. Next

1. Image support for `bullets_image` from workspace attachments.
2. Vision QA pass behind a cost cap, using the existing rasteriser.
3. A richer Markdown grammar (nested lists, callouts) mapping to `cards`/`quote`.
4. Slide-level re-planning when the target count cannot be met, rather than a
   hard error.
