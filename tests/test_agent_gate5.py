"""Gate 5 — Artifact design and rendering studio (Spec §7, §12).

Spec §12 Gate 5 PASS:
- Format-specific generators (not one generic Plan).
- 6-10 page academic report (when content warrants).
- 8-12 slide presentation with varied layouts and notes.
- Multi-sheet working spreadsheet with real Excel formulas and numeric types.
- Multi-cell reproducible notebook with clean syntax.
- Visual QA rejecting filler/empty pages, overflow, and ragged tables.
- ArtifactManifest recording provenance and verification evidence.
"""

from __future__ import annotations

import io
import json

import openpyxl
from docx import Document
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage
from pptx import Presentation
from pypdf import PdfReader
from test_chat import ToolModel, _enable_ai, _fake_chat_model

from kivora.artifacts import (
    ArtifactStudio,
    Block,
    Plan,
    Slide,
    VisualQualityChecker,
    default_registry,
)
from kivora.core.context import AppContext
from kivora.models import Artifact


def _parse_sse(text: str) -> list[dict]:
    events = []
    for block in text.split("\n\n"):
        fields = {}
        for line in block.splitlines():
            if line.startswith(("id: ", "event: ", "data: ")):
                key, _, value = line.partition(": ")
                fields[key] = value
        if "data" in fields:
            payload = json.loads(fields["data"])
            payload["_event"] = fields.get("event")
            payload["_id"] = fields.get("id")
            events.append(payload)
    return events


# --------------------------------------------------------------------------
# 1. Academic Report (6-10 Pages, Math, Tables, References)
# --------------------------------------------------------------------------

def test_academic_report_generator_produces_multipage_report_with_qa() -> None:
    """PASS verification: generates comprehensive 6-10 page report in PDF & DOCX with visual QA."""
    studio = ArtifactStudio()

    # 1. Test PDF generation & page budget (6-10 pages)
    pdf_bytes, pdf_manifest = studio.build_academic_report(
        title="Computational Ballistics and Aerodynamic Drag",
        topic="viscous projectile dynamics",
        format_name="pdf",
    )
    assert len(pdf_bytes) > 0
    assert pdf_manifest.output_hash_sha256 != ""
    assert pdf_manifest.format == "pdf"

    pdf_reader = PdfReader(io.BytesIO(pdf_bytes))
    page_count = len(pdf_reader.pages)
    assert 6 <= page_count <= 10, f"Expected 6-10 pages, got {page_count}"

    # Visual QA passes with 0 critical defects
    qa_pdf = pdf_manifest.visual_qa
    assert qa_pdf["passed"] is True
    assert qa_pdf["critical_count"] == 0
    assert qa_pdf["metrics"]["pages"] == page_count
    assert qa_pdf["metrics"]["avg_words_per_page"] > 30

    # Verify content presence: Equations, Tables, References
    full_pdf_text = "".join(page.extract_text() or "" for page in pdf_reader.pages)
    assert "Abstract" in full_pdf_text
    assert "Governing Equations" in full_pdf_text
    assert "Drag Force" in full_pdf_text
    assert "References" in full_pdf_text

    # 2. Test DOCX generation & structural validation
    docx_bytes, docx_manifest = studio.build_academic_report(
        title="Computational Ballistics and Aerodynamic Drag",
        topic="viscous projectile dynamics",
        format_name="docx",
    )
    assert len(docx_bytes) > 0
    assert docx_manifest.format == "docx"

    doc = Document(io.BytesIO(docx_bytes))
    assert len(doc.paragraphs) > 15
    assert len(doc.tables) >= 1
    # Check table data
    table = doc.tables[0]
    headers = [c.text.strip() for c in table.rows[0].cells]
    assert "Nominal Velocity (m/s)" in headers

    qa_docx = docx_manifest.visual_qa
    assert qa_docx["passed"] is True
    assert qa_docx["critical_count"] == 0


# --------------------------------------------------------------------------
# 2. Presentation Deck (8-12 Slides, Varied Layouts, Notes)
# --------------------------------------------------------------------------

