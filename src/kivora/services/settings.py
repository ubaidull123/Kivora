from __future__ import annotations

import contextlib
import logging
import math
import os
import sys
import time
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import select

from kivora.ai.provider import (
    PROVIDER_PRESETS,
    STARTER_KEY_PREFIX,
    fetch_models,
    is_allowed_free_starter_model,
    is_current_starter_key,
    is_legacy_starter_key,
    is_starter_key,
    probe_tool_calling,
    provider_requires_key,
    starter_proxy_base_url,
    test_connection,
)
from kivora.core import secrets
from kivora.core.config import (
    FREE_STARTER_MODELS,
    AIConfig,
    ConfigValidationError,
    base_url_host,
    format_validation_errors,
)
from kivora.core.context import AppContext
from kivora.core.paths import (
    WORKSPACE_POINTER_FILE,
    AppPaths,
    default_install_dir,
    default_root,
    is_frozen,
    is_kivora_workspace,
)
from kivora.core.secrets import detect_key_provider
from kivora.models import Profile
from kivora.schemas import (
    AIConfigOut,
    AIModelOptionOut,
    AIModelProbeOut,
    AIModelsRequest,
    AIModelsResponse,
    AITestRequest,
    AITestResponse,
    ConfigOut,
    ConfigUpdate,
    SetupInstallRequest,
    SetupInstallResponse,
    StarterTrialActivateRequest,
    SupportReportOut,
    SupportReportRequest,
    UpdateCheckOut,
)
from kivora.services.time import validate_timezone

logger = logging.getLogger(__name__)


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


def probe_model(context: AppContext, model_id: str) -> AIModelProbeOut:
    config = context.config.ai
    if not config.enabled:
        return AIModelProbeOut(
            model_id=model_id,
            supports_tools=False,
            message="Save a provider and model first.",
        )
    selected = None
    if config.chat_models:
        selected = next((item for item in config.chat_models if item.id == model_id), None)
        if selected is None:
            return AIModelProbeOut(
                model_id=model_id,
                supports_tools=False,
                message="That model is not pinned.",
            )
        model_name = selected.model
    else:
        if model_id not in {"default", config.model}:
            return AIModelProbeOut(
                model_id=model_id,
                supports_tools=False,
                message="That model is not pinned.",
            )
        model_name = config.model
    key = secrets.get_api_key()
    if not key and provider_requires_key(config.provider):
        return AIModelProbeOut(
            model_id=model_id,
            supports_tools=False,
            message="Add an API key in Settings first.",
        )
    supported, message = probe_tool_calling(config, key, model_name=model_name)
    if config.chat_models:
        updated = [item.model_dump() for item in config.chat_models]
        for item in updated:
            if item["id"] == model_id:
                item["supports_tools"] = supported
        with contextlib.suppress(OSError):
            context.config_store.update({"ai": {"chat_models": updated}})
    return AIModelProbeOut(
        model_id=model_id,
        supports_tools=supported,
        message=message,
    )


def _sync_starter_trial_state(context: AppContext) -> tuple[bool, bool, int]:
    """Check 7-day starter trial status and auto-revoke expired starter keys."""
    ai = context.config.ai
    now = int(time.time())
    expires_at = ai.trial_expires_at
    stored_key = secrets.get_api_key() if ai.key_saved else None

    if is_legacy_starter_key(stored_key):
        # Older builds minted an unsigned token locally. Drop it and ask the
        # user to sign in again; the server keeps their trial clock.
        with contextlib.suppress(Exception):
            secrets.delete_api_key()
        with contextlib.suppress(OSError):
            context.config_store.update({"ai": {"key_saved": False, "key_hint": None}})
        stored_key = None

    using_starter = is_current_starter_key(stored_key)

    if expires_at is not None and now >= expires_at:
        if using_starter:
            with contextlib.suppress(Exception):
                secrets.delete_api_key()
            with contextlib.suppress(OSError):
                context.config_store.update({"ai": {"key_saved": False, "key_hint": None}})
            using_starter = False
        has_personal_key = bool(context.config.ai.key_saved and not using_starter)
        return False, not has_personal_key, 0

    if using_starter and expires_at is not None and ai.clerk_user_id:
        days_left = max(1, math.ceil((expires_at - now) / 86_400))
        return True, False, days_left

    days_left = (
        max(0, math.ceil((expires_at - now) / 86_400))
        if expires_at is not None and expires_at > now
        else 0
    )
    return False, False, days_left


