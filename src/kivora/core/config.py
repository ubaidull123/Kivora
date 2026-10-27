from __future__ import annotations

import json
import logging
import os
import tempfile
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

logger = logging.getLogger(__name__)

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


def base_url_host(base_url: str) -> str:
    try:
        return (urlparse(base_url.strip()).hostname or "").lower()
    except ValueError:
        return ""


class ChatModelConfig(BaseModel):
    """A pinned model ID exposed in the Agent composer."""

    id: str = Field(min_length=1, max_length=64)
    label: str = Field(min_length=1, max_length=80)
    model: str = Field(min_length=1, max_length=120)
    supports_tools: bool | None = None


RETIRED_MODELS: dict[tuple[str, str], str] = {
    ("openrouter", "minimax/minimax-m3.1-flash:free"): "openai/gpt-4.1-mini",
}

STARTER_TRIAL_DAYS = 7
STARTER_TRIAL_SECONDS = STARTER_TRIAL_DAYS * 86_400

FREE_STARTER_MODELS: tuple[str, ...] = (
    "openrouter/free",
    "google/gemma-4-31b-it:free",
    "google/gemma-4-26b-a4b-it:free",
    "nvidia/nemotron-3.5-lightning:free",
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "cohere/north-mini-code:free",
)

AI_LIMITS_VERSION = 2
OLD_LIMIT_DEFAULTS: dict[str, tuple[int, int]] = {
    "summary_per_minute": (5, 30),
    "breakdown_per_minute": (3, 20),
    "plan_per_minute": (5, 20),
    "create_per_minute": (2, 30),
    "create_per_day": (20, 500),
    "daily_token_cap": (100_000, 2_000_000),
}


class AIConfig(BaseModel):
    """Non-secret AI settings. The API key lives in the OS keychain."""

    # Kept for stored-config compatibility; the Agent is always available
    # whenever a provider is configured, so loading forces this to True.
    enabled: bool = True
    provider: str = "openai"
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4.1-mini"
    temperature: float = 0.2
    max_tokens: int = 2048
    summary_per_minute: int = 30
    breakdown_per_minute: int = 20
    plan_per_minute: int = 20
    create_per_minute: int = 30
    create_per_day: int = 500
    daily_token_cap: int = 2_000_000
    chat_models: list[ChatModelConfig] = Field(default_factory=list, max_length=5)
    default_chat_model: str | None = None
    key_saved: bool = False
    key_hint: str | None = None
    clerk_user_id: str | None = None
    clerk_user_email: str | None = None
    trial_started_at: int | None = None
    trial_expires_at: int | None = None
    limits_version: int = AI_LIMITS_VERSION

    @field_validator("base_url")
    @classmethod
    def _base_url(cls, value: str) -> str:
        value = value.strip()
        if not value:
            return value
        try:
            parsed = urlparse(value)
        except ValueError as exc:
            raise ValueError("base_url is not a valid URL") from exc
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("base_url must start with http:// or https://")
        if parsed.username or parsed.password:
            raise ValueError("base_url must not contain credentials")
        if parsed.scheme == "http" and parsed.hostname.lower() not in LOOPBACK_HOSTS:
            raise ValueError(
                "base_url must use https unless it points at this computer"
            )
        return value

    @field_validator("chat_models")
    @classmethod
    def _chat_models(cls, value: list[ChatModelConfig]) -> list[ChatModelConfig]:
        ids = [item.id for item in value]
        models = [item.model.casefold() for item in value]
        if len(set(ids)) != len(ids):
            raise ValueError("chat model IDs must be unique")
        if len(set(models)) != len(models):
            raise ValueError("pin each provider model only once")
        return value

    @model_validator(mode="after")
    def _default_chat_model(self) -> AIConfig:
        if self.default_chat_model and not any(
            item.id == self.default_chat_model for item in self.chat_models
        ):
            raise ValueError("default_chat_model must reference a pinned chat model")
        return self

    @field_validator("temperature")
    @classmethod
    def _temperature_range(cls, value: float) -> float:
        if not 0 <= value <= 2:
            raise ValueError("temperature must be between 0 and 2")
        return value

    @field_validator("max_tokens")
    @classmethod
    def _token_range(cls, value: int) -> int:
        if not 1 <= value <= 128_000:
            raise ValueError("max_tokens must be between 1 and 128000")
        return value

    @field_validator("summary_per_minute", "breakdown_per_minute", "plan_per_minute")
    @classmethod
    def _agent_minute_range(cls, value: int) -> int:
        if not 1 <= value <= 300:
            raise ValueError("agent rate limits must be between 1 and 300")
        return value

    @field_validator("create_per_minute")
    @classmethod
    def _create_minute_range(cls, value: int) -> int:
        if not 1 <= value <= 300:
            raise ValueError("create_per_minute must be between 1 and 300")
        return value

    @field_validator("create_per_day")
    @classmethod
    def _create_day_range(cls, value: int) -> int:
        if not 1 <= value <= 5000:
            raise ValueError("create_per_day must be between 1 and 5000")
        return value

    @field_validator("daily_token_cap")
    @classmethod
    def _daily_token_range(cls, value: int) -> int:
        if not 1_000 <= value <= 50_000_000:
            raise ValueError("daily_token_cap must be between 1000 and 50000000")
        return value

    @model_validator(mode="before")
    @classmethod
    def _upgrade_limit_defaults(cls, data: Any) -> Any:
        """One-time, versioned bump off the old restrictive defaults.

        Only fields still holding the old default change, so a value a person
        chose is never overwritten. ConfigStore persists the new version.
        """
        if not isinstance(data, dict):
            return data
        if data.get("limits_version") == AI_LIMITS_VERSION:
            return data
        upgraded = dict(data)
        for field, (old_default, new_default) in OLD_LIMIT_DEFAULTS.items():
            if upgraded.get(field) == old_default:
                upgraded[field] = new_default
        upgraded["limits_version"] = AI_LIMITS_VERSION
        return upgraded

    @model_validator(mode="after")
    def _retired_models(self) -> AIConfig:
        # A saved preset can outlive the model it names. Upgrade it once so an
        # existing OpenRouter setup recovers without re-picking a model.
        replacement = RETIRED_MODELS.get((self.provider, self.model))
        if replacement:
            self.model = replacement
        return self

    @model_validator(mode="after")
    def _always_on(self) -> AIConfig:
        # Phase 18: there is no on/off switch. Older configs that saved
        # enabled=false are switched on when they load.
        self.enabled = True
        return self


