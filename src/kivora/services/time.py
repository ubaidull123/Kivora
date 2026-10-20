from __future__ import annotations

from datetime import UTC, date, datetime, timedelta
from datetime import time as dt_time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


def validate_timezone(name: str) -> str:
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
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


def local_now(timezone: str) -> datetime:
    return datetime.now(UTC).astimezone(ZoneInfo(timezone))


def local_today(timezone: str) -> date:
    return local_now(timezone).date()


def day_start_utc(day: date, timezone: str) -> datetime:
    return datetime.combine(day, dt_time.min, tzinfo=ZoneInfo(timezone)).astimezone(UTC)


def day_end_utc(day: date, timezone: str) -> datetime:
    return day_start_utc(day + timedelta(days=1), timezone)


def to_local(value: datetime, timezone: str) -> datetime:
    if value.tzinfo is None:
        value = value.replace(tzinfo=UTC)
    return value.astimezone(ZoneInfo(timezone))


def local_date(value: datetime, timezone: str) -> date:
    return to_local(value, timezone).date()
