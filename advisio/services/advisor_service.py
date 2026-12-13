"""Advisor availability publishing and schedule management (BR-08, FR-01, FR-11, FR-13)."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta
from typing import Any

from advisio.config import SLOT_DURATION_MINUTES
from advisio.data import appointment_repo, slot_repo
from advisio.data.db import immediate_transaction
from advisio.services.booking_service import ServiceResult, _enrich_appointment
from advisio.utils.time_utils import (
    combine_date_time,
    format_date_display,
    format_date_iso,
    format_time_display,
    format_time_range,
    now_managua,
    parse_iso,
    to_iso,
)


def publish_slot(
    conn: sqlite3.Connection,
    advisor_id: int,
    date_str: str | None,
    time_str: str | None,
    reference_now: datetime | None = None,
) -> ServiceResult:
    """
    Publish a 30-minute advising slot for an advisor while preventing overlaps (BR-08, FR-13).
    """
    if not date_str or not time_str:
        return ServiceResult(
            ok=False,
            error="Both an appointment date and starting time are required to publish a slot.",
            status_code=400,
        )

    try:
        new_start = combine_date_time(date_str, time_str)
    except ValueError:
        return ServiceResult(
            ok=False,
            error="Invalid date or time format. Use YYYY-MM-DD for date and HH:MM for starting time.",
            status_code=400,
        )

    current_dt = reference_now if reference_now is not None else now_managua()
    if new_start <= current_dt:
        return ServiceResult(
            ok=False,
            error="Cannot publish a slot in the past. Choose a future date and time in America/Managua (UTC-6).",
            status_code=400,
        )

    new_end = new_start + timedelta(minutes=SLOT_DURATION_MINUTES)
    new_start_iso = to_iso(new_start)

    try:
        with immediate_transaction(conn):
            existing_slots = slot_repo.list_advisor_slots(conn, advisor_id=advisor_id)
            for existing in existing_slots:
                existing_start = parse_iso(existing["start_datetime"])
                existing_end = existing_start + timedelta(minutes=SLOT_DURATION_MINUTES)
                # Standard interval overlap condition: [new_start, new_end) overlaps [existing_start, existing_end)
                if new_start < existing_end and existing_start < new_end:
                    conflict_date = format_date_display(existing["start_datetime"])
                    c_start, c_end = format_time_range(existing["start_datetime"])
                    return ServiceResult(
                        ok=False,
                        error=(
                            f"This slot overlaps with an existing advising window on {conflict_date} "
                            f"({c_start} – {c_end}). Choose a starting time at least 30 minutes apart."
                        ),
                        status_code=409,
                    )

            slot_id = slot_repo.insert_slot(
                conn,
                advisor_id=advisor_id,
                start_datetime_iso=new_start_iso,
            )
    except sqlite3.IntegrityError:
        return ServiceResult(
            ok=False,
            error="An advising slot already exists at that exact date and time. Please select a different time.",
            status_code=409,
        )

    created = slot_repo.get_slot_by_id(conn, slot_id)
    if created is not None:
        s_t, e_t = format_time_range(created["start_datetime"])
        created = {
            **created,
            "date_iso": format_date_iso(created["start_datetime"]),
            "date_display": format_date_display(created["start_datetime"]),
            "start_time_display": s_t,
            "end_time_display": e_t,
        }
    return ServiceResult(ok=True, data=created, status_code=201)


def list_advisor_published_slots(
    conn: sqlite3.Connection,
    advisor_id: int,
    reference_now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Return future published slots for an advisor with derived availability labels."""
    current_dt = reference_now if reference_now is not None else now_managua()
    rows = slot_repo.list_advisor_slots(
        conn,
        advisor_id=advisor_id,
        from_iso=to_iso(current_dt),
    )
    formatted: list[dict[str, Any]] = []
    for row in rows:
        s_t, e_t = format_time_range(row["start_datetime"])
        formatted.append(
            {
                **row,
                "date_iso": format_date_iso(row["start_datetime"]),
                "date_display": format_date_display(row["start_datetime"]),
                "start_time_display": s_t,
                "end_time_display": e_t,
                "status_label": "Booked" if row["is_booked"] else "Available",
            }
        )
    return formatted


def list_advisor_upcoming_appointments(
    conn: sqlite3.Connection,
    advisor_id: int,
    date_filter: str | None = None,
    status_filter: str = "All",
    reference_now: datetime | None = None,
) -> list[dict[str, Any]]:
    """
    Return chronological upcoming appointments for an advisor (FR-11).

    Supports date filtering (YYYY-MM-DD) and status filtering ('All', 'Booked', 'Canceled'),
    defaulting to 'All' as required.
    """
    current_dt = reference_now if reference_now is not None else now_managua()
    normalized_status = status_filter if status_filter in ("All", "Booked", "Canceled") else "All"
    normalized_date = date_filter.strip() if date_filter and date_filter.strip() else None

    rows = appointment_repo.list_advisor_appointments(
        conn,
        advisor_id=advisor_id,
        min_start_iso=to_iso(current_dt),
        date_prefix=normalized_date,
        status_filter=None if normalized_status == "All" else normalized_status,
    )
    return [_enrich_appointment(row, reference_now=current_dt) for row in rows]


def build_time_presets() -> list[dict[str, str]]:
    """Generate clean 30-minute starting time presets (08:00 through 17:30)."""
    presets: list[dict[str, str]] = []
    base = datetime(2026, 1, 1, 8, 0)
    while base.hour < 18:
        presets.append(
            {
                "value": base.strftime("%H:%M"),
                "label": format_time_display(base),
            }
        )
        base += timedelta(minutes=SLOT_DURATION_MINUTES)
    return presets
