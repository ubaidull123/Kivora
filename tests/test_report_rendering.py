from __future__ import annotations

import io
import zipfile

import pytest
from docx import Document
from fastapi.testclient import TestClient
from pptx import Presentation
from pypdf import PdfReader
from sqlalchemy import select

from kivora.artifacts import Block, Plan, default_registry, sample_plan
from kivora.artifacts.adapters.pdf import markup, wrap_code
from kivora.artifacts.markdown_blocks import (
    document_from_markdown,
    markdown_to_slides,
    normalize_blocks,
    parse_inline,
    prepare_plan,
)
from kivora.artifacts.quality import is_thin_document, plan_warnings
from kivora.core.context import AppContext
from kivora.models import AgentRun
from kivora.schemas import AgentCreateRequest
from kivora.services.agents import (
    AgentPlanError,
    AgentService,
    AgentValidationError,
    CreatorOutput,
    creator_format_rules,
)

REPORT = """# Climate Report

## 1. Executive summary
Global temperatures rose **1.1 °C** since 1900. See the [IPCC site](https://www.ipcc.ch) and `CO2` data.

## 2. Findings
- **Emissions:** still rising
  - Energy sector leads
  - *Transport* second
- Sea level up

1. First step
2. Second step

| Metric | Value | Notes |
|---|---|---|
| CO2 ppm | 421 | Mauna Loa |
| Warming | 1.1 | °C since 1900 |

> **Warning:** Data is provisional.

```python
print("hello " + "x" * 200)
```

## 3. Conclusion
Act now. Привет, мир.
"""


def _render(fmt: str, markdown_text: str = REPORT) -> bytes:
    title, blocks = document_from_markdown(markdown_text)
    plan = prepare_plan(Plan(format=fmt, title=title, blocks=blocks))
    registry = default_registry()
    data = registry.get(fmt).generate(plan)
    assert registry.get(fmt).validate(data).ok
    return data


# --- inline parsing -------------------------------------------------------


def test_inline_markdown_becomes_styled_runs() -> None:
    runs = parse_inline("A **bold** and *italic* with `code` and [site](https://x.org).")
    by_text = {run.text: run for run in runs}
    assert by_text["bold"].bold and not by_text["bold"].italic
    assert by_text["italic"].italic
    assert by_text["code"].code
    assert by_text["site"].href == "https://x.org"
    assert "**" not in "".join(run.text for run in runs)


def test_inline_parser_leaves_math_and_unsafe_links_alone() -> None:
    assert "".join(r.text for r in parse_inline("2 * 3 * 4 = 24")) == "2 * 3 * 4 = 24"
    assert "".join(r.text for r in parse_inline("snake_case_name stays")) == (
        "snake_case_name stays"
    )
    runs = parse_inline("[click](javascript:alert(1))")
    assert all(run.href is None for run in runs)
    assert "click" in "".join(run.text for run in runs)


# --- block parsing --------------------------------------------------------


def test_markdown_parses_into_structured_blocks() -> None:
    title, blocks = document_from_markdown(REPORT)
    assert title == "Climate Report"
    kinds = [block.type for block in blocks]
    assert kinds == [
        "heading", "paragraph", "heading", "list", "list",
        "table", "callout", "code", "heading", "paragraph",
    ]  # fmt: skip
    # The single H1 became the title, so sections start at level 1.
    assert {block.level for block in blocks if block.type == "heading"} == {1}
    bullets, numbered = blocks[3], blocks[4]
    assert not bullets.ordered and bullets.depths == [0, 1, 1, 0]
    assert numbered.ordered and numbered.items == ["First step", "Second step"]
    assert blocks[5].rows[0] == ["Metric", "Value", "Notes"]
    assert blocks[6].tone == "warning" and blocks[6].text == "Data is provisional."
    assert blocks[7].language == "python"