#: Warn on a personal key after this many tokens in one day. Deliberately a
#: notice, never a block: the student pays their provider directly, so Kivora
#: has no business stopping them.
USAGE_NOTICE_TOKENS = 1_500_000


def _today_token_usage(context: AppContext) -> tuple[int, int]:
    from sqlalchemy import func

    from kivora.models import AgentRun, ChatRun
    from kivora.services.time import day_start_utc, local_today, timezone_or_utc

    timezone = timezone_or_utc(context.config.timezone)
    day_start = day_start_utc(local_today(timezone), timezone)
    with context.db.session() as session:
        chat_in, chat_out = (
            session.execute(
                select(
                    func.coalesce(func.sum(ChatRun.input_tokens), 0),
                    func.coalesce(func.sum(ChatRun.output_tokens), 0),
                ).where(ChatRun.started_at >= day_start)
            ).one()
            or (0, 0)
        )
        agent_in, agent_out = (
            session.execute(
                select(
                    func.coalesce(func.sum(AgentRun.input_tokens), 0),
                    func.coalesce(func.sum(AgentRun.output_tokens), 0),
                ).where(AgentRun.started_at >= day_start)
            ).one()
            or (0, 0)
        )
    return int(chat_in) + int(agent_in), int(chat_out) + int(agent_out)


def _usage_notice(input_tokens: int, output_tokens: int, *, personal_key: bool) -> str | None:
    """A heads-up for a personal key, never a limit."""
    if not personal_key:
        return None
    total = input_tokens + output_tokens
    if total < USAGE_NOTICE_TOKENS:
        return None
    return (
        f"Your own API key has used about {total:,} tokens today "
        f"({input_tokens:,} in, {output_tokens:,} out). Kivora will keep "
        "working — this is only a heads-up about provider cost."
    )


def config_out(context: AppContext) -> ConfigOut:
    trial_active, trial_expired, trial_days_remaining = _sync_starter_trial_state(context)
    hint = _backfill_key_hint(context)
    config = context.config
    stored_key = secrets.get_api_key()
    personal_key = bool(stored_key) and not is_starter_key(stored_key)
    input_tokens, output_tokens = _today_token_usage(context)
    ai_data = config.ai.model_dump(exclude={"key_saved"})
    ai_data["has_api_key"] = config.ai.key_saved and secrets.available()
    ai_data["key_hint"] = hint
    ai_data["trial_active"] = trial_active
    ai_data["trial_expired"] = trial_expired
    ai_data["trial_days_remaining"] = trial_days_remaining
    ai_data["free_models"] = list(FREE_STARTER_MODELS)
    # Informational only, and only for the student's own key: Kivora never
    # stops work on a personal key, it just says how much has gone out.
    ai_data["input_tokens_today"] = input_tokens
    ai_data["output_tokens_today"] = output_tokens
    ai_data["usage_notice"] = _usage_notice(
        input_tokens, output_tokens, personal_key=personal_key
    )
    return ConfigOut(
        profile_name=config.profile_name,
        timezone=config.timezone,
        theme=config.theme,
        locale=config.locale,
        backup_auto=config.backup_auto,
        backup_keep=config.backup_keep,
        onboarding_completed=config.onboarding_completed,
        install_dir=config.install_dir or str(default_install_dir()),
        ai=AIConfigOut(**ai_data),
        keyring_available=secrets.available(),
        data_dir=str(context.paths.root),
    )


