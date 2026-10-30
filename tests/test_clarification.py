"""Tests for the interactive clarification system (Spec Part 2 & 3)."""

from __future__ import annotations

import pytest

from kivora.agent.clarification import (
    ClarificationValidationError,
    format_clarification_response,
    validate_clarification_schema,
    validate_user_answers,
)
from kivora.agent.config import INTERRUPT_ON
from kivora.agent.tool_selection import select_tools
from kivora.schemas import ChatApprovalDecision, ChatApprovalRequest


def test_clarification_schema_valid() -> None:
    raw = {
        "type": "clarification",
        "title": "Customize your report",
        "description": "Choose preferences before generation.",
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
                "label": "What should I focus on?",
                "type": "multi_select",
                "required": False,
                "options": [
                    {"value": "architecture", "label": "Technical architecture"},
                    {"value": "applications", "label": "Real-world applications"},
                    {"value": "implementation", "label": "Implementation examples"},
                ],
            },
            {
                "id": "word_count",
                "label": "Target word count",
                "type": "numeric",
                "required": False,
                "min_value": 500,
                "max_value": 10000,
            },
        ],
    }
    schema = validate_clarification_schema(raw)
    assert schema.title == "Customize your report"
    assert len(schema.questions) == 3
    assert schema.questions[0].type == "single_select"
    assert schema.questions[1].type == "multi_select"
    assert schema.questions[2].min_value == 500


def test_clarification_schema_rejects_single_option() -> None:
    raw = {
        "title": "Invalid question",
        "questions": [
            {
                "id": "broken",
                "label": "Broken single option",
                "type": "single_select",
                "options": [{"value": "one", "label": "Only one option"}],
            }
        ],
    }
    with pytest.raises(ClarificationValidationError, match="must have at least 2 options"):
        validate_clarification_schema(raw)


def test_clarification_schema_strips_html_scripts() -> None:
    raw = {
        "title": "Report <script>alert(1)</script>Title",
        "questions": [
            {
                "id": "q1",
                "label": "<b>Choose</b> option",
                "type": "single_select",
                "options": [
                    {"value": "a", "label": "Option A"},
                    {"value": "b", "label": "Option B"},
                ],
            }
        ],
    }
    schema = validate_clarification_schema(raw)
    assert "<script>" not in schema.title
    assert "<b>" not in schema.questions[0].label


def test_user_answers_validation_success() -> None:
    schema = validate_clarification_schema({
        "title": "Report Preferences",
        "questions": [
            {
                "id": "length",
                "label": "Length",
                "type": "single_select",
                "required": True,
                "options": [
                    {"value": "short", "label": "Short"},
                    {"value": "long", "label": "Long"},
                ],
            },
            {
                "id": "focus",
                "label": "Focus",
                "type": "multi_select",
                "required": True,
                "options": [
                    {"value": "arch", "label": "Architecture"},
                    {"value": "code", "label": "Code"},
                    {"value": "bench", "label": "Benchmarks"},
                ],
            },
            {
                "id": "num_sections",
                "label": "Sections",
                "type": "numeric",
                "required": False,
                "min_value": 3,
                "max_value": 15,
            },
        ],
    })

    answers = {
        "length": "short",
        "focus": ["arch", "code"],
        "num_sections": 6,
    }
    cleaned = validate_user_answers(schema, answers)
    assert cleaned["length"] == "short"
    assert cleaned["focus"] == ["arch", "code"]
    assert cleaned["num_sections"] == 6


def test_user_answers_validation_missing_required() -> None:
    schema = validate_clarification_schema({
        "title": "Required Check",
        "questions": [
            {
                "id": "needed",
                "label": "Needed field",
                "type": "single_select",
                "required": True,
                "options": [{"value": "1", "label": "One"}, {"value": "2", "label": "Two"}],
            }
        ],
    })
    with pytest.raises(ClarificationValidationError, match="is required"):
        validate_user_answers(schema, {})


def test_user_answers_validation_invalid_option() -> None:
    schema = validate_clarification_schema({
        "title": "Option Check",
        "questions": [
            {
                "id": "opt",
                "label": "Select",
                "type": "single_select",
                "options": [{"value": "a", "label": "A"}, {"value": "b", "label": "B"}],
            }
        ],
    })
    with pytest.raises(ClarificationValidationError, match="Invalid option 'c'"):
        validate_user_answers(schema, {"opt": "c"})


def test_format_clarification_response() -> None:
    schema = validate_clarification_schema({
        "title": "Report",
        "questions": [
            {
                "id": "length",
                "label": "Report Length",
                "type": "single_select",
                "options": [
                    {"value": "standard", "label": "Standard (5–7 pages)"},
                    {"value": "detailed", "label": "Detailed (10–15 pages)"},
                ],
            },
            {
                "id": "focus",
                "label": "Focus Areas",
                "type": "multi_select",
                "options": [
                    {"value": "arch", "label": "Technical Architecture"},
                    {"value": "impl", "label": "Real-world Implementation"},
                ],
            },
        ],
    })
    formatted = format_clarification_response(
        schema, {"length": "detailed", "focus": ["arch", "impl"]}
    )
    assert "Detailed (10–15 pages)" in formatted
    assert "Technical Architecture" in formatted
    assert '"length": "detailed"' in formatted


def test_interrupt_on_includes_clarification() -> None:
    assert "request_user_clarification" in INTERRUPT_ON
    assert INTERRUPT_ON["request_user_clarification"]["allowed_decisions"] == ["respond"]


def test_tool_selection_includes_clarification() -> None:
    # A report request should bind artifact tools including request_user_clarification
    selection = select_tools("Create a comprehensive report on Agentic AI")
    assert "request_user_clarification" in selection.names
    assert "create_artifact" in selection.names


def test_chat_approval_schema_supports_respond() -> None:
    req = ChatApprovalRequest(
        decisions=[
            ChatApprovalDecision(
                type="respond",
                message='{"length": "detailed"}',
                answers={"length": "detailed"},
            )
        ]
    )
    assert req.decisions[0].type == "respond"
    assert req.decisions[0].answers == {"length": "detailed"}
