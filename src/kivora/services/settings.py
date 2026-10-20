from __future__ import annotations

from sqlalchemy import select

from kivora.ai.provider import (
    AIUnavailableError,
    provider_requires_key,
    test_connection,
)
from kivora.core import secrets
from kivora.core.context import AppContext
from kivora.models import Profile
from kivora.schemas import (
    AIConfigOut,
    AITestResponse,
    ConfigOut,
    ConfigUpdate,
)


def config_out(context: AppContext) -> ConfigOut:
    config = context.config
    return ConfigOut(
        profile_name=config.profile_name,
        timezone=config.timezone,
        theme=config.theme,
        locale=config.locale,
        ai=AIConfigOut(
            **config.ai.model_dump(exclude={"key_saved"}),
            has_api_key=config.ai.key_saved and secrets.available(),
        ),
        keyring_available=secrets.available(),
        data_dir=str(context.paths.root),
    )


def update_config(context: AppContext, update: ConfigUpdate) -> ConfigOut:
    patch: dict = {}
    for field in ("profile_name", "timezone", "theme", "locale"):
        value = getattr(update, field)
        if value is not None:
            patch[field] = value
    if update.ai is not None:
        patch["ai"] = update.ai.model_dump()

    if patch:
        context.config_store.update(patch)

    with context.db.session() as session:
        profile = session.scalar(select(Profile).limit(1))
        if profile is None:
            profile = Profile(
                name=context.config.profile_name or "Student",
                timezone=context.config.timezone,
            )
            session.add(profile)
        else:
            profile.name = context.config.profile_name or profile.name
            profile.timezone = context.config.timezone
        session.commit()

    return config_out(context)


def set_api_key(context: AppContext, api_key: str) -> ConfigOut:
    secrets.set_api_key(api_key.strip())
    context.config_store.update({"ai": {"key_saved": True}})
    return config_out(context)


def clear_api_key(context: AppContext) -> ConfigOut:
    secrets.delete_api_key()
    context.config_store.update({"ai": {"key_saved": False}})
    return config_out(context)


def test_ai(context: AppContext) -> AITestResponse:
    config = context.config.ai
    if not config.enabled:
        return AITestResponse(ok=False, message="Enable AI before testing the connection.")
    if not config.base_url.strip() or not config.model.strip():
        return AITestResponse(ok=False, message="Add a base URL and model first.")

    key = secrets.get_api_key()
    if not key and provider_requires_key(config.provider):
        return AITestResponse(ok=False, message="Add an API key first.")

    try:
        result = test_connection(config, key)
    except AIUnavailableError as exc:
        return AITestResponse(ok=False, message=str(exc))

    return AITestResponse(
        ok=result.ok,
        message=result.message,
        latency_ms=result.latency_ms,
        model=result.model,
    )