def update_config(context: AppContext, update: ConfigUpdate) -> ConfigOut:
    patch: dict = {}
    for field in (
        "profile_name",
        "timezone",
        "theme",
        "locale",
        "backup_auto",
        "backup_keep",
        "onboarding_completed",
        "install_dir",
    ):
        value = getattr(update, field)
        if value is not None:
            patch[field] = value
    if update.timezone is not None:
        try:
            validate_timezone(update.timezone)
        except ValueError as exc:
            raise ConfigValidationError([{"field": "timezone", "message": str(exc)}]) from exc

    key_cleared = False
    if update.ai is not None:
        provided = update.ai.model_fields_set
        new_host = base_url_host(update.ai.base_url or "")
        old_host = base_url_host(context.config.ai.base_url)
        if (
            "base_url" in provided
            and new_host != old_host
            and context.config.ai.key_saved
        ):
            # A saved key must never follow the app to a different server.
            secrets.delete_api_key()
            key_cleared = True

        stored_key = None if key_cleared else secrets.get_api_key()
        if is_starter_key(stored_key):
            if "model" in provided and not is_allowed_free_starter_model(update.ai.model):
                raise ConfigValidationError(
                    [
                        {
                            "field": "ai.model",
                            "message": (
                                "Free starter access only allows free models "
                                "(:free or openrouter/free). Add your own API key "
                                "to use paid models."
                            ),
                        }
                    ]
                )
            if update.ai.chat_models:
                for idx, item in enumerate(update.ai.chat_models):
                    if not is_allowed_free_starter_model(item.model):
                        raise ConfigValidationError(
                            [
                                {
                                    "field": f"ai.chat_models.{idx}.model",
                                    "message": (
                                        f"Model '{item.model}' requires a personal API key. "
                                        "Only :free models are allowed on the 7-day starter plan."
                                    ),
                                }
                            ]
                        )

        # Only the fields the caller actually sent. AIConfigUpdate carries
        # defaults for every field, so dumping it whole would quietly reset
        # provider, base_url and every quota whenever one value changed.
        ai_patch = {
            key: value
            for key, value in update.ai.model_dump().items()
            if key in provided
        }
        patch["ai"] = ai_patch
        if key_cleared:
            patch["ai"]["key_saved"] = False
            patch["ai"]["key_hint"] = None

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
    context.config_store.update({"ai": {"key_saved": True, "key_hint": detect_key_provider(key)}})
    return config_out(context)


def clear_api_key(context: AppContext) -> ConfigOut:
    secrets.delete_api_key()
    context.config_store.update({"ai": {"key_saved": False, "key_hint": None}})
    return config_out(context)


def _mint_starter_session(clerk_session_token: str) -> dict:
    """Exchange a Clerk session token for a server-signed starter token.

    The hosted proxy verifies the Clerk session and decides when the trial
    started, so the desktop app can no longer mint this credential itself.
    """
    import httpx

    url = f"{starter_proxy_base_url()}/starter/session"
    try:
        response = httpx.post(
            url,
            headers={
                "Authorization": f"Bearer {clerk_session_token}",
                "Accept": "application/json",
            },
            timeout=20.0,
        )
    except Exception as exc:  # noqa: BLE001
        raise ConfigValidationError(
            [
                {
                    "field": "starter_trial",
                    "message": (
                        "Could not reach the Kivora sign-in service. Check your "
                        "internet connection and try again."
                    ),
                }
            ]
        ) from exc

    if response.status_code != 200:
        message = "Could not verify your sign-in. Please try again."
        with contextlib.suppress(ValueError):
            payload = response.json()
            error = payload.get("error") if isinstance(payload, dict) else None
            if isinstance(error, dict) and isinstance(error.get("message"), str):
                message = error["message"]
        raise ConfigValidationError(
            [{"field": "starter_trial", "message": message}]
        )

    try:
        data = response.json()
    except ValueError as exc:
        raise ConfigValidationError(
            [
                {
                    "field": "starter_trial",
                    "message": "The Kivora sign-in service returned an unexpected response.",
                }
            ]
        ) from exc

    token = data.get("token") if isinstance(data, dict) else None
    user_id = str(data.get("user_id") or "").strip() if isinstance(data, dict) else ""
    user_email = (
        str(data.get("email") or "").strip().lower() if isinstance(data, dict) else ""
    )
    started_at = data.get("trial_started_at") if isinstance(data, dict) else None
    expires_at = data.get("trial_expires_at") if isinstance(data, dict) else None
    if (
        not isinstance(token, str)
        or not token.startswith(STARTER_KEY_PREFIX)
        or user_id and not user_id.startswith("user_")
        or "@" not in user_email
        or not isinstance(started_at, int)
        or not isinstance(expires_at, int)
        or expires_at <= started_at
    ):
        raise ConfigValidationError(
            [
                {
                    "field": "starter_trial",
                    "message": "The Kivora sign-in service returned an unexpected response.",
                }
            ]
        )

    return {
        "token": token,
        "user_id": user_id,
        "email": user_email,
        "started_at": started_at,
        "expires_at": expires_at,
    }