class AppConfig(BaseModel):
    version: int = 1
    profile_name: str = ""
    timezone: str = "UTC"
    theme: str = "system"
    locale: str = "en-US"
    backup_auto: bool = False
    backup_keep: int = 10
    onboarding_completed: bool = False
    install_dir: str = ""
    ai: AIConfig = Field(default_factory=AIConfig)


class ConfigValidationError(ValueError):
    """A user-facing configuration validation failure."""

    def __init__(self, errors: list[dict[str, str]]) -> None:
        super().__init__("Invalid configuration")
        self.errors = errors


class ConfigWriteError(OSError):
    """The config file could not be replaced atomically."""


def format_validation_errors(exc: ValidationError) -> list[dict[str, str]]:
    return [
        {
            "field": ".".join(str(part) for part in error["loc"]),
            "message": error["msg"],
        }
        for error in exc.errors(include_url=False)
    ]


class ConfigStore:
    """Loads and atomically saves `config.json`."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._config = AppConfig()

    @property
    def config(self) -> AppConfig:
        return self._config

    def load(self) -> AppConfig:
        if self.path.exists():
            try:
                payload = json.loads(self.path.read_text(encoding="utf-8"))
                raw_ai = payload.get("ai") if isinstance(payload, dict) else None
                stored_limits = (
                    raw_ai.get("limits_version")
                    if isinstance(raw_ai, dict)
                    else None
                )
                self._config = AppConfig.model_validate(payload)
                if stored_limits != AI_LIMITS_VERSION:
                    self.save(self._config)
            except (OSError, ValueError, json.JSONDecodeError):
                # A corrupt config is recoverable, but never silently
                # destroy it: keep a copy before writing the defaults.
                self._preserve_corrupt_copy()
                self._config = AppConfig()
                self.save(self._config)
        else:
            self._config = AppConfig()
            self.save(self._config)
        return self._config

    def _preserve_corrupt_copy(self) -> None:
        backup = self.path.with_name(
            f"{self.path.name}.corrupt-{time.strftime('%Y%m%d-%H%M%S')}"
        )
        try:
            os.replace(self.path, backup)
            logger.warning("config.json was unreadable; kept a copy at %s", backup)
        except OSError:
            logger.warning("config.json was unreadable and could not be copied")

    def save(self, config: AppConfig) -> AppConfig:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = config.model_dump_json(indent=2)
        try:
            fd, tmp_name = tempfile.mkstemp(
                dir=str(self.path.parent), prefix=".config-", suffix=".json"
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    handle.write(payload)
                # Windows can briefly lock the target (antivirus, indexer).
                for attempt in range(3):
                    try:
                        os.replace(tmp_name, self.path)
                        break
                    except PermissionError:
                        if attempt == 2:
                            raise
                        time.sleep(0.1)
            finally:
                if os.path.exists(tmp_name):
                    os.unlink(tmp_name)
        except OSError as exc:
            raise ConfigWriteError(f"Could not write {self.path.name}: {exc}") from exc

        self._config = config
        return config

    def update(self, patch: dict[str, Any]) -> AppConfig:
        current = self._config.model_dump()
        _deep_merge(current, patch)
        try:
            validated = AppConfig.model_validate(current)
        except ValidationError as exc:
            raise ConfigValidationError(format_validation_errors(exc)) from exc
        return self.save(validated)


def _deep_merge(target: dict[str, Any], patch: dict[str, Any]) -> None:
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            _deep_merge(target[key], value)
        else:
            target[key] = value