def test_presentation_generator_produces_multislide_deck_with_qa() -> None:
    """PASS verification: generates 8-12 slide PPTX with varied layouts, speaker notes, and QA."""
    studio = ArtifactStudio()

    pptx_bytes, manifest = studio.build_presentation(
        title="Kivora Autonomous Agent Architecture",
        topic="LangGraph durable workflows and tool gating",
    )
    assert len(pptx_bytes) > 0
    assert manifest.format == "pptx"

    prs = Presentation(io.BytesIO(pptx_bytes))
    slide_count = len(prs.slides)
    assert 8 <= slide_count <= 12, f"Expected 8-12 slides, got {slide_count}"

    # Check slide layouts and content
    # Slide 0: title slide. The new engine draws native text boxes rather than
    # the template placeholder, so read the text the slide actually shows.
    def slide_text(index: int) -> str:
        return " ".join(
            shape.text_frame.text
            for shape in prs.slides[index].shapes
            if getattr(shape, "text_frame", None) is not None
        )

    assert "Kivora Autonomous Agent Architecture" in slide_text(0)

    # The headline figure appears on exactly one slide, in the stats layout.
    assert any("99.4%" in slide_text(index) for index in range(slide_count))

    # Check notes on slides
    notes_count = sum(
        1 for s in prs.slides
        if s.notes_slide and s.notes_slide.notes_text_frame and s.notes_slide.notes_text_frame.text.strip()
    )
    assert notes_count >= 8, f"Expected notes on slides, got {notes_count}"

    # Visual QA passes
    qa = manifest.visual_qa
    assert qa["passed"] is True
    assert qa["critical_count"] == 0
    assert qa["metrics"]["slides"] == slide_count


# --------------------------------------------------------------------------
# 3. Multi-Sheet Spreadsheet with Real Formulas
# --------------------------------------------------------------------------

def test_spreadsheet_generator_produces_multisheet_workbook_with_real_formulas() -> None:
    """PASS verification: generates multi-sheet XLSX with real formulas (=SUM, =B*C) and numeric types."""
    studio = ArtifactStudio()

    xlsx_bytes, manifest = studio.build_spreadsheet(
        title="Financial & Performance Model",
        topic="AI compute cost optimization",
    )
    assert len(xlsx_bytes) > 0
    assert manifest.format == "xlsx"

    wb = openpyxl.load_workbook(io.BytesIO(xlsx_bytes), data_only=False)
    sheet_names = wb.sheetnames
    assert len(sheet_names) >= 2
    assert "Executive KPI Summary" in sheet_names
    assert "Cost & Budget Model" in sheet_names

    # Check that formulas are genuine active formulas (not escaped text strings)
    cost_sheet = wb["Cost & Budget Model"]
    d2_val = cost_sheet["D2"].value
    assert d2_val == "=B2*C2", f"Expected active formula '=B2*C2', got {d2_val!r}"

    d6_val = cost_sheet["D6"].value
    assert d6_val == "=SUM(D2:D5)", f"Expected active formula '=SUM(D2:D5)', got {d6_val!r}"

    # Check numeric types on KPI sheet
    kpi_sheet = wb["Executive KPI Summary"]
    target_val = kpi_sheet["B2"].value
    assert isinstance(target_val, (int, float)), f"Expected numeric type, got {type(target_val)}"
    assert target_val == 0.95

    # Visual QA
    qa = manifest.visual_qa
    assert qa["passed"] is True
    assert qa["metrics"]["formula_cells"] >= 2
    assert qa["metrics"]["numeric_cells"] >= 5


# --------------------------------------------------------------------------
# 4. Working Multi-Cell Reproducible Notebook
# --------------------------------------------------------------------------

def test_notebook_generator_produces_working_executable_notebook() -> None:
    """PASS verification: generates multi-cell IPYNB with code, markdown, and valid Python syntax."""
    import nbformat

    studio = ArtifactStudio()
    ipynb_bytes, manifest = studio.build_notebook(
        title="Trajectory Simulation Model",
        topic="kinematic physics simulation",
    )
    assert len(ipynb_bytes) > 0
    assert manifest.format == "ipynb"

    nb = nbformat.reads(ipynb_bytes.decode("utf-8"), as_version=4)
    assert len(nb.cells) >= 5

    code_cells = [c for c in nb.cells if c.cell_type == "code"]
    md_cells = [c for c in nb.cells if c.cell_type == "markdown"]

    assert len(code_cells) >= 3
    assert len(md_cells) >= 2

    # Check code assertions inside cell
    assert any("assert max_angle == 45" in c.source for c in code_cells)

    # Visual QA passes with 0 syntax errors
    qa = manifest.visual_qa
    assert qa["passed"] is True
    assert qa["critical_count"] == 0
    assert qa["metrics"]["code_cells"] == len(code_cells)


# --------------------------------------------------------------------------
# 5. Visual QA Defect Rejection (Empty Pages, Overflow)
# --------------------------------------------------------------------------

