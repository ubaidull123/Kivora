"""Categorised Agent failures (spec §11).

Every failed run gets: a category, safe user text, an actionable next step, an
internal trace id, a ``recoverable`` flag and a redacted diagnostic record that
keeps the real Python traceback. The UI never has to show a bare "failed".

Categories are the spec's catalogue plus three provider-side extensions that
the real logs showed are needed to give actionable advice
(``provider_model_unavailable``, ``provider_unavailable``, ``context_length``).
"""

from __future__ import annotations

import json
import logging
import re
import traceback
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from threading import Lock
from typing import Any

from kivora.ai.provider import redact
from kivora.core.ids import new_id

logger = logging.getLogger(__name__)

DIAGNOSTICS_FILE = "agent-diagnostics.jsonl"
_MAX_DIAGNOSTIC_BYTES = 5_000_000
_write_lock = Lock()

CATEGORIES: dict[str, dict[str, Any]] = {
    "provider_auth": {
        "message": "The AI provider rejected your API key.",
        "next_step": "Open Settings, re-enter the API key for this provider, and run Test connection.",
        "recoverable": False,
    },
    "provider_rate_limit": {
        "message": "The AI provider is rate-limiting requests right now.",
        "next_step": "Wait a minute and retry, pick a different model, or add your own personal API key in Settings for higher limits.",
        "recoverable": True,
    },
    "provider_model_unavailable": {
        "message": "The selected model is not available from this provider.",
        "next_step": "Open Settings, refresh the model list, and choose a model that is still offered.",
        "recoverable": False,
    },
    "provider_unavailable": {
        "message": "The AI provider reported an internal error.",
        "next_step": "Retry in a moment. If it persists, check the provider's status page or choose another model.",
        "recoverable": True,
    },
    "context_length": {
        "message": "The conversation or attached context is too large for this model.",
        "next_step": "Start a new conversation, narrow the context, or choose a model with a larger context window.",
        "recoverable": True,
    },
    "model_not_tool_capable": {
        "message": "This model cannot call tools, so Work mode cannot use it.",
        "next_step": "Switch to Ask for this model, or choose a tool-capable model for Work.",
        "recoverable": False,
    },
    "tool_validation": {
        "message": "The model sent a tool request that did not match the tool's input rules.",
        "next_step": "Retry the task. If it repeats, rephrase the request or choose a more capable model.",
        "recoverable": True,
    },
    "tool_permission_denied": {
        "message": "A tool was blocked because it needs permission you have not granted.",
        "next_step": "Grant access to the folder or capability in the approval prompt, or narrow the task.",
        "recoverable": True,
    },
    "tool_timeout": {
        "message": "A tool took too long and was stopped.",
        "next_step": "Retry with a smaller input, or split the task into steps.",
        "recoverable": True,
    },
    "sandbox_unavailable": {
        "message": "Code execution is not available on this system.",
        "next_step": "Continue without running code, or see the Settings page for the isolation requirements.",
        "recoverable": False,
    },
    "artifact_generation": {
        "message": "Kivora could not generate the requested file.",
        "next_step": "Retry the request. Partial output was kept; ask for a simpler format if it repeats.",
        "recoverable": True,
    },
    "artifact_validation": {
        "message": "The generated file failed its quality checks and was not delivered as final.",
        "next_step": "Open the validation details, then ask the Agent to repair the listed problems.",
        "recoverable": True,
    },
    "checkpoint_corrupt": {
        "message": "The saved state for this run could not be read.",
        "next_step": "Start a new attempt. Your conversation and files are unaffected.",
        "recoverable": True,
    },
    "session_not_found": {
        "message": "This conversation or run no longer exists.",
        "next_step": "Refresh the page and pick a conversation from the history list.",
        "recoverable": False,
    },
    "network_error": {
        "message": "Kivora could not reach the AI provider.",
        "next_step": "Check your internet connection or the endpoint URL in Settings, then retry.",
        "recoverable": True,
    },
    "cancelled": {
        "message": "The run was cancelled.",
        "next_step": "Send the message again whenever you want to continue.",
        "recoverable": True,
    },
    "unknown": {
        "message": "Something unexpected went wrong inside the Agent.",
        "next_step": "Retry once. If it repeats, share the trace id below with support; the full detail is in the local diagnostics log.",
        "recoverable": False,
    },
}


