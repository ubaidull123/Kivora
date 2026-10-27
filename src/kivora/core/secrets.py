from __future__ import annotations

import contextlib
import logging
import os
from pathlib import Path

import keyring
from keyring.errors import KeyringError
from platformdirs import user_config_dir

SERVICE = "Kivora"
AI_API_KEY = "ai_api_key"

logger = logging.getLogger(__name__)


class SecretStoreError(RuntimeError):
    """The OS credential store rejected a read or write."""


def _fallback_secret_path() -> Path:
    return Path(user_config_dir("Kivora", appauthor=False)) / ".ai_key"


def _keyring_usable() -> bool:
    try:
        backend = keyring.get_keyring()
        module = backend.__class__.__module__.lower()
        return "fail" not in module and "null" not in module
    except Exception:  # pragma: no cover - platform dependent
        return False


def available() -> bool:
    """Whether an OS credential backend or restricted user-local fallback is usable."""
    if _keyring_usable():
        return True
    try:
        path = _fallback_secret_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        return os.access(path.parent, os.W_OK)
    except Exception:  # pragma: no cover
        return False


def detect_key_provider(key: str | None) -> str | None:
    """Infer a provider from the key prefix without exposing the key."""
    if not key:
        return None
    if key.startswith(("sk-or-v1-", "kivora_starter_v2.", "kivora_starter_v1:")):
        return "openrouter"
    if key.startswith("gsk_"):
        return "groq"
    if key.startswith("sk-ant-"):
        return "anthropic"
    if key.startswith("sk-"):
        return "openai"
    return None


def set_api_key(value: str) -> None:
    if _keyring_usable():
        try:
            keyring.set_password(SERVICE, AI_API_KEY, value)
            return
        except Exception as exc:  # noqa: BLE001 - credential backends vary by OS
            logger.warning("Keyring write failed, trying local fallback: %s", exc)
    try:
        path = _fallback_secret_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8")
        with contextlib.suppress(OSError):
            path.chmod(0o600)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not store the AI key: %s", exc)
        raise SecretStoreError(
            "Could not store the API key in the OS credential manager. "
            "Check that Keychain/Credential Manager is unlocked."
        ) from exc


def get_api_key() -> str | None:
    if _keyring_usable():
        try:
            val = keyring.get_password(SERVICE, AI_API_KEY)
            if val:
                return val
        except Exception as exc:  # noqa: BLE001
            logger.warning("Could not read the AI key from keyring: %s", exc)
    try:
        path = _fallback_secret_path()
        if path.is_file():
            val = path.read_text(encoding="utf-8").strip()
            return val or None
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not read fallback AI key: %s", exc)
    return None


def delete_api_key() -> None:
    if _keyring_usable():
        with contextlib.suppress(KeyringError, Exception):
            keyring.delete_password(SERVICE, AI_API_KEY)
    try:
        path = _fallback_secret_path()
        if path.exists():
            path.unlink()
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not delete the AI key: %s", exc)
        raise SecretStoreError(
            "Could not remove the API key from the OS credential manager."
        ) from exc


def has_api_key() -> bool:
    return bool(get_api_key())

