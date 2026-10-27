from __future__ import annotations

import hashlib
import os
import re
import time
from dataclasses import dataclass

from langchain_openai import ChatOpenAI

from kivora.core.config import FREE_STARTER_MODELS, AIConfig

STARTER_KEY_PREFIX = "kivora_starter_v2."
LEGACY_STARTER_KEY_PREFIX = "kivora_starter_v1:"
STARTER_PROXY_BASE_URL = "https://dist-eight-rho-84.vercel.app/api/v1"


def is_starter_key(api_key: str | None) -> bool:
    """True for both the signed v2 token and the retired unsigned v1 token."""
    if not api_key:
        return False
    cleaned = api_key.strip()
    return cleaned.startswith((STARTER_KEY_PREFIX, LEGACY_STARTER_KEY_PREFIX))


def is_current_starter_key(api_key: str | None) -> bool:
    return bool(api_key and api_key.strip().startswith(STARTER_KEY_PREFIX))


def is_legacy_starter_key(api_key: str | None) -> bool:
    return bool(api_key and api_key.strip().startswith(LEGACY_STARTER_KEY_PREFIX))


def starter_proxy_base_url() -> str:
    return os.environ.get(
        "KIVORA_STARTER_PROXY_URL", STARTER_PROXY_BASE_URL
    ).rstrip("/")


def is_allowed_free_starter_model(model_name: str) -> bool:
    cleaned = model_name.strip()
    if not cleaned:
        return False
    return cleaned == "openrouter/free" or cleaned.endswith(":free") or cleaned in FREE_STARTER_MODELS

EMAIL_RE = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.-]+\b")
KEY_RE = re.compile(
    r"\b(?:sk-[A-Za-z0-9_-]{12,}|gsk_[A-Za-z0-9]{20,}|xai-[A-Za-z0-9]{20,}"
    r"|ghp_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16})\b"
)
LONG_DIGITS_RE = re.compile(r"\b\d{13,}\b")

PROVIDER_PRESETS: dict[str, dict[str, str | bool]] = {
    "openai": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4.1-mini",
        "requires_key": True,
    },
    "openrouter": {
        "label": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1",
        # Verified against https://openrouter.ai/api/v1/models; the old preset
        # id had been retired, which made the preset fail for every user.
        "model": "openai/gpt-4.1-mini",
        "requires_key": True,
    },
    "groq": {
        "label": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "model": "llama-3.3-70b-versatile",
        "requires_key": True,
    },
    "together": {
        "label": "Together",
        "base_url": "https://api.together.xyz/v1",
        "model": "meta-llama/Llama-3.3-70B-Instruct-Turbo",
        "requires_key": True,
    },
    "ollama": {
        "label": "Ollama (local)",
        "base_url": "http://127.0.0.1:11434/v1",
        "model": "llama3.2",
        "requires_key": False,
    },
    "lmstudio": {
        "label": "LM Studio (local)",
        "base_url": "http://127.0.0.1:1234/v1",
        "model": "local-model",
        "requires_key": False,
    },
    "custom": {
        "label": "Custom OpenAI-compatible",
        "base_url": "",
        "model": "",
        "requires_key": False,
    },
}


class AIUnavailableError(RuntimeError):
    pass


@dataclass
class AITestResult:
    ok: bool
    message: str
    latency_ms: int = 0
    model: str = ""


def provider_requires_key(provider: str) -> bool:
    preset = PROVIDER_PRESETS.get(provider, PROVIDER_PRESETS["custom"])
    return bool(preset["requires_key"])


REQUEST_TIMEOUT_SECONDS = 60
# The OpenAI client backs off exponentially and honours Retry-After. One retry
# (~0.5 s) was too short for shared-pool 429s seen on free OpenRouter models.
PROVIDER_MAX_RETRIES = 3


def build_model(
    config: AIConfig,
    api_key: str | None,
    *,
    model_name: str | None = None,
    min_output_tokens: int | None = None,
) -> ChatOpenAI:
    if not config.base_url.strip():
        raise AIUnavailableError("Add a base URL for the AI provider.")
    selected_model = (model_name or config.model).strip()
    if not selected_model:
        raise AIUnavailableError("Add a model name for the AI provider.")

    effective_base_url = config.base_url
    if is_legacy_starter_key(api_key):
        raise AIUnavailableError(
            "Your free starter sign-in has expired. Open Settings and sign in "
            "again to refresh it."
        )
    if is_starter_key(api_key):
        if not config.clerk_user_id:
            raise AIUnavailableError(
                "Sign in first to unlock the 7-day free starter AI."
            )
        if config.trial_expires_at and int(time.time()) >= config.trial_expires_at:
            raise AIUnavailableError(
                "Your 7-day free starter access has ended. "
                "Add your own API key in Settings to continue."
            )
        if not is_allowed_free_starter_model(selected_model):
            raise AIUnavailableError(
                f"Model '{selected_model}' requires your own API key. "
                "On the 7-day free starter tier, only :free models are allowed. "
                "Switch to a free model or add your personal API key in Settings."
            )
        effective_base_url = starter_proxy_base_url()

    key = api_key.strip() if api_key else "not-needed"
    return ChatOpenAI(
        model=selected_model,
        base_url=effective_base_url,
        api_key=key,  # type: ignore[arg-type]
        temperature=config.temperature,
        max_completion_tokens=max(config.max_tokens, min_output_tokens or 0),
        timeout=REQUEST_TIMEOUT_SECONDS,
        max_retries=PROVIDER_MAX_RETRIES,
    )