@dataclass(frozen=True)
class AgentFailure:
    """A user-presentable failure. ``trace_id`` keys the diagnostic record."""

    category: str
    user_message: str
    next_step: str
    recoverable: bool
    trace_id: str
    exception_type: str = ""
    detail: str = ""

    def public(self) -> dict[str, Any]:
        """The safe subset sent to the UI and stored on the run."""
        return {
            "category": self.category,
            "message": self.user_message,
            "next_step": self.next_step,
            "recoverable": self.recoverable,
            "trace_id": self.trace_id,
        }

    def as_dict(self) -> dict[str, Any]:
        return asdict(self)


class AgentFailureError(RuntimeError):
    """Carries an already-classified failure through service boundaries."""

    def __init__(self, failure: AgentFailure) -> None:
        super().__init__(failure.user_message)
        self.failure = failure


def make_failure(
    category: str,
    *,
    user_message: str | None = None,
    next_step: str | None = None,
    recoverable: bool | None = None,
    exception_type: str = "",
    detail: str = "",
    trace_id: str | None = None,
) -> AgentFailure:
    spec = CATEGORIES.get(category, CATEGORIES["unknown"])
    return AgentFailure(
        category=category if category in CATEGORIES else "unknown",
        user_message=user_message or spec["message"],
        next_step=next_step or spec["next_step"],
        recoverable=spec["recoverable"] if recoverable is None else recoverable,
        trace_id=trace_id or new_id(),
        exception_type=exception_type,
        detail=redact(detail)[:500],
    )


def _chain(exc: BaseException) -> list[BaseException]:
    seen: set[int] = set()
    chain: list[BaseException] = []
    current: BaseException | None = exc
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        chain.append(current)
        current = current.__cause__ or current.__context__
    return chain


def _status_code(exc: BaseException) -> int | None:
    code = getattr(exc, "status_code", None)
    if isinstance(code, int):
        return code
    response = getattr(exc, "response", None)
    code = getattr(response, "status_code", None)
    return code if isinstance(code, int) else None


_CONTEXT_RE = re.compile(
    r"context[ _]?(length|window)|maximum context|too many tokens|token limit|"
    r"exceeds the context",
    re.IGNORECASE,
)


def _category_for(exc: BaseException) -> str | None:  # noqa: PLR0911, PLR0912
    name = type(exc).__name__
    message = str(exc)
    status = _status_code(exc)

    if isinstance(exc, NotImplementedError) and "bind_tools" in message:
        return "model_not_tool_capable"
    if _CONTEXT_RE.search(message) or name == "OpenAIAPIContextOverflowError":
        return "context_length"
    if status in {401, 403} or name in {
        "AuthenticationError",
        "PermissionDeniedError",
        "OpenAIAuthenticationError",
        "OpenAIPermissionDeniedError",
    }:
        return "provider_auth"
    if status in {402, 429} or name in {"RateLimitError", "OpenAIRateLimitError"}:
        return "provider_rate_limit"
    if status == 404 or name in {"NotFoundError", "OpenAIModelNotFoundError"}:
        return "provider_model_unavailable"
    if (status is not None and status >= 500) or name in {
        "InternalServerError",
        "OpenAIAPIError",
    }:
        return "provider_unavailable"
    if name in {
        "APIConnectionError",
        "APITimeoutError",
        "OpenAIConnectionError",
        "OpenAITimeoutError",
        "ConnectError",
        "ConnectTimeout",
        "ReadTimeout",
        "RemoteProtocolError",
        "ConnectionError",
    } or isinstance(exc, (ConnectionError, TimeoutError)):
        return "network_error"
    if name in {"ToolException", "ToolInvocationError"} or (
        name == "ValidationError" and "tool" in message.lower()
    ):
        return "tool_validation"
    if name in {"PermissionError"} and "kivora" in message.lower():
        return "tool_permission_denied"
    # LangGraph checkpoint reads/writes fail with sqlite/pickle errors.
    frames = traceback.extract_tb(exc.__traceback__)
    in_checkpointer = any("langgraph/checkpoint" in frame.filename for frame in frames)
    if in_checkpointer:
        return "checkpoint_corrupt"
    return None


