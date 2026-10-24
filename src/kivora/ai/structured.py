from __future__ import annotations

import json
import re
from typing import Any

from pydantic import BaseModel


class StructuredInvocationError(RuntimeError):
    pass


def invoke_structured[T: BaseModel](
    model: Any,
    schema: type[T],
    messages: list[Any],
) -> tuple[T, Any]:
    """Use LangChain structured output, with a JSON fallback for providers
    that do not implement function calling or JSON schemas.

    Structured extraction must never stream: a caller's streaming context
    (e.g. the Work agent's token stream, whose callbacks propagate through
    context vars into nested calls) makes ``with_structured_output`` return
    unparsed streamed content. Disable streaming for the structured call
    and for the JSON fallback.
    """
    call_model = model

    if hasattr(model, "model_copy"):
        try:
            call_model = model.model_copy(update={"disable_streaming": True})
        except Exception:  # noqa: BLE001 - non-pydantic models keep as-is
            call_model = model


    try:
        runnable = call_model.with_structured_output(schema, include_raw=True)
        result = runnable.invoke(messages, config={"callbacks": []})
        if isinstance(result, dict):
            parsed = result.get("parsed")
            raw = result.get("raw")
            if isinstance(parsed, schema):
                return parsed, raw
            if parsed is not None:
                return schema.model_validate(parsed), raw
        elif isinstance(result, schema):
            return result, None
    except Exception:  # noqa: BLE001 - provider may not support structured output
        pass

    schema_json = json.dumps(schema.model_json_schema(), separators=(",", ":"))
    fallback_messages = list(messages) + [
        (
            "human",
            "Return only one JSON object that matches this JSON schema exactly.\n"
            f"{schema_json}\n"
            "Use the schema's field names. Do not wrap it in Markdown or add "
            "commentary.",
        )
    ]
    raw = call_model.invoke(fallback_messages, config={"callbacks": []})
    content = _content_to_text(getattr(raw, "content", raw))
    payload = _extract_json(content)
    try:
        parsed = schema.model_validate_json(payload)
    except Exception as exc:  # noqa: BLE001
        raise StructuredInvocationError(
            "The provider returned an invalid structured response"
        ) from exc
    return parsed, raw


def _content_to_text(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict) and isinstance(block.get("text"), str):
                parts.append(block["text"])
            elif isinstance(block, str):
                parts.append(block)
        return "\n".join(parts)
    return str(content)


def _extract_json(content: str) -> str:
    text = content.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    start = text.find("{")
    end = text.rfind("}")
    if start >= 0 and end > start:
        return text[start : end + 1]
    return text


def usage_from_raw(raw: Any) -> tuple[int, int]:
    usage = getattr(raw, "usage_metadata", None) or {}
    input_tokens = int(usage.get("input_tokens", 0) or 0)
    output_tokens = int(usage.get("output_tokens", 0) or 0)
    if input_tokens or output_tokens:
        return input_tokens, output_tokens

    metadata = getattr(raw, "response_metadata", None) or {}
    token_usage = metadata.get("token_usage", {}) if isinstance(metadata, dict) else {}
    return (
        int(token_usage.get("prompt_tokens", 0) or 0),
        int(token_usage.get("completion_tokens", 0) or 0),
    )
