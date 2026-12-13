"""Timezone-aware date and time utilities for America/Managua (UTC-6)."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from advisio.config import APP_TIMEZONE, SLOT_DURATION_MINUTES

MANAGUA_TZ: ZoneInfo = APP_TIMEZONE


def now_managua() -> datetime:
    """Return the current aware datetime in America/Managua."""
    return datetime.now(MANAGUA_TZ).replace(microsecond=0)


def now_iso() -> str:
    """Return the current America/Managua datetime as an ISO 8601 string."""
    return now_managua().isoformat()


def parse_iso(value: str) -> datetime:
    """Parse an ISO 8601 datetime string and normalize to America/Managua."""
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=MANAGUA_TZ)
    return dt.astimezone(MANAGUA_TZ)


def to_iso(dt: datetime) -> str:
    """Normalize a datetime to America/Managua ISO 8601 format without microseconds."""
    if dt.tzinfo is None:
        aware = dt.replace(tzinfo=MANAGUA_TZ)
    else:
        aware = dt.astimezone(MANAGUA_TZ)
    return aware.replace(microsecond=0).isoformat()


def combine_date_time(date_str: str, time_str: str) -> datetime:
    """Parse YYYY-MM-DD and HH:MM strings into an aware America/Managua datetime."""
    parsed_date = date.fromisoformat(date_str.strip())
    parsed_time = time.fromisoformat(time_str.strip())
    return datetime.combine(parsed_date, parsed_time, tzinfo=MANAGUA_TZ).replace(
        second=0, microsecond=0
    )


def compute_end_datetime(start_iso: str) -> datetime:
    """Dynamically calculate the ending datetime (+30 minutes) from start ISO."""
    return parse_iso(start_iso) + timedelta(minutes=SLOT_DURATION_MINUTES)


def format_date_display(start_iso: str) -> str:
    """Return a readable date string such as 'Mon, Dec 14, 2026'."""
    dt = parse_iso(start_iso)
    return dt.strftime("%a, %b %d, %Y")


def format_date_iso(start_iso: str) -> str:
    """Return YYYY-MM-DD in America/Managua."""
    return parse_iso(start_iso).date().isoformat()


def format_time_display(dt: datetime) -> str:
    """Return 12-hour formatted time without leading zero (e.g. '9:00 AM')."""
    formatted = dt.strftime("%I:%M %p")
    return formatted.lstrip("0")


def format_time_range(start_iso: str) -> tuple[str, str]:
    """Return (start_time_str, end_time_str) dynamically computed for 30-min slot."""
    start_dt = parse_iso(start_iso)
    end_dt = start_dt + timedelta(minutes=SLOT_DURATION_MINUTES)
    return format_time_display(start_dt), format_time_display(end_dt)


def is_future_iso(start_iso: str, reference_now: datetime | None = None) -> bool:
    """Return True if start_iso is strictly after reference_now in America/Managua."""
    current = reference_now if reference_now is not None else now_managua()
    return parse_iso(start_iso) > current


def is_today_iso(start_iso: str, reference_now: datetime | None = None) -> bool:
    """Return True if start_iso falls on the current America/Managua calendar date."""
    current = reference_now if reference_now is not None else now_managua()
    return parse_iso(start_iso).date() == current.date()
