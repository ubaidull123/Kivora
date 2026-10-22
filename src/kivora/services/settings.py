from __future__ import annotations

import contextlib

from pydantic import ValidationError
from sqlalchemy import select

from kivora.ai.provider import (
    PROVIDER_PRESETS,
    provider_requires_key,
    test_connection,
)
from kivora.core import secrets
from kivora.core.config import (
    AIConfig,
    ConfigValidationError,
    format_validation_errors,
)
from kivora.core.context import AppContext
from kivora.core.secrets import detect_key_provider
from kivora.models import Profile
from kivora.schemas import (
    AIConfigOut,
    AITestRequest,
    AITestResponse,
    ConfigOut,
    ConfigUpdate,
)
from kivora.services.time import validate_timezone


def _backfill_key_hint(context: AppContext) -> str | None:
    """Infer the provider from an existing stored key, once, without exposing it."""
    config = context.config
    if not config.ai.key_saved or config.ai.key_hint:
        return config.ai.key_hint

    hint = detect_key_provider(secrets.get_api_key())
    if hint:
        with contextlib.suppress(OSError):
            context.config_store.update({"ai": {"key_hint": hint}})
    return hint


def config_out(context: AppContext) -> ConfigOut:
    hint = _backfill_key_hint(context)
    config = context.config
    ai_data = config.ai.model_dump(exclude={"key_saved"})
    ai_data["has_api_key"] = config.ai.key_saved and secrets.available()
    ai_data["key_hint"] = hint
    return ConfigOut(
        profile_name=config.profile_name,
        timezone=config.timezone,
        theme=config.theme,
        locale=config.locale,
        backup_auto=config.backup_auto,
        backup_keep=config.backup_keep,
        ai=AIConfigOut(**ai_data),
        keyring_available=secrets.available(),
        data_dir=str(context.paths.root),
    )


def update_config(context: AppContext, update: ConfigUpdate) -> ConfigOut:
    patch: dict = {}
    for field in ("profile_name", "timezone", "theme", "locale", "backup_auto", "backup_keep"):
        value = getattr(update, field)
        if value is not None:
            patch[field] = value
    if update.timezone is not None:
        try:
            validate_timezone(update.timezone)
        except ValueError as exc:
            raise ConfigValidationError(
                [{"field": "timezone", "message": str(exc)}]
            ) from exc

    if update.ai is not None:
        patch["ai"] = update.ai.model_dump()

    if patch:
        context.config_store.update(patch)

    with context.db.session() as session:
        profile = session.scalar(select(Profile).limit(1))
        if profile is None:
            session.add(
                Profile(
                    name=context.config.profile_name or "Student",
                    timezone=context.config.timezone,
                )
            )
        else:
            profile.name = context.config.profile_name or profile.name
            profile.timezone = context.config.timezone
        session.commit()

    return config_out(context)


def set_api_key(context: AppContext, api_key: str) -> ConfigOut:
    key = api_key.strip()
    secrets.set_api_key(key)
    context.config_store.update(
        {"ai": {"key_saved": True, "key_hint": detect_key_provider(key)}}
    )
    return config_out(context)


def clear_api_key(context: AppContext) -> ConfigOut:
    secrets.delete_api_key()
    context.config_store.update({"ai": {"key_saved": False, "key_hint": None}})
    return config_out(context)


def test_ai(
    context: AppContext, request: AITestRequest | None = None
) -> AITestResponse:
    saved = context.config.ai

    if request is None:
        config = saved
    else:
        try:
            config = AIConfig(
                enabled=True,
                provider=request.provider or saved.provider,
                base_url=(
                    request.base_url
                    if request.base_url is not None
                    else saved.base_url
                ),
                model=request.model if request.model is not None else saved.model,
                temperature=(
                    request.temperature
                    if request.temperature is not None
                    else saved.temperature
                ),
                max_tokens=(
                    request.max_tokens
                    if request.max_tokens is not None
                    else saved.max_tokens
                ),
            )
        except ValidationError as exc:
            raise ConfigValidationError(format_validation_errors(exc)) from exc

    if not config.base_url.strip() or not config.model.strip():
        return AITestResponse(ok=False, message="Add a base URL and model first.")

    requires_key = provider_requires_key(config.provider)
    if request is not None and request.api_key:
        key = request.api_key.strip()
    elif requires_key:
        key = secrets.get_api_key()
    else:
        # Local and custom OpenAI-compatible endpoints may not need a key.
        # Do not touch the OS credential store in that case.
        key = None

    if not key and requires_key:
        return AITestResponse(ok=False, message="Add an API key first.")

    hint = detect_key_provider(key)
    if (
        hint
        and config.provider in {"openai", "openrouter", "groq"}
        and hint != config.provider
    ):
        if hint == "anthropic":
            return AITestResponse(
                ok=False,
                message=(
                    "This key looks like an Anthropic key. Kivora currently "
                    "uses OpenAI-compatible endpoints."
                ),
            )
        label = str(PROVIDER_PRESETS.get(hint, {}).get("label", hint))
        return AITestResponse(
            ok=False,
            message=(
                f"This key looks like it belongs to {label}. Switch the "
                f"provider to {label} and try again."
            ),
            suggested_provider=hint,
        )

    result = test_connection(config, key)
    return AITestResponse(
        ok=result.ok,
        message=result.message,
        latency_ms=result.latency_ms,
        model=result.model,
    )
