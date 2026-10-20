from __future__ import annotations

import logging

import keyring
from keyring.errors import KeyringError

SERVICE = "Kivora"
AI_API_KEY = "ai_api_key"

logger = logging.getLogger(__name__)


class SecretStoreError(RuntimeError):
    """The OS credential store rejected a read or write."""


def available() -> bool:
    """Whether an OS credential backend is usable."""
    try:
        backend = keyring.get_keyring()
        module = backend.__class__.__module__.lower()
        return "fail" not in module and "null" not in module
    except Exception:  # pragma: no cover - platform dependent
        return False


def detect_key_provider(key: str | None) -> str | None:
    """Infer a provider from the key prefix without exposing the key."""
    if not key:
        return None
    if key.startswith("sk-or-v1-"):
        return "openrouter"
    if key.startswith("gsk_"):
        return "groq"
    if key.startswith("sk-ant-"):
        return "anthropic"
    if key.startswith("sk-"):
        return "openai"
    return None


def set_api_key(value: str) -> None:
    try:
        keyring.set_password(SERVICE, AI_API_KEY, value)
    except Exception as exc:  # noqa: BLE001 - credential backends vary by OS
        logger.warning("Could not store the AI key in the OS credential store: %s", exc)
        raise SecretStoreError(
            "Could not store the API key in the OS credential manager. "
            "Check that Keychain/Credential Manager is unlocked."
        ) from exc


def get_api_key() -> str | None:
    try:
        return keyring.get_password(SERVICE, AI_API_KEY)
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not read the AI key from the OS credential store: %s", exc)
        return None


def delete_api_key() -> None:
    try:
        keyring.delete_password(SERVICE, AI_API_KEY)
    except KeyringError:
        # Missing keys are already in the desired state.
        return
    except Exception as exc:  # noqa: BLE001
        logger.warning("Could not delete the AI key from the OS credential store: %s", exc)
        raise SecretStoreError(
            "Could not remove the API key from the OS credential manager."
        ) from exc


def has_api_key() -> bool:
    return bool(get_api_key())