def activate_starter_trial(context: AppContext, request: StarterTrialActivateRequest) -> ConfigOut:
    """Activate 7-day free starter AI access for a Clerk-authenticated user."""
    user_id = request.clerk_user_id.strip()
    user_email = request.clerk_user_email.strip().lower()
    if (
        user_id and not user_id.startswith("user_")
        or len(user_id) < 8
        or not user_email
        or "@" not in user_email
        or "." not in user_email.split("@")[1]
    ):
        raise ConfigValidationError(
            [
                {
                    "field": "clerk_user_email",
                    "message": "Valid verified email authentication is required.",
                }
            ]
        )

    session_token = (request.clerk_session_token or "").strip()
    if not session_token:
        raise ConfigValidationError(
            [
                {
                    "field": "starter_trial",
                    "message": (
                        "Your sign-in could not be verified. Return to Settings "
                        "and sign in again."
                    ),
                }
            ]
        )

    minted = _mint_starter_session(session_token)
    user_id = minted["user_id"]
    user_email = minted["email"]
    started_at = minted["started_at"]
    expires_at = minted["expires_at"]

    secrets.set_api_key(minted["token"])

    current_model = context.config.ai.model
    chosen_model = (
        current_model if is_allowed_free_starter_model(current_model) else FREE_STARTER_MODELS[0]
    )

    starter_chat_models = [
        {
            "id": "openrouter-free",
            "label": "OpenRouter Free Router (Auto)",
            "model": "openrouter/free",
            "supports_tools": True,
        },
        {
            "id": "gemma-4-31b-free",
            "label": "Google Gemma 4 31B (Free)",
            "model": "google/gemma-4-31b-it:free",
            "supports_tools": True,
        },
    ]

    context.config_store.update(
        {
            "ai": {
                "enabled": True,
                "provider": "openrouter",
                "base_url": "https://openrouter.ai/api/v1",
                "model": chosen_model,
                "chat_models": starter_chat_models,
                "default_chat_model": "openrouter-free",
                "key_saved": True,
                "key_hint": "openrouter",
                "clerk_user_id": user_id,
                "clerk_user_email": user_email,
                "trial_started_at": started_at,
                "trial_expires_at": expires_at,
            }
        }
    )
    return config_out(context)


def revoke_starter_trial(context: AppContext) -> ConfigOut:
    """Sign out of Clerk starter access without resetting the 7-day trial clock."""
    if is_starter_key(secrets.get_api_key()):
        secrets.delete_api_key()
    context.config_store.update(
        {
            "ai": {
                "key_saved": False,
                "key_hint": None,
                "clerk_user_id": None,
                "clerk_user_email": None,
            }
        }
    )
    return config_out(context)


