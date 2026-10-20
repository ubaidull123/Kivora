from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from pydantic import BaseModel, Field, field_validator


class AIConfig(BaseModel):
    """Non-secret AI settings. The API key lives in the OS keychain."""

    enabled: bool = False
    provider: str = "openai"
    base_url: str = "https://api.openai.com/v1"
    model: str = "gpt-4.1-mini"
    temperature: float = 0.2
    max_tokens: int = 2048
    key_saved: bool = False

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


class AppConfig(BaseModel):
    version: int = 1
    profile_name: str = ""
    timezone: str = "UTC"
    theme: str = "system"
    locale: str = "en-US"
    ai: AIConfig = Field(default_factory=AIConfig)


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
                self._config = AppConfig.model_validate(payload)
            except (OSError, ValueError, json.JSONDecodeError):
                # A corrupt config is recoverable; keep the defaults.
                self._config = AppConfig()
                self.save(self._config)
        else:
            self._config = AppConfig()
            self.save(self._config)
        return self._config

    def save(self, config: AppConfig) -> AppConfig:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = config.model_dump_json(indent=2)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(self.path.parent), prefix=".config-", suffix=".json"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
            os.replace(tmp_name, self.path)
        finally:
            if os.path.exists(tmp_name):
                os.unlink(tmp_name)
        self._config = config
        return config

    def update(self, patch: dict[str, Any]) -> AppConfig:
        current = self._config.model_dump()
        _deep_merge(current, patch)
        return self.save(AppConfig.model_validate(current))


def _deep_merge(target: dict[str, Any], patch: dict[str, Any]) -> None:
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(target.get(key), dict):
            _deep_merge(target[key], value)
        else:
            target[key] = value
