from __future__ import annotations

import logging
import re
from datetime import UTC, date, datetime, timedelta
from datetime import time as dt_time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

logger = logging.getLogger(__name__)

# A region/city name. Segments cannot contain dots, so this can never escape
# the timezone database directory.
_IANA_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_+-]*(?:/[A-Za-z0-9_+-]+)+")


def _has_tz_database() -> bool:
    try:
        ZoneInfo("UTC")
        return True
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return False


def validate_timezone(name: str) -> str:
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        # Windows has no system timezone database; without the tzdata package
        # every name fails. Rejecting a real zone would block setup entirely,
        # so keep a well-formed IANA name and warn instead.
        if not _has_tz_database() and (name == "UTC" or _IANA_NAME.fullmatch(name)):
            logger.warning(
                "Timezone database is unavailable; accepting %s without validation",
                name,
            )
            return name
        raise ValueError(f"Invalid IANA timezone: {name}") from exc
    return name


def timezone_or_utc(name: str | None) -> str:
    if not name:
        return "UTC"
    try:
        ZoneInfo(name)
        return name
    except (ZoneInfoNotFoundError, ValueError):
        return "UTC"


def _zone(name: str):
    """The requested zone, or UTC when the timezone database is unavailable."""
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        return UTC


def local_now(timezone: str) -> datetime:
    return datetime.now(UTC).astimezone(_zone(timezone))


def local_today(timezone: str) -> date:
    return local_now(timezone).date()


def day_start_utc(day: date, timezone: str) -> datetime:
    return datetime.combine(day, dt_time.min, tzinfo=_zone(timezone)).astimezone(UTC)


def day_end_utc(day: date, timezone: str) -> datetime:
    return day_start_utc(day + timedelta(days=1), timezone)


def to_local(value: datetime, timezone: str) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(_zone(timezone))


def local_date(value: datetime, timezone: str) -> date:
    return to_local(value, timezone).date()