def list_models(context: AppContext, request: AIModelsRequest) -> AIModelsResponse:
    """Ask the configured (or typed) endpoint for its live model ids."""
    saved = context.config.ai
    provider = (request.provider or saved.provider).strip() or "custom"
    base_url = (request.base_url if request.base_url is not None else saved.base_url).strip()
    if not base_url:
        return AIModelsResponse(models=[], message="Add a base URL first.")
    try:
        config = AIConfig(
            provider=provider,
            base_url=base_url,
            model=saved.model,
            clerk_user_id=saved.clerk_user_id,
            clerk_user_email=saved.clerk_user_email,
            trial_started_at=saved.trial_started_at,
            trial_expires_at=saved.trial_expires_at,
        )
    except ValidationError as exc:
        raise ConfigValidationError(format_validation_errors(exc)) from exc

    requires_key = provider_requires_key(config.provider)
    endpoint_changed = base_url_host(config.base_url) != base_url_host(saved.base_url)
    if request.api_key:
        key = request.api_key.strip()
    elif requires_key and endpoint_changed:
        return AIModelsResponse(
            models=[],
            message=(
                "Enter the API key to list models on a different server. The "
                "saved key is only used with the saved server."
            ),
        )
    elif requires_key:
        key = secrets.get_api_key()
    else:
        key = None
    if not key and requires_key:
        return AIModelsResponse(models=[], message="Add an API key first.")
    try:
        models = fetch_models(config, key)
    except Exception as exc:  # noqa: BLE001
        return AIModelsResponse(models=[], message=str(exc)[:300])
    if not models:
        return AIModelsResponse(models=[], message="The provider returned no models.")
    return AIModelsResponse(
        models=[AIModelOptionOut(id=item["id"], name=item["name"]) for item in models]
    )


def test_ai(context: AppContext, request: AITestRequest | None = None) -> AITestResponse:
    saved = context.config.ai

    if request is None:
        config = saved
    else:
        try:
            config = AIConfig(
                enabled=True,
                provider=request.provider or saved.provider,
                base_url=(request.base_url if request.base_url is not None else saved.base_url),
                model=request.model if request.model is not None else saved.model,
                temperature=(
                    request.temperature if request.temperature is not None else saved.temperature
                ),
                max_tokens=(
                    request.max_tokens if request.max_tokens is not None else saved.max_tokens
                ),
                clerk_user_id=saved.clerk_user_id,
                clerk_user_email=saved.clerk_user_email,
                trial_started_at=saved.trial_started_at,
                trial_expires_at=saved.trial_expires_at,
            )
        except ValidationError as exc:
            raise ConfigValidationError(format_validation_errors(exc)) from exc

    if not config.base_url.strip() or not config.model.strip():
        return AITestResponse(ok=False, message="Add a base URL and model first.")

    requires_key = provider_requires_key(config.provider)
    endpoint_changed = base_url_host(config.base_url) != base_url_host(saved.base_url)
    if request is not None and request.api_key:
        key = request.api_key.strip()
    elif requires_key and endpoint_changed:
        # Never send the saved key to an endpoint it was not saved for.
        return AITestResponse(
            ok=False,
            message=(
                "Enter the API key to test a different server. The saved key "
                "is only used with the saved server."
            ),
        )
    elif requires_key:
        key = secrets.get_api_key()
    else:
        # Local and custom OpenAI-compatible endpoints may not need a key.
        # Do not touch the OS credential store in that case.
        key = None

    if not key and requires_key:
        return AITestResponse(ok=False, message="Add an API key first.")

    hint = detect_key_provider(key)
    if hint and config.provider in {"openai", "openrouter", "groq"} and hint != config.provider:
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


