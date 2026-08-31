"""Time helpers — everything in the API is UTC and ISO-8601."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def iso(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc).isoformat()


def hours_ago(hours: float) -> datetime:
    return utcnow() - timedelta(hours=hours)


def days_ago(days: float) -> datetime:
    return utcnow() - timedelta(days=days)


def shift_for(dt: datetime) -> str:
    h = dt.hour
    if 6 <= h < 14:
        return "A"
    if 14 <= h < 22:
        return "B"
    return "C"
