"""Structured clarification system for Kivora Agent.

Enables the agent to present interactive questions (single-select, multi-select,
dropdown, text, number, date) before generating artifacts when requirements are
ambiguous or missing.
"""

from __future__ import annotations

import html
import json
import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

QuestionType = Literal[
    "single_select",
    "multi_select",
    "dropdown",
    "short_text",
    "long_text",
    "numeric",
    "date",
]


class QuestionOption(BaseModel):
    value: str = Field(min_length=1, max_length=120)
    label: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=300)

    @field_validator("value", "label", mode="after")
    @classmethod
    def sanitize_text(cls, v: str) -> str:
        # Strip potential script/html tags
        cleaned = re.sub(r"<[^>]*>", "", v).strip()
        return html.escape(cleaned)


class ClarificationQuestion(BaseModel):
    id: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=200)
    type: QuestionType = "single_select"
    required: bool = False
    options: list[QuestionOption] = Field(default_factory=list)
    default: Any | None = None
    placeholder: str | None = Field(default=None, max_length=200)
    min_value: float | None = None
    max_value: float | None = None
    help_text: str | None = Field(default=None, max_length=300)

    @field_validator("id", mode="after")
    @classmethod
    def validate_id(cls, v: str) -> str:
        cleaned = re.sub(r"[^a-zA-Z0-9_\-]", "", v).strip()
        if not cleaned:
            raise ValueError("Question id must contain alphanumeric characters")
        return cleaned

    @field_validator("label", mode="after")
    @classmethod
    def sanitize_label(cls, v: str) -> str:
        cleaned = re.sub(r"<[^>]*>", "", v).strip()
        return cleaned


class ClarificationRequest(BaseModel):
    type: Literal["clarification"] = "clarification"
    title: str = Field(default="Customize your deliverable", max_length=200)
    description: str = Field(default="", max_length=1_000)
    artifact_type: str | None = Field(default=None, max_length=64)
    questions: list[ClarificationQuestion] = Field(min_length=1, max_length=6)

    @field_validator("title", "description", mode="after")
    @classmethod
    def sanitize_strings(cls, v: str) -> str:
        return re.sub(r"<script[^>]*>.*?</script>", "", v, flags=re.IGNORECASE | re.DOTALL).strip()


class ClarificationValidationError(ValueError):
    """Raised when an agent clarification schema or user answer is invalid."""


def validate_clarification_schema(data: dict[str, Any]) -> ClarificationRequest:
    """Validate and sanitize an agent-generated clarification request."""
    if not isinstance(data, dict):
        raise ClarificationValidationError("Clarification data must be an object.")
    try:
        req = ClarificationRequest.model_validate(data)
    except Exception as exc:
        raise ClarificationValidationError(f"Invalid clarification schema: {exc}") from exc

    # Validate that selection questions have at least 2 options
    for q in req.questions:
        if q.type in ("single_select", "multi_select", "dropdown") and len(q.options) < 2:
            raise ClarificationValidationError(
                f"Question '{q.id}' of type '{q.type}' must have at least 2 options."
            )
    return req


def validate_user_answers(
    schema: ClarificationRequest,
    answers: dict[str, Any],
) -> dict[str, Any]:
    """Validate user submitted answers against the clarification schema.

    Returns the cleaned, validated answers dictionary.
    """
    if not isinstance(answers, dict):
        raise ClarificationValidationError("Answers must be a JSON object mapping question IDs to values.")

    cleaned: dict[str, Any] = {}
    q_map = {q.id: q for q in schema.questions}

    for q_id, q in q_map.items():
        val = answers.get(q_id)
        if val is None or val == "" or (isinstance(val, list) and len(val) == 0):
            if q.required:
                raise ClarificationValidationError(f"Question '{q.label}' is required.")
            # Use default if available
            if q.default is not None:
                cleaned[q_id] = q.default
            continue

        if q.type in ("single_select", "dropdown"):
            valid_vals = {opt.value for opt in q.options}
            if str(val) not in valid_vals:
                raise ClarificationValidationError(
                    f"Invalid option '{val}' for question '{q.label}'. Allowed: {', '.join(valid_vals)}"
                )
            cleaned[q_id] = str(val)

        elif q.type == "multi_select":
            if not isinstance(val, list):
                val = [val]
            valid_vals = {opt.value for opt in q.options}
            chosen = [str(item) for item in val if str(item) in valid_vals]
            if q.required and not chosen:
                raise ClarificationValidationError(f"At least one option required for '{q.label}'.")
            cleaned[q_id] = chosen

        elif q.type == "numeric":
            try:
                if not isinstance(val, (int, float, str)):
                    raise ClarificationValidationError(
                        f"Value for '{q.label}' must be a number."
                    )
                num = float(val)
                if q.min_value is not None and num < q.min_value:
                    raise ClarificationValidationError(f"Value for '{q.label}' must be at least {q.min_value}.")
                if q.max_value is not None and num > q.max_value:
                    raise ClarificationValidationError(f"Value for '{q.label}' must be at most {q.max_value}.")
                cleaned[q_id] = int(num) if num.is_integer() else num
            except (ValueError, TypeError) as exc:
                raise ClarificationValidationError(f"'{val}' is not a valid number for '{q.label}'.") from exc

        elif q.type in ("short_text", "long_text"):
            cleaned[q_id] = str(val).strip()[:2000]

        elif q.type == "date":
            date_str = str(val).strip()
            # Simple ISO date validation YYYY-MM-DD
            if not re.match(r"^\d{4}-\d{2}-\d{2}$", date_str):
                raise ClarificationValidationError(f"Invalid date format for '{q.label}'. Expected YYYY-MM-DD.")
            cleaned[q_id] = date_str

    return cleaned


def format_clarification_response(
    schema: ClarificationRequest,
    answers: dict[str, Any],
) -> str:
    """Format answers into an unambiguous context string and JSON for the model."""
    lines = ["The user responded to your clarification questions:"]
    q_map = {q.id: q for q in schema.questions}

    for q_id, q in q_map.items():
        ans = answers.get(q_id)
        if ans is None:
            continue
        if q.type in ("single_select", "dropdown"):
            opt_label = next((opt.label for opt in q.options if opt.value == ans), ans)
            lines.append(f"- **{q.label}**: {opt_label} (`{ans}`)")
        elif q.type == "multi_select":
            chosen_labels = [
                next((opt.label for opt in q.options if opt.value == item), item)
                for item in ans
            ]
            lines.append(f"- **{q.label}**: {', '.join(chosen_labels)} (`{ans}`)")
        else:
            lines.append(f"- **{q.label}**: {ans}")

    lines.append("\nStructured preferences (JSON):")
    lines.append(json.dumps(answers, indent=2))
    lines.append("\nPlease proceed with generating the artifact following these preferences strictly.")
    return "\n".join(lines)