def _validate_workspace_target(current_root: Path, target: Path) -> None:
    """Reject folders that would scatter Kivora's files or nest workspaces."""
    current = current_root.resolve()
    resolved = target.resolve()
    if resolved == current:
        return
    if resolved.is_relative_to(current) or current.is_relative_to(resolved):
        raise ConfigValidationError(
            [
                {
                    "field": "workspace_dir",
                    "message": "Choose a folder that is not inside the current workspace.",
                }
            ]
        )
    if resolved.exists() and not resolved.is_dir():
        raise ConfigValidationError(
            [{"field": "workspace_dir", "message": "That path is a file, not a folder."}]
        )
    try:
        existing = list(resolved.iterdir()) if resolved.is_dir() else []
    except OSError as exc:
        raise ConfigValidationError(
            [{"field": "workspace_dir", "message": f"Could not read that folder: {exc}"}]
        ) from exc
    if existing and not is_kivora_workspace(resolved):
        raise ConfigValidationError(
            [
                {
                    "field": "workspace_dir",
                    "message": (
                        "That folder already contains other files. Choose an empty "
                        "folder or an existing Kivora workspace."
                    ),
                }
            ]
        )


def _write_workspace_pointer(target_workspace: Path) -> None:
    """Point the next launch at the chosen workspace folder."""
    if os.environ.get("PYTEST_CURRENT_TEST"):
        # Tests must never write into the developer's real AppData folder.
        return
    base_root = default_root()
    pointer = base_root / WORKSPACE_POINTER_FILE
    try:
        base_root.mkdir(parents=True, exist_ok=True)
        if target_workspace.resolve() == base_root.resolve():
            pointer.unlink(missing_ok=True)
        else:
            pointer.write_text(str(target_workspace), encoding="utf-8")
    except OSError as exc:  # pragma: no cover - filesystem dependent
        logger.warning("Could not remember the workspace folder: %s", exc)


def _write_launcher(target_install: Path, target_workspace: Path) -> bool:
    """Write a `kivora` launcher into a custom installation folder.

    The installer already owns the launcher in the default app folder, so this
    only runs for an explicit custom installation folder.
    """
    name, body = _launcher_for(sys.platform, sys.executable, target_workspace)
    launcher = target_install / name
    try:
        launcher.write_text(body, encoding="utf-8")
        if name != "kivora.cmd":
            launcher.chmod(0o755)
    except OSError as exc:  # pragma: no cover - permissions dependent
        logger.warning("Could not write the CLI launcher: %s", exc)
        return False
    return True


def _launcher_for(platform: str, executable: str, target_workspace: Path) -> tuple[str, str]:
    # A frozen build has no `-m kivora`; the executable is the app itself.
    prefix = "" if is_frozen() else "-m kivora "
    args = f'{prefix}--data-dir "{target_workspace}" '
    if platform == "win32":
        return "kivora.cmd", f'@echo off\r\n"{executable}" {args}%*\r\n'
    return "kivora", f'#!/bin/sh\nexec "{executable}" {args}"$@"\n'


def run_setup_install(context: AppContext, request: SetupInstallRequest) -> SetupInstallResponse:
    """Configure the installation folder and the workspace folder.

    The workspace folder is the data root: config, database, artifacts and
    backups. Choosing a new one carries the existing data across and switches
    the running session to it, so setup never writes to the old folder after
    the user has moved on.
    """
    data_migrated = False
    if request.workspace_mode == "custom":
        raw_workspace = (request.workspace_dir or "").strip()
        if not raw_workspace:
            raise ConfigValidationError(
                [{"field": "workspace_dir", "message": "Enter a workspace folder path."}]
            )
        target_workspace = Path(raw_workspace).expanduser()
        if not target_workspace.is_absolute():
            raise ConfigValidationError(
                [
                    {
                        "field": "workspace_dir",
                        "message": "Enter a full folder path, for example D:\\Courses\\Kivora.",
                    }
                ]
            )
        target_workspace = target_workspace.resolve()
        _validate_workspace_target(context.paths.root, target_workspace)
        try:
            AppPaths(target_workspace).ensure()
        except OSError as exc:
            raise ConfigValidationError(
                [{"field": "workspace_dir", "message": f"Could not create workspace folder: {exc}"}]
            ) from exc
        if target_workspace != context.paths.root.resolve():
            data_migrated = context.switch_root(target_workspace)
            _write_workspace_pointer(target_workspace)
    else:
        target_workspace = context.paths.root.resolve()

    path_configured = False
    if request.install_mode == "custom":
        raw_install = (request.install_dir or "").strip()
        if not raw_install:
            raise ConfigValidationError(
                [{"field": "install_dir", "message": "Enter an installation folder path."}]
            )
        target_install = Path(raw_install).expanduser().resolve()
        try:
            target_install.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise ConfigValidationError(
                [{"field": "install_dir", "message": f"Could not create installation folder: {exc}"}]
            ) from exc
        path_configured = _write_launcher(target_install, target_workspace)
        context.config_store.update({"install_dir": str(target_install)})
    else:
        target_install = (
            Path(context.config.install_dir).expanduser()
            if context.config.install_dir.strip()
            else default_install_dir()
        )

    return SetupInstallResponse(
        install_dir=str(target_install),
        workspace_dir=str(target_workspace),
        path_configured=path_configured,
        restart_required=False,
        data_migrated=data_migrated,
    )


