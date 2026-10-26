"""Kivora's own runtime limits, adjustable in `settings.json` (D-27).

The file holds only limits Kivora enforces itself — chat rate limiting and
the Work agent's budgets. Provider settings (base URL, model, API key,
provider-side quotas) live in the app's Settings page, the OS keychain, and
the provider's own console; they are deliberately not duplicated here.

The file is created with documented defaults on first run. Restart Kivora to
apply edits. Unknown keys are ignored; mistyped values fall back to defaults;
every value is clamped to a safe range.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, fields
from pathlib import Path

logger = logging.getLogger(__name__)

SETTINGS_COMMENT = (
    "Kivora's own limits. Provider settings live in the app's Settings page. "
    "Restart Kivora to apply edits."
)


@dataclass(frozen=True)
class UserSettings:
    chat_per_minute: int = 60
    agent_tool_call_limit: int = 8
    agent_wall_seconds: int = 180
    agent_recursion_limit: int = 36


# Safe clamp ranges per field: (minimum, maximum).
SETTINGS_RANGES: dict[str, tuple[int, int]] = {
    "chat_per_minute": (1, 600),
    "agent_tool_call_limit": (1, 100),
    "agent_wall_seconds": (10, 3_600),
    "agent_recursion_limit": (5, 200),
}


def _default_payload() -> dict[str, int]:
    return {item.name: getattr(UserSettings(), item.name) for item in fields(UserSettings)}


def load_settings(path: Path) -> UserSettings:
    values = _default_payload()
    if path.exists():
        payload = _read_payload(path)
        for key in values:
            value = payload.get(key)
            if isinstance(value, bool) or not isinstance(value, int):
                continue
            low, high = SETTINGS_RANGES[key]
            values[key] = max(low, min(high, value))
    else:
        _write_default(path, values)
    return UserSettings(**values)


def _read_payload(path: Path) -> dict:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        logger.warning("settings.json is unreadable (%s); using defaults", exc)
        return {}
    if not isinstance(payload, dict):
        logger.warning("settings.json must be a JSON object; using defaults")
        return {}
    return payload


def _write_default(path: Path, values: dict[str, int]) -> None:
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(
                {"_comment": SETTINGS_COMMENT, **values},
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    except OSError:
        logger.warning("Could not write the default settings.json", exc_info=True)
