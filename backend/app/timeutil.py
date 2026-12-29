"""Timestamp helpers. All stored timestamps are UTC ISO-8601 strings ending in Z."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_ts(ts: str) -> datetime:
    return datetime.strptime(ts, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)


def local_date(ts: str, offset_minutes: int) -> date:
    """Local calendar date of a UTC timestamp at a fixed UTC offset (no DST)."""
    return (parse_ts(ts) + timedelta(minutes=offset_minutes)).date()
