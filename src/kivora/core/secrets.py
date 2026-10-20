from __future__ import annotations

import logging

import keyring
from keyring.errors import KeyringError

SERVICE = "Kivora"
AI_API_KEY = "ai_api_key"

logger = logging.getLogger(__name__)


def available() -> bool:
    """Whether an OS credential backend is usable."""
    try:
        backend = keyring.get_keyring()
        module = backend.__class__.__module__.lower()
        return "fail" not in module and "null" not in module
    except Exception:  # pragma: no cover - platform dependent
        return False


def set_api_key(value: str) -> None:
    keyring.set_password(SERVICE, AI_API_KEY, value)


def get_api_key() -> str | None:
    try:
        return keyring.get_password(SERVICE, AI_API_KEY)
    except KeyringError:
        logger.warning("Could not read the AI key from the OS credential store")
        return None


def delete_api_key() -> None:
    try:
        keyring.delete_password(SERVICE, AI_API_KEY)
    except KeyringError:
        return


def has_api_key() -> bool:
    return bool(get_api_key())