def test_paragraph_hiding_block_markdown_is_expanded() -> None:
    blocks = normalize_blocks(
        [
            Block(type="paragraph", text="Intro text\n\n## Section\n- one\n- two"),
            Block(type="heading", text="## Leftover hashes"),
            Block(type="list", items=["- a", "2. b"]),
        ]
    )
    assert [block.type for block in blocks] == [
        "paragraph", "heading", "list", "heading", "list",
    ]  # fmt: skip
    assert blocks[3].text == "Leftover hashes"
    assert blocks[4].items == ["a", "b"]


def test_slides_are_built_from_sections() -> None:
    slides = markdown_to_slides("## Intro\n- One\n- Two\n\n## Next\nSome words.", "Deck")
    assert [slide.title for slide in slides] == ["Deck", "Intro", "Next"]
    assert slides[1].bullets == ["One", "Two"]


# --- DOCX -----------------------------------------------------------------


def test_docx_renders_real_formatting_not_markdown_markers() -> None:
    data = _render("docx")
    document = Document(io.BytesIO(data))
    texts = [paragraph.text for paragraph in document.paragraphs]
    assert not any("**" in text or text.startswith("#") for text in texts)

    styles = {paragraph.text: paragraph.style.name for paragraph in document.paragraphs}
    assert styles["1. Executive summary"] == "Heading 1"
    assert styles["Energy sector leads"] == "List Bullet 2"

    # Ordered lists restart at 1 instead of continuing a previous list.
    assert "1.\tFirst step" in texts and "2.\tSecond step" in texts

    summary = next(p for p in document.paragraphs if p.text.startswith("Global"))
    assert any(run.bold and run.text == "1.1 °C" for run in summary.runs)

    header_cell = document.tables[0].rows[0].cells[0]
    assert header_cell.paragraphs[0].runs[0].bold is True

    xml = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode()
    assert "<w:hyperlink" in xml
    assert "tblHeader" in xml
    footer = zipfile.ZipFile(io.BytesIO(data)).read("word/footer1.xml").decode()
    assert "PAGE" in footer


def test_docx_shading_elements_are_in_schema_order() -> None:
    data = _render("docx")
    xml = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode()
    # <w:shd> must precede <w:ind> inside a paragraph's properties.
    for chunk in xml.split("<w:pPr>")[1:]:
        properties = chunk.split("</w:pPr>")[0]
        if "<w:shd" in properties and "<w:ind" in properties:
            assert properties.index("<w:shd") < properties.index("<w:ind")


# --- PDF ------------------------------------------------------------------


def test_pdf_renders_markup_unicode_and_page_numbers() -> None:
    data = _render("pdf")
    text = "\n".join(page.extract_text() for page in PdfReader(io.BytesIO(data)).pages)
    assert "**" not in text and "##" not in text
    assert "Page 1" in text
    assert "Привет" in text
    assert "Metric" in text and "Mauna Loa" in text
    assert "IPCC site" in text


def test_pdf_long_documents_paginate() -> None:
    body = "\n\n".join(f"## Section {i}\n" + "Sentence about the topic. " * 60 for i in range(12))
    data = _render("pdf", f"# Long\n\n{body}")
    assert len(PdfReader(io.BytesIO(data)).pages) >= 3


def test_pdf_markup_escapes_and_styles() -> None:
    assert markup("a < b & **c**") == "a &lt; b &amp; <b>c</b>"
    assert "<a href=" in markup("[x](https://example.com)")
    assert "javascript" not in markup("[x](javascript:alert(1))")


def test_wrap_code_keeps_every_character_inside_the_page() -> None:
    line = "x" * 300
    wrapped = wrap_code(line, columns=80)
    assert all(len(part) <= 80 for part in wrapped.split("\n"))
    assert wrapped.replace("\n", "").replace(" ", "") == line


# --- PPTX / HTML / MD -----------------------------------------------------