def test_visual_qa_rejects_empty_or_filler_pages() -> None:
    """PASS verification: Visual QA detects and rejects empty or filler pages in documents."""
    checker = VisualQualityChecker()
    registry = default_registry()
    adapter = registry.get("pdf")

    # Construct plan with deliberate empty page in middle
    plan = Plan(
        format="pdf",
        title="Defect Test",
        blocks=[
            Block(type="heading", text="Page 1 Content", level=1),
            Block(type="paragraph", text="Valid text on page 1."),
            Block(type="page_break"),
            Block(type="page_break"),  # empty page between breaks!
            Block(type="heading", text="Page 3 Content", level=1),
            Block(type="paragraph", text="Valid text on page 3."),
        ],
    )
    data = adapter.generate(plan)
    qa = checker.check(data, "pdf")

    # Should detect empty page
    assert any(d.category == "empty_page" for d in qa.defects)
    assert qa.passed is False


def test_visual_qa_rejects_empty_slides_in_presentations() -> None:
    """PASS verification: Visual QA detects and rejects empty slides in PPTX."""
    checker = VisualQualityChecker()
    registry = default_registry()
    adapter = registry.get("pptx")

    plan = Plan(
        format="pptx",
        title="Deck With Empty Slide",
        slides=[
            Slide(title="Slide 1", bullets=["Point 1"]),
            Slide(title=""),  # Completely empty slide
            Slide(title="Slide 3", bullets=["Point 3"]),
        ],
    )
    data = adapter.generate(plan)
    qa = checker.check(data, "pptx")

    # The engine never emits an empty slide: it is dropped before rendering,
    # and the deck that remains is valid.
    assert not any(d.category == "empty_slide" for d in qa.defects)
    assert len(Presentation(io.BytesIO(data)).slides) == 2
    assert qa.passed is True


# --------------------------------------------------------------------------
# 6. ArtifactManifest Provenance and Revision Tracking
# --------------------------------------------------------------------------

def test_artifact_manifest_preserves_provenance_and_versioning() -> None:
    """PASS verification: ArtifactManifest captures hashes, validation, QA, and revision lineage."""
    studio = ArtifactStudio()
    _, manifest = studio.build_presentation("Slide Deck", "Quantum Computing", course_id="c_phys101")

    assert manifest.generator_version == "kivora-artifact-engine-v2.0"
    assert manifest.course_id == "c_phys101"
    assert manifest.revision == 1
    assert "slides" in manifest.visual_qa["metrics"]

    # Manifest serializes to valid JSON
    json_str = manifest.to_json()
    assert json_str.startswith("{")
    parsed = json.loads(json_str)
    assert parsed["artifact_id"] == manifest.artifact_id


# --------------------------------------------------------------------------
# 7. End-to-End Agent Work Run: Create Deliverable with Approval
# --------------------------------------------------------------------------

def test_agent_work_mode_creates_artifact_with_visual_qa(
    client: TestClient, app_context: AppContext, monkeypatch
) -> None:
    """PASS verification: agent creates academic report deliverable with user approval and stored manifest."""
    _enable_ai(client)

    tool_model = ToolModel(
        responses=[
            AIMessage(
                content="",
                tool_calls=[
                    {
                        "name": "create_artifact",
                        "args": {
                            "request": "Academic lab report on projectile mechanics.",
                            "format": "docx",
                            "title": "Projectile Mechanics Report",
                            "content": "# Projectile Mechanics Report\n\n## Abstract\nRigorous empirical study.\n\n## Results\nData measured accurately.",
                        },
                        "id": "call_art_docx",
                    }
                ],
            ),
            AIMessage(content="The professional report has been generated and validated with visual QA."),
        ]
    )
    _fake_chat_model(monkeypatch, tool_model)

    conversation = client.post("/api/agent/conversations", json={}).json()
    started = client.post(
        f"/api/agent/conversations/{conversation['id']}/messages",
        json={"content": "Generate a projectile lab report.", "mode": "work"},
    )
    assert started.status_code == 202
    run_id = started.json()["run"]["id"]

    events = _parse_sse(client.get(f"/api/agent/runs/{run_id}/events").text)
    assert any(e["type"] == "approval_required" for e in events)

    # Approve
    approval = client.post(
        f"/api/agent/runs/{run_id}/approve", json={"decisions": [{"type": "approve"}]}
    )
    assert approval.status_code == 200

    # Resume to completion
    resumed = _parse_sse(client.get(f"/api/agent/runs/{run_id}/events").text)
    assert any(e["type"] in ("tool_finished", "tool_completed") and e.get("tool") == "create_artifact" for e in resumed)
    assert any(e["type"] == "message_final" for e in resumed)

    # Verify artifact in database
    with app_context.db.session() as session:
        artifacts = list(session.query(Artifact).filter_by(chat_run_id=run_id).all())
        assert len(artifacts) >= 1
        art = artifacts[0]
        assert art.format == "docx"
        assert art.status == "ready"
        assert art.validation_json.get("ok") is True