def _resolve_github_token() -> str | None:
    import os
    import shutil
    import subprocess

    for env_key in ("KIVORA_GITHUB_TOKEN", "GITHUB_TOKEN", "GH_TOKEN"):
        val = os.environ.get(env_key, "").strip()
        if val:
            return val
    gh_bin = shutil.which("gh")
    if not gh_bin:
        return None
    with contextlib.suppress(Exception):
        proc = subprocess.run(
            [gh_bin, "auth", "token"],
            capture_output=True,
            text=True,
            timeout=3,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
    return None


def save_support_report(context: AppContext, payload: SupportReportRequest) -> SupportReportOut:
    """Create a GitHub issue on ubaidull123/Kivora and persist a redacted local copy."""
    import json
    import os
    from datetime import UTC, datetime

    import httpx

    from kivora.ai.provider import redact

    now = datetime.now(UTC)
    clean_title = redact(payload.title.strip())
    clean_description = redact(payload.description.strip())
    page = payload.page.strip() or "/"
    error_type = payload.error_type.strip() or "UserReport"
    # The reporter's own details are kept as given: they are the point of the
    # field, and the report is stored on the user's machine and in a private
    # repository. Only free-text the user wrote is redacted.
    reporter_name = payload.reporter_name.strip()[:80]
    reporter_email = payload.reporter_email.strip().lower()[:254]

    github_issue_number: int | None = None
    github_issue_url: str | None = None

    is_test_env = (
        bool(os.environ.get("PYTEST_CURRENT_TEST"))
        or os.environ.get("CI") == "true"
        or os.environ.get("KIVORA_SUPPORT_OFFLINE") == "1"
        # Any throwaway test data folder (.e2e-data, .ci-data, .e2e-run, ...).
        or context.paths.root.name.startswith((".e2e", ".ci-"))
    )
    explicit_issues_url = os.environ.get("KIVORA_GITHUB_ISSUES_URL", "").strip()

    if explicit_issues_url or not is_test_env:
        token = _resolve_github_token()
        repo = (
            os.environ.get("KIVORA_GITHUB_REPOSITORY", "ubaidull123/Kivora").strip()
            or "ubaidull123/Kivora"
        )
        issues_url = explicit_issues_url or f"https://api.github.com/repos/{repo}/issues"
        if token:
            is_suggestion = payload.kind == "suggestion" or error_type.lower() == "suggestion"
            issue_prefix = "[Suggestion]" if is_suggestion else "[App bug]"
            issue_labels = ["enhancement"] if is_suggestion else ["bug"]
            issue_body = "\n".join(
                [
                    "## Suggestion" if is_suggestion else "## What happened",
                    clean_description,
                    "",
                    "## App context",
                    f"- Page: {page}",
                    f"- Error type: {error_type}",
                    f"- Reported: {now.isoformat()}",
                    (
                        f"- Reported by: {reporter_name or 'Kivora user'} "
                        f"<{reporter_email}>"
                        if reporter_email
                        else f"- Reported by: {reporter_name or 'Not signed in'}"
                    ),
                    "",
                    "Submitted from Kivora's in-app support report. No files, chat content, or API credentials were attached.",
                ]
            )
            with contextlib.suppress(Exception):
                resp = httpx.post(
                    issues_url,
                    headers={
                        "Accept": "application/vnd.github+json",
                        "Authorization": f"Bearer {token}",
                        "X-GitHub-Api-Version": "2022-11-28",
                        "User-Agent": "Kivora-Support",
                    },
                    json={
                        "title": f"{issue_prefix} {clean_title}",
                        "body": issue_body,
                        "labels": issue_labels,
                    },
                    timeout=6.0,
                )
                if resp.status_code in (200, 201):
                    data = resp.json()
                    if isinstance(data, dict) and isinstance(data.get("number"), int):
                        github_issue_number = int(data["number"])
                        raw_html_url = data.get("html_url")
                        if isinstance(raw_html_url, str) and raw_html_url:
                            github_issue_url = raw_html_url

    reports_file = context.paths.root / "support-reports.jsonl"
    existing_count = 0
    if reports_file.is_file():
        with contextlib.suppress(OSError):
            existing_count = sum(
                1 for line in reports_file.read_text(encoding="utf-8").splitlines() if line.strip()
            )
    report_id = github_issue_number or (existing_count + 1)
    record = {
        "report_id": report_id,
        "kind": payload.kind,
        "title": clean_title,
        "description": clean_description,
        "page": page,
        "error_type": error_type,
        "reporter_name": reporter_name,
        "reporter_email": reporter_email,
        "github_issue_number": github_issue_number,
        "github_issue_url": github_issue_url,
        "created_at": now.isoformat(),
    }
    with contextlib.suppress(OSError):
        reports_file.parent.mkdir(parents=True, exist_ok=True)
        with reports_file.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record) + "\n")
    return SupportReportOut(
        report_id=report_id,
        kind=payload.kind,
        github_issue_number=github_issue_number,
        github_issue_url=github_issue_url,
        created_at=now,
    )