def test_pptx_bullets_use_runs_not_markers() -> None:
    plan = Plan(
        format="pptx",
        title="Deck",
        slides=markdown_to_slides("## Idea\n- **Key** point\n- Plain", "Deck"),
    )
    data = default_registry().get("pptx").generate(plan)
    presentation = Presentation(io.BytesIO(data))
    texts = [
        shape.text_frame.text
        for slide in presentation.slides
        for shape in slide.shapes
        if getattr(shape, "has_text_frame", False)
    ]
    assert any("Key point" in text for text in texts)
    assert not any("**" in text for text in texts)


def test_html_and_markdown_keep_nested_lists() -> None:
    html = _render("html").decode()
    assert "<strong>1.1 °C</strong>" in html
    assert "<table>" in html
    markdown_text = _render("md").decode()
    assert "    - Energy sector leads" in markdown_text


# --- quality warnings -----------------------------------------------------


def test_quality_checks_flag_placeholders_and_thin_documents() -> None:
    thin = Plan(format="docx", title="T", blocks=[Block(type="paragraph", text="Short.")])
    assert is_thin_document(thin)
    assert "The document is very short." in plan_warnings(thin)

    placeholder = Plan(
        format="docx",
        title="T",
        blocks=[
            Block(type="heading", text="Overview"),
            Block(type="heading", text="Next"),
            Block(type="list", items=["Add course-specific details"]),
        ],
    )
    warnings = plan_warnings(placeholder)
    assert "The content contains placeholder text." in warnings
    assert any("has no content" in warning for warning in warnings)


def test_good_reports_have_no_warnings_and_are_not_thin() -> None:
    title, blocks = document_from_markdown(REPORT + "\n" + "More detail. " * 40)
    plan = Plan(format="docx", title=title, blocks=blocks)
    assert not is_thin_document(plan)
    assert plan_warnings(plan) == []


def test_orchestrator_stores_warnings_with_the_artifact(client: TestClient) -> None:
    # The local sample plan is boilerplate, so the stored file is flagged.
    response = client.post(
        "/api/artifacts",
        json={"format": "docx", "title": "Tiny", "prompt": "x"},
    )
    assert response.status_code == 201, response.text
    warnings = response.json()["validation"]["details"]["warnings"]
    assert "The content contains placeholder text." in warnings


# --- creator rules --------------------------------------------------------


def test_report_requests_get_report_rules_and_no_short_limit() -> None:
    plain = creator_format_rules("docx", "make a handout")
    report = creator_format_rules("docx", "Write a report on photosynthesis")
    assert "at most 8 blocks" not in plain
    assert "executive summary" in report and "executive summary" not in plain
    assert "executive summary" not in creator_format_rules("csv", "a report table")


# --- agent service: retry, fallback, direct content -----------------------


class _Raw:
    usage_metadata = {"input_tokens": 10, "output_tokens": 5}


def _enable_ai(client: TestClient) -> None:
    response = client.put(
        "/api/config",
        json={
            "ai": {
                "enabled": True,
                "provider": "ollama",
                "base_url": "http://127.0.0.1:11434/v1",
                "model": "test-model",
                "temperature": 0.2,
                "max_tokens": 2048,
            }
        },
    )
    assert response.status_code == 200, response.text


def _good_output() -> CreatorOutput:
    _title, blocks = document_from_markdown(REPORT + "\n" + "More detail. " * 40)
    return CreatorOutput(title="Climate Report", blocks=blocks)


def _patch_model(monkeypatch, outputs: list[CreatorOutput | Exception]) -> list[list]:  # noqa: ANN001
    monkeypatch.setattr("kivora.services.agents.build_model", lambda config, key: object())
    calls: list[list] = []

    def fake(model, schema, messages):  # noqa: ANN001
        calls.append(list(messages))
        item = outputs[min(len(calls) - 1, len(outputs) - 1)]
        if isinstance(item, Exception):
            raise item
        return item, _Raw()

    monkeypatch.setattr("kivora.services.agents.invoke_structured", fake)
    return calls


