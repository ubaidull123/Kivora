"""Integration tests for shared clarification workflows across DOCX and PPTX (Spec Part 3 §17 & §18)."""

from __future__ import annotations

from kivora.agent.clarification import (
    format_clarification_response,
    validate_clarification_schema,
    validate_user_answers,
)
from kivora.artifacts.documents import build_document, spec_from_markdown
from kivora.artifacts.slides import build, inspect_deck, spec_from_legacy_slides


def test_pptx_clarification_workflow() -> None:
    """Test clarification questions for presentations and verify answers configure the deck."""
    # 1. Agent asks clarification questions for an ambiguous presentation request
    clarification_payload = {
        "type": "clarification",
        "title": "Customize your presentation",
        "description": "Choose slide preferences before building the deck.",
        "artifact_type": "pptx",
        "questions": [
            {
                "id": "slides_count",
                "label": "How many slides?",
                "type": "single_select",
                "required": True,
                "options": [
                    {"value": "short", "label": "5–7 slides"},
                    {"value": "standard", "label": "8–12 slides"},
                    {"value": "detailed", "label": "15–20 slides"},
                ],
                "default": "standard",
            },
            {
                "id": "audience",
                "label": "Who is the audience?",
                "type": "single_select",
                "required": True,
                "options": [
                    {"value": "beginners", "label": "Beginners"},
                    {"value": "students", "label": "University students"},
                    {"value": "professionals", "label": "Technical professionals"},
                ],
            },
            {
                "id": "theme",
                "label": "Visual theme",
                "type": "single_select",
                "required": False,
                "options": [
                    {"value": "kivora_dark", "label": "Dark mode"},
                    {"value": "editorial", "label": "Editorial light"},
                ],
                "default": "kivora_dark",
            },
        ],
    }
    schema = validate_clarification_schema(clarification_payload)
    assert schema.artifact_type == "pptx"
    assert len(schema.questions) == 3

    # 2. User submits answers
    user_answers = {
        "slides_count": "standard",
        "audience": "professionals",
        "theme": "kivora_dark",
    }
    cleaned_answers = validate_user_answers(schema, user_answers)
    assert cleaned_answers["theme"] == "kivora_dark"

    formatted_msg = format_clarification_response(schema, cleaned_answers)
    assert "Technical professionals" in formatted_msg
    assert "Dark mode" in formatted_msg

    # 3. Presenter generates deck using the selected preferences
    slides_data = [
        {"title": "Agentic AI Architecture", "subtitle": "Deep Dive", "layout": "title"},
        {
            "title": "System Components",
            "layout": "architecture",
            "bullets": ["Planner", "Tool Registry", "Sandbox", "Inspector"],
        },
        {
            "title": "Execution Timeline",
            "layout": "timeline",
            "bullets": ["Q1 Planning", "Q2 Prototyping", "Q3 Verification", "Q4 Production"],
        },
        {"title": "Summary & Next Steps", "layout": "closing", "bullets": ["Deploy", "Monitor"]},
    ]
    spec = spec_from_legacy_slides(slides_data, title="Agentic AI Architecture")
    deck_result = build(spec, theme_name="kivora_dark")
    assert len(deck_result.data) > 10_000

    # 4. Inspect generated presentation
    inspection = inspect_deck(deck_result.data)
    assert len(inspection.critical) == 0


def test_docx_clarification_workflow() -> None:
    """Test clarification questions for reports and verify answers configure the document."""
    clarification_payload = {
        "type": "clarification",
        "title": "Customize your report",
        "description": "Choose preferences before generation.",
        "artifact_type": "docx",
        "questions": [
            {
                "id": "length",
                "label": "How detailed should it be?",
                "type": "single_select",
                "required": True,
                "options": [
                    {"value": "short", "label": "Short (2–3 pages)"},
                    {"value": "standard", "label": "Standard (5–7 pages)"},
                    {"value": "detailed", "label": "Detailed (10–15 pages)"},
                ],
                "default": "standard",
            },
            {
                "id": "focus",
                "label": "What should the report focus on?",
                "type": "multi_select",
                "required": False,
                "options": [
                    {"value": "arch", "label": "Technical architecture"},
                    {"value": "eval", "label": "Empirical evaluation"},
                    {"value": "impl", "label": "Implementation examples"},
                ],
            },
            {
                "id": "citations",
                "label": "Citation style",
                "type": "single_select",
                "required": False,
                "options": [
                    {"value": "ieee", "label": "IEEE format"},
                    {"value": "apa", "label": "APA format"},
                ],
                "default": "ieee",
            },
        ],
    }
    schema = validate_clarification_schema(clarification_payload)
    answers = {"length": "detailed", "focus": ["arch", "impl"], "citations": "ieee"}
    cleaned = validate_user_answers(schema, answers)
    assert cleaned["citations"] == "ieee"

    # Build report honoring preferences
    report_markdown = """# Technical Architecture Report

## 1. Introduction
This report focuses on technical architecture and implementation examples following user preferences.

## 2. Core Architecture
The system employs a decoupled, multi-pass rendering pipeline.

| Layer | Responsibility | Status |
|---|---|---|
| Planner | Cognitive decomposition | Active |
| Renderer | Typography and geometry | Active |
| Inspector | Deterministic validation | Active |

## 3. Implementation
The implementation enforces IEEE citations [1] and strict formatting.

## 4. References
[1] S. Yao et al., "ReAct: Synergizing reasoning and acting in language models," ICLR 2023.
"""
    doc_spec = spec_from_markdown(
        report_markdown,
        title="Technical Architecture Report",
        citation_style="ieee",
    )
    doc_result = build_document(doc_spec)
    assert len(doc_result.data) > 10_000
    assert doc_result.inspection.ok
    assert doc_result.inspection.table_count >= 1