def _version_tuple(raw: str) -> tuple[int, ...]:
    import re

    parts = [int(item) for item in re.findall(r"\d+", raw)[:3]]
    while len(parts) < 3:
        parts.append(0)
    return tuple(parts)


def check_for_updates() -> UpdateCheckOut:
    """Check whether a newer version of Kivora is available."""
    import os

    import httpx

    from kivora import __version__

    current = __version__
    # The repository is private: GitHub answers 404 without a token, so the
    # landing site proxies the release metadata for every installed app.
    default_releases_page = "https://kivora.ubaidullahsaeed.me/"
    update_url = os.environ.get(
        "KIVORA_UPDATE_URL",
        "https://kivora.ubaidullahsaeed.me/api/download?format=json",
    ).strip()

    latest = current
    release_url = default_releases_page
    if update_url:
        with contextlib.suppress(Exception):
            response = httpx.get(
                update_url,
                timeout=3.0,
                headers={
                    "Accept": "application/vnd.github+json",
                    "User-Agent": f"Kivora/{current}",
                },
            )
            if response.status_code == 200:
                payload = response.json()
                if isinstance(payload, dict):
                    raw_tag = str(payload.get("tag_name") or payload.get("version") or "").strip()
                    if raw_tag:
                        latest = raw_tag.lstrip("vV")
                    raw_url = str(payload.get("html_url") or "").strip()
                    if raw_url:
                        release_url = raw_url

    update_available = _version_tuple(latest) > _version_tuple(current)
    if update_available:
        message = f"Update available: Kivora v{latest} is ready to download (you have v{current})."
    else:
        message = f"You're on the latest version of Kivora (v{current})."
    from kivora.services.updater import self_update_supported

    return UpdateCheckOut(
        current_version=current,
        latest_version=latest,
        update_available=update_available,
        release_url=release_url,
        message=message,
        self_update_supported=self_update_supported(),
    )