def test_a_thin_first_plan_is_retried_with_feedback(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    _enable_ai(client)
    thin = CreatorOutput(title="T", blocks=[Block(type="paragraph", text="Too short.")])
    calls = _patch_model(monkeypatch, [thin, _good_output()])

    response = AgentService(app_context).create(
        AgentCreateRequest(request="Write a report on climate", format="docx")
    )
    assert len(calls) == 2
    assert "too short" in calls[1][-1].content
    assert response.ai_used is True
    assert response.artifact.validation["details"].get("warnings") is None


def test_a_thin_plan_is_kept_when_the_retry_is_also_thin(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    _enable_ai(client)
    thin = CreatorOutput(title="T", blocks=[Block(type="paragraph", text="Short note.")])
    calls = _patch_model(monkeypatch, [thin])

    response = AgentService(app_context).create(
        AgentCreateRequest(request="A tiny note", format="md")
    )
    assert len(calls) == 2
    assert response.ai_used is True  # not replaced by placeholder text
    assert "very short" in " ".join(response.artifact.validation["details"]["warnings"])


def test_invalid_structured_output_is_retried_once(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    from kivora.ai.structured import StructuredInvocationError

    _enable_ai(client)
    calls = _patch_model(monkeypatch, [StructuredInvocationError("bad"), _good_output()])
    response = AgentService(app_context).create(
        AgentCreateRequest(request="Write a report", format="pdf")
    )
    assert len(calls) == 2 and response.ai_used is True


def test_work_mode_creation_fails_instead_of_saving_a_placeholder(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    from kivora.ai.structured import StructuredInvocationError

    _enable_ai(client)
    _patch_model(monkeypatch, [StructuredInvocationError("bad")])

    with pytest.raises(AgentPlanError):
        AgentService(app_context).create(
            AgentCreateRequest(request="Write a report", format="docx"),
            allow_fallback=False,
        )
    assert client.get("/api/artifacts").json() == []
    with app_context.db.session() as session:
        run = session.scalars(select(AgentRun).order_by(AgentRun.started_at.desc())).first()
        assert run is not None and run.status == "error" and run.error_code == "plan_invalid"


def test_the_create_endpoint_still_falls_back_with_a_notice(
    client: TestClient, monkeypatch
) -> None:
    from kivora.ai.structured import StructuredInvocationError

    _enable_ai(client)
    _patch_model(monkeypatch, [StructuredInvocationError("bad")])
    body = client.post(
        "/api/agents/create", json={"request": "Make a DOCX", "format": "docx"}
    ).json()
    assert body["ai_used"] is False and body["notice"]


def test_create_from_content_renders_the_agents_markdown_without_an_llm(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    def forbidden(*args, **kwargs):  # noqa: ANN002, ANN003
        raise AssertionError("no model call is allowed for direct content")

    monkeypatch.setattr("kivora.services.agents.invoke_structured", forbidden)
    response = AgentService(app_context).create_from_content(
        content=REPORT, format="docx"
    )
    assert response.ai_used is False
    assert response.artifact.title == "Climate Report"
    assert response.artifact.validation["ok"] is True

    download = client.get(response.artifact.download_url)
    assert download.status_code == 200
    document = Document(io.BytesIO(download.content))
    assert not any("**" in p.text for p in document.paragraphs)
    assert len(document.tables) == 1

    with app_context.db.session() as session:
        run = session.scalars(select(AgentRun).order_by(AgentRun.started_at.desc())).first()
        assert run is not None and run.agent_type == "create_direct" and run.status == "ok"


def test_create_from_content_supports_pptx_and_rejects_bad_input(
    app_context: AppContext,
) -> None:
    service = AgentService(app_context)
    deck = service.create_from_content(
        content="# Deck\n\n## One\n- a\n- b\n\n## Two\n- c", format="pptx"
    )
    assert deck.artifact.format == "pptx"
    with pytest.raises(AgentValidationError):
        service.create_from_content(content="   ", format="docx")
    with pytest.raises(AgentValidationError):
        service.create_from_content(content="# x\ntext", format="xlsx")


# --- no branding in generated files --------------------------------------


def _all_text(fmt: str, data: bytes) -> str:
    """Visible text plus metadata/XML parts of a generated file."""
    if fmt == "pdf":
        reader = PdfReader(io.BytesIO(data))
        meta = " ".join(str(value) for value in (reader.metadata or {}).values())
        return meta + "\n".join(page.extract_text() or "" for page in reader.pages)
    if fmt in {"docx", "pptx", "xlsx"}:
        archive = zipfile.ZipFile(io.BytesIO(data))
        return "\n".join(
            archive.read(name).decode("utf-8", "ignore")
            for name in archive.namelist()
            if name.endswith((".xml", ".rels"))
        )
    if fmt == "zip":
        archive = zipfile.ZipFile(io.BytesIO(data))
        return "\n".join(archive.read(n).decode("utf-8", "ignore") for n in archive.namelist())
    return data.decode("utf-8", "ignore")


def test_generated_files_carry_no_kivora_watermark(client: TestClient) -> None:
    formats = [
        spec["format"]
        for spec in client.get("/api/artifacts/formats").json()
        if spec["format"] != "mermaid"
    ]
    assert {"docx", "pdf", "pptx", "xlsx", "md", "html"} <= set(formats)
    for fmt in formats:
        # Local fallback plan: the path that used to add "Generated locally by Kivora".
        response = client.post(
            "/api/artifacts", json={"format": fmt, "title": "Quarterly Review", "prompt": "Review"}
        )
        assert response.status_code == 201, (fmt, response.text)
        data = client.get(response.json()["download_url"]).content
        assert "kivora" not in _all_text(fmt, data).lower(), fmt
        # The strongest check: not even a byte anywhere in the file — this
        # catches font resource names, comments, and metadata XML.
        assert b"kivora" not in data.lower(), fmt

    for fmt in ("docx", "pdf", "pptx", "md", "html"):
        rendered = _render(fmt)
        assert "kivora" not in _all_text(fmt, rendered).lower(), fmt
        assert b"kivora" not in rendered.lower(), fmt


GENERATOR_MARKS = ("python-pptx", "steve canny", "reportlab", "openpyxl")


def test_generated_files_carry_no_generator_metadata(client: TestClient) -> None:
    """Library names and template authors must not leak into file metadata."""
    formats = [
        spec["format"]
        for spec in client.get("/api/artifacts/formats").json()
        if spec["format"] != "mermaid"
    ]
    for fmt in formats:
        response = client.post(
            "/api/artifacts", json={"format": fmt, "title": "Quarterly Review", "prompt": "Review"}
        )
        assert response.status_code == 201, (fmt, response.text)
        data = client.get(response.json()["download_url"]).content
        haystack = _all_text(fmt, data).lower()
        if fmt == "pdf":
            # ReportLab also leaves a generator comment outside the info dict.
            haystack += data.decode("latin-1").lower()
        for mark in GENERATOR_MARKS:
            assert mark not in haystack, (fmt, mark)


def test_fallback_plans_carry_no_branding(client: TestClient) -> None:
    """Empty titles and prompts fall back to neutral defaults, not branding."""
    assert sample_plan("", "", "md").title == "Untitled"

    formats = [
        spec["format"]
        for spec in client.get("/api/artifacts/formats").json()
        if spec["format"] != "mermaid"
    ]
    for fmt in formats:
        # Empty prompt: the fallback body text once read "created from your Kivora workspace".
        response = client.post("/api/artifacts", json={"format": fmt, "prompt": ""})
        assert response.status_code == 201, (fmt, response.text)
        data = client.get(response.json()["download_url"]).content
        assert "kivora" not in _all_text(fmt, data).lower(), fmt
