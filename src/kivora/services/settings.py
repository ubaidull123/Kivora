from __future__ import annotations

import contextlib
import sys
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import select

from kivora.ai.provider import (
    PROVIDER_PRESETS,
    fetch_models,
    probe_tool_calling,
    provider_requires_key,
    test_connection,
)
from kivora.core import secrets
from kivora.core.config import (
    AIConfig,
    ConfigValidationError,
    base_url_host,
    format_validation_errors,
)
from kivora.core.context import AppContext
from kivora.core.paths import AppPaths, default_install_dir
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
    SupportReportOut,
    SupportReportRequest,
    UpdateCheckOut,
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
        selected = next(
            (item for item in config.chat_models if item.id == model_id), None
        )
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
    supported, message = probe_tool_calling(
        config, key, model_name=model_name
    )
    if config.chat_models:
        updated = [
            item.model_dump()
            for item in config.chat_models
        ]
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
            raise ConfigValidationError(
                [{"field": "timezone", "message": str(exc)}]
            ) from exc

    key_cleared = False
    if update.ai is not None:
        new_host = base_url_host(update.ai.base_url or "")
        old_host = base_url_host(context.config.ai.base_url)
        if (
            update.ai.base_url is not None
            and new_host != old_host
            and context.config.ai.key_saved
        ):
            # A saved key must never follow the app to a different server.
            secrets.delete_api_key()
            key_cleared = True
        ai_patch = update.ai.model_dump()
        if "chat_models" not in update.ai.model_fields_set:
            ai_patch.pop("chat_models", None)
        if "default_chat_model" not in update.ai.model_fields_set:
            ai_patch.pop("default_chat_model", None)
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
    context.config_store.update(
        {"ai": {"key_saved": True, "key_hint": detect_key_provider(key)}}
    )
    return config_out(context)


def clear_api_key(context: AppContext) -> ConfigOut:
    secrets.delete_api_key()
    context.config_store.update({"ai": {"key_saved": False, "key_hint": None}})
    return config_out(context)


def list_models(context: AppContext, request: AIModelsRequest) -> AIModelsResponse:
    """Ask the configured (or typed) endpoint for its live model ids."""
    saved = context.config.ai
    provider = (request.provider or saved.provider).strip() or "custom"
    base_url = (request.base_url if request.base_url is not None else saved.base_url).strip()
    if not base_url:
        return AIModelsResponse(models=[], message="Add a base URL first.")
    try:
        config = AIConfig(provider=provider, base_url=base_url, model=saved.model)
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
        return AIModelsResponse(
            models=[], message="The provider returned no models."
        )
    return AIModelsResponse(
        models=[AIModelOptionOut(id=item["id"], name=item["name"]) for item in models]
    )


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


def run_setup_install(
    context: AppContext, request: SetupInstallRequest
) -> SetupInstallResponse:
    """Configure installation and workspace directories and register CLI launcher."""
    if request.install_mode == "custom":
        raw_install = (request.install_dir or "").strip()
        if not raw_install:
            raise ConfigValidationError(
                [{"field": "install_dir", "message": "Enter an installation folder path."}]
            )
        target_install = Path(raw_install).expanduser().resolve()
    else:
        target_install = default_install_dir()

    if request.workspace_mode == "custom":
        raw_workspace = (request.workspace_dir or "").strip()
        if not raw_workspace:
            raise ConfigValidationError(
                [{"field": "workspace_dir", "message": "Enter a workspace folder path."}]
            )
        target_workspace = Path(raw_workspace).expanduser().resolve()
    else:
        target_workspace = context.paths.root.resolve()

    try:
        target_install.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ConfigValidationError(
            [{"field": "install_dir", "message": f"Could not create installation folder: {exc}"}]
        ) from exc

    try:
        AppPaths(target_workspace).ensure()
    except OSError as exc:
        raise ConfigValidationError(
            [{"field": "workspace_dir", "message": f"Could not create workspace folder: {exc}"}]
        ) from exc

    # Write a CLI launcher script into the installation folder so `kivora` works
    # when that folder (or ~/.local/bin) is on PATH.
    path_configured = False
    with contextlib.suppress(OSError):
        if sys.platform == "win32":
            launcher = target_install / "kivora.cmd"
            launcher.write_text(
                f'@echo off\r\n"{sys.executable}" -m kivora --data-dir "{target_workspace}" %*\r\n',
                encoding="utf-8",
            )
        else:
            launcher = target_install / "kivora"
            launcher.write_text(
                f'#!/bin/sh\nexec "{sys.executable}" -m kivora --data-dir "{target_workspace}" "$@"\n',
                encoding="utf-8",
            )
            launcher.chmod(0o755)
        path_configured = True

    context.config_store.update({"install_dir": str(target_install)})
    return SetupInstallResponse(
        install_dir=str(target_install),
        workspace_dir=str(target_workspace),
        path_configured=path_configured,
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


def save_support_report(
    context: AppContext, payload: SupportReportRequest
) -> SupportReportOut:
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

    github_issue_number: int | None = None
    github_issue_url: str | None = None

    is_test_env = (
        bool(os.environ.get("PYTEST_CURRENT_TEST"))
        or os.environ.get("CI") == "true"
        or context.paths.root.name
        in {".e2e-data", ".ci-data", ".ci-installed-data"}
    )
    explicit_issues_url = os.environ.get("KIVORA_GITHUB_ISSUES_URL", "").strip()

    if explicit_issues_url or not is_test_env:
        token = _resolve_github_token()
        repo = (
            os.environ.get("KIVORA_GITHUB_REPOSITORY", "ubaidull123/Kivora").strip()
            or "ubaidull123/Kivora"
        )
        issues_url = (
            explicit_issues_url
            or f"https://api.github.com/repos/{repo}/issues"
        )
        if token:
            is_suggestion = (
                payload.kind == "suggestion"
                or error_type.lower() == "suggestion"
            )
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
                    if isinstance(data, dict) and isinstance(
                        data.get("number"), int
                    ):
                        github_issue_number = int(data["number"])
                        raw_html_url = data.get("html_url")
                        if isinstance(raw_html_url, str) and raw_html_url:
                            github_issue_url = raw_html_url

    reports_file = context.paths.root / "support-reports.jsonl"
    existing_count = 0
    if reports_file.is_file():
        with contextlib.suppress(OSError):
            existing_count = sum(
                1
                for line in reports_file.read_text(encoding="utf-8").splitlines()
                if line.strip()
            )
    report_id = github_issue_number or (existing_count + 1)
    record = {
        "report_id": report_id,
        "kind": payload.kind,
        "title": clean_title,
        "description": clean_description,
        "page": page,
        "error_type": error_type,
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
    default_releases_page = "https://github.com/ubaidull123/Kivora/releases"
    update_url = os.environ.get(
        "KIVORA_UPDATE_URL",
        "https://api.github.com/repos/ubaidull123/Kivora/releases/latest",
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
                    raw_tag = str(
                        payload.get("tag_name") or payload.get("version") or ""
                    ).strip()
                    if raw_tag:
                        latest = raw_tag.lstrip("vV")
                    raw_url = str(payload.get("html_url") or "").strip()
                    if raw_url:
                        release_url = raw_url

    update_available = _version_tuple(latest) > _version_tuple(current)
    if update_available:
        message = (
            f"Update available: Kivora v{latest} is ready to download "
            f"(you have v{current})."
        )
    else:
        message = f"You're on the latest version of Kivora (v{current})."
    return UpdateCheckOut(
        current_version=current,
        latest_version=latest,
        update_available=update_available,
        release_url=release_url,
        message=message,
    )
