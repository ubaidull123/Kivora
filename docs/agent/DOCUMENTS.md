# Professional Document Generation and Interactive Agent Clarification System

Branch: `feat/agent-intelligence`. Targets v2; not released.

---

## 1. What Was Wrong

Prior to this upgrade, document generation (`DOCX`) and report writing suffered from several root causes:

| Problem | Cause |
|---|---|
| Reports formatted like presentation outlines | `DOCUMENT_RULES` in `agents.py` restricted output to ~8–30 blocks, encouraging short 2-sentence paragraphs and bullet lists rather than substantive prose. |
| Shallow, repetitive content | Single-shot generation attempted to write the entire document in one completion call, causing models to cut analysis short and repeat phrases. |
| Inflexible layout and crude formatting | `DocxAdapter` was a simple block printer with basic `Table Grid`, no native table padding, no `w:cantSplit` or `w:tblHeader` (causing awkward page breaks), and no table of contents. |
| Presentation artefacts in formal documents | No distinction between document types; sections like "Questions and Discussion" or "Thank You" frequently leaked into reports. |
| Shallow validation | `DocxAdapter.validate()` only checked that the file opened, had at least one paragraph, and had a title. It checked nothing about word count, placeholders, broken tables, or empty sections. |
| No interactive clarification | The agent was forced to guess ambiguous user requirements (length, audience, citation format, focus) or write generic filler. |

---

## 2. Architecture and Pipeline

### 2.1 Document Generation Pipeline

```
Markdown / Plan / User Content
          │
          ▼  builder.py         structure → DocumentSpec (detects type, citations, TOC need)
   DocumentSpec                 validated Pydantic model with metadata & block hierarchy
          │
          ▼  render.py          typography setup → cover page → native TOC → body formatting
          │                     (w:cantSplit, w:tblHeader, zebra striping, callout borders)
       .docx
          │
          ▼  inspect.py         deterministic QA (word count, placeholders, duplicate text, tables)
          │
      findings ──► pipeline.py  bounded deterministic repair (strips placeholders, cleans headings)
          │
          ▼
   Validated DOCX File
```

### 2.2 Interactive Clarification Lifecycle

```
User Request (e.g. "Create a report on Agentic AI")
          │
          ▼  Agent analyzes requirements
Missing critical requirements?
          ├── No  ──► Proceed directly to generation
          └── Yes ──► Invoke `request_user_clarification`
                            │
                            ▼  HumanInTheLoopMiddleware raises `__interrupt__`
                     Agent pauses safely; state checkpointed to SQLite
                            │
                            ▼  Backend emits `clarification_required` event
                     Frontend renders inline `<ClarificationCard />` in Chat
                            │
                            ▼  User selects options (checkboxes, radios, inputs) & clicks Continue
                     `POST /api/agent/runs/{id}/approve` with `type: "respond"`
                            │
                            ▼  Registry resumes thread with `Command(resume={"decisions": [...]})`
                     Agent receives synthetic `ToolMessage` containing validated user preferences
                            │
                            ▼  Planner & Renderer generate deliverable matching user's selections
```

---

## 3. Implemented Modules

### 3.1 Document Engine (`src/kivora/artifacts/documents/`)

| Module | Purpose |
|---|---|
| `models.py` | `DocumentPlan`, `DocumentSpec`, `SectionPlan`, `DocumentType`, `CitationStyle`, `CoverPageStyle`. |
| `styles.py` | Professional typography, 1-inch margins, page numbering (`Page X of Y`), native Word TOC code, table borders/padding/`tblHeader`/`cantSplit`, callout borders. |
| `builder.py` | Parses Markdown or `Plan` into `DocumentSpec`; infers document type, citation style, and TOC necessity. |
| `render.py` | Native OpenXML renderer: executive & academic cover pages, table formatting, callout boxes, code blocks, hanging indent references. |
| `inspect.py` | Deterministic QA: checks word count, section completeness, unresolved placeholders, duplicate paragraphs, presentation artifacts, broken tables. |
| `pipeline.py` | Coordinates build, inspect, and bounded repair passes. |
| `adapters/docx.py` | Registry seam: delegates to the engine and surfaces inspection findings in `ValidationResult`. |

### 3.2 Clarification Infrastructure

| Module | Purpose |
|---|---|
| `agent/clarification.py` | Pydantic question & answer schemas (`ClarificationRequest`, `ClarificationQuestion`), sanitization, answer validation, formatted LLM context generation. |
| `agent/config.py` | Configures `INTERRUPT_ON["request_user_clarification"] = {"allowed_decisions": ["respond"]}`. |
| `agent/runtime.py` | Preserves structured questions across interrupts, emits `clarification_required`, supports `respond` decisions. |
| `agent/tool_registry.py` | Registers `request_user_clarification` tool with rich schema documentation. |
| `agent/tool_selection.py` | Binds `request_user_clarification` under `ARTIFACT_TOOLS` and `DEFAULT_GROUPS`. |
| `services/chat.py` | Validates user answers on resume, formats the model response, and resumes the LangGraph runner. |
| `web/src/components/ClarificationCard.tsx` | Reusable React component with native radio, checkbox, dropdown, text, and numeric inputs with dark/light theme support. |
| `web/src/routes/Assistant.tsx` | Integrates `ClarificationCard` inline in chat conversations. |

---

## 4. Verification and Deliverables

- **Unit and Integration Tests:**
  - `tests/test_clarification.py`: 10 passed (schema validation, option checking, answer validation, prompt formatting).
  - `tests/test_document_generation.py`: 2 passed (~2,500-word comprehensive technical report on Agentic AI satisfies all formatting, word count, TOC, and table criteria).
  - `tests/test_clarification_workflow.py`: 2 passed (verifies shared clarification workflow for both DOCX and PPTX).
  - `tests/test_report_rendering.py`: 32 passed.
  - Total test suite: **100 passed** in 4.29s.
  - Evaluation Benchmark Suite: **15/15 passed** (100% pass rate).
- **Generated Deliverables:**
  - `docs/agent/agentic-ai-report.docx`: 2,528 words, 22 headings, 3 tables, executive cover page, native Word TOC, IEEE citations, zero inspection findings.
  - `docs/agent/agentic-ai.pptx`: 10 slides, dark theme, zero layout inspection findings.