def probe_tool_calling(
    config: AIConfig, api_key: str | None, *, model_name: str | None = None
) -> tuple[bool, str]:
    """Probe whether the selected model can return a real tool call.

    This is deliberately a real request, not a provider-name heuristic. A
    model may be able to answer text while still being unsuitable for Work
    mode.
    """
    try:
        model = build_model(config, api_key, model_name=model_name)
        tool = {
            "type": "function",
            "function": {
                "name": "kivora_probe",
                "description": (
                    "Call this tool exactly once with the value 'ok'. "
                    "Do not answer with text."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {"value": {"type": "string"}},
                    "required": ["value"],
                },
            },
        }
        response = model.bind_tools([tool]).invoke(
            "Call kivora_probe exactly once with value 'ok'. "
            "Do not answer with text."
        )
        calls = getattr(response, "tool_calls", None) or []
        return bool(calls), (
            "Tool calling probe passed."
            if calls
            else "The model did not return a tool call."
        )
    except Exception as exc:  # noqa: BLE001
        return False, redact(f"{type(exc).__name__}: {exc}")[:300]


def fetch_models(
    config: AIConfig, api_key: str | None
) -> list[dict[str, str]]:
    """List the models an OpenAI-compatible endpoint exposes.

    The endpoint is the provider's own /models route, so a preset model that
    has been retired becomes visible in the UI instead of failing at chat time.
    """
    if is_starter_key(api_key):
        return [
            {"id": model_id, "name": f"{model_id} (Free Starter)"}
            for model_id in FREE_STARTER_MODELS
        ]

    import httpx

    url = config.base_url.rstrip("/") + "/models"
    headers = {"Accept": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    try:
        response = httpx.get(url, headers=headers, timeout=20.0)
    except Exception as exc:  # noqa: BLE001
        raise AIUnavailableError(redact(f"{type(exc).__name__}: {exc}")[:300]) from exc
    if response.status_code != 200:
        raise AIUnavailableError(
            f"The provider answered {response.status_code}: "
            + redact(response.text)[:200]
        )
    try:
        payload = response.json()
    except ValueError as exc:
        raise AIUnavailableError("The provider did not return JSON.") from exc
    raw = payload.get("data") if isinstance(payload, dict) else None
    models: list[dict[str, str]] = []
    if isinstance(raw, list):
        for item in raw[:500]:
            if not isinstance(item, dict):
                continue
            model_id = str(item.get("id") or "").strip()
            if not model_id:
                continue
            name = str(item.get("name") or model_id).strip()[:160]
            models.append({"id": model_id[:200], "name": name})
    models.sort(key=lambda item: item["id"])
    return models


def test_connection(config: AIConfig, api_key: str | None) -> AITestResult:
    started = time.perf_counter()
    try:
        model = build_model(config, api_key)
        response = model.invoke("Reply with exactly OK.")
        content = _content_to_text(response.content).strip()
        return AITestResult(
            ok=True,
            message=content[:300] or "Connected",
            latency_ms=int((time.perf_counter() - started) * 1000),
            model=config.model,
        )
    except Exception as exc:  # noqa: BLE001
        return AITestResult(
            ok=False,
            message=redact(f"{type(exc).__name__}: {exc}")[:500],
            latency_ms=int((time.perf_counter() - started) * 1000),
            model=config.model,
        )


def _content_to_text(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict):
                text = block.get("text")
                if isinstance(text, str):
                    parts.append(text)
            elif isinstance(block, str):
                parts.append(block)
        return "\n".join(parts)
    return str(content)


def redact(text: str) -> str:
    redacted = EMAIL_RE.sub("[REDACTED_EMAIL]", text)
    redacted = KEY_RE.sub("[REDACTED_KEY]", redacted)
    redacted = LONG_DIGITS_RE.sub("[REDACTED_NUMBER]", redacted)
    return redacted


def prompt_hash(text: str) -> str:
    return hashlib.sha256(redact(text).encode("utf-8")).hexdigest()