def classify_exception(exc: BaseException) -> AgentFailure:
    """Map any exception to a categorised failure.

    The cause chain is walked so a wrapper (``RuntimeError`` from a worker
    thread, ``from None`` re-raises excluded) does not hide the provider error.
    """
    for candidate in _chain(exc):
        category = _category_for(candidate)
        if category is not None:
            return make_failure(
                category,
                exception_type=type(candidate).__name__,
                detail=f"{type(candidate).__name__}: {candidate}",
            )
    return make_failure(
        "unknown",
        exception_type=type(exc).__name__,
        detail=f"{type(exc).__name__}: {exc}",
    )


# Existing service-level codes keep their meaning but gain actionable text.
def failure_for_code(code: str, message: str) -> AgentFailure:
    """Wrap a legacy ``error_code`` + message so every failure is structured."""
    if code in CATEGORIES:
        return make_failure(code, user_message=message or None)
    if code == "ai_disabled":
        return make_failure(
            "provider_auth",
            user_message=message,
            next_step="Open Settings and connect an AI provider.",
            recoverable=False,
        )
    if code == "agent_budget_exceeded":
        return make_failure(
            "tool_timeout",
            user_message=message,
            next_step="Narrow the task or split it into steps, then retry.",
        )
    if code == "invalid_chat_request":
        return make_failure(
            "tool_validation",
            user_message=message,
            next_step="Adjust the request or the selected context, then send it again.",
        )
    if code in {"rate_limited", "daily_token_cap"} or code.endswith("_quota"):
        return make_failure(
            "provider_rate_limit",
            user_message=message,
            next_step="Wait for the limit to reset, or raise it in Settings.",
        )
    if code in {"ai_unavailable"}:
        return make_failure(
            "provider_unavailable",
            user_message=message,
            next_step="Check Settings (endpoint, key, model) and retry.",
        )
    if code == "tool_calling_unsupported":
        return make_failure("model_not_tool_capable", user_message=message or None)
    return make_failure("unknown", user_message=message or None)


def write_diagnostic(
    logs_dir: Path,
    failure: AgentFailure,
    exc: BaseException | None,
    *,
    run_id: str | None = None,
    context: dict[str, Any] | None = None,
) -> Path | None:
    """Append a redacted diagnostic record (with traceback) as JSON Lines.

    Never raises: diagnostics must not turn one failure into two.
    """
    record: dict[str, Any] = {
        "timestamp": datetime.now(UTC).isoformat(),
        "trace_id": failure.trace_id,
        "run_id": run_id,
        "category": failure.category,
        "recoverable": failure.recoverable,
        "exception_type": failure.exception_type or (type(exc).__name__ if exc else ""),
        "detail": failure.detail,
        "traceback": redact(
            "".join(traceback.format_exception(exc)) if exc is not None else ""
        )[:20_000],
        "context": context or {},
    }
    path = logs_dir / DIAGNOSTICS_FILE
    try:
        logs_dir.mkdir(parents=True, exist_ok=True)
        with _write_lock:
            if path.exists() and path.stat().st_size > _MAX_DIAGNOSTIC_BYTES:
                path.replace(path.with_suffix(".jsonl.1"))
            with path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        return path
    except OSError:
        logger.warning("Could not write agent diagnostics", exc_info=True)
        return None
