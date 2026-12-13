"""Dashboard aggregations and interactive calendar payloads for Student & Advisor portals."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from typing import Any

from advisio.data import appointment_repo, slot_repo
from advisio.services.booking_service import _enrich_appointment, get_available_slots
from advisio.utils.time_utils import (
    format_date_display,
    format_date_iso,
    format_time_range,
    is_today_iso,
    now_managua,
    to_iso,
)


def get_student_dashboard_data(
    conn: sqlite3.Connection,
    student_id: int,
    reference_now: datetime | None = None,
) -> dict[str, Any]:
    """Build real DB-backed KPIs, next appointment, and calendar events for a student."""
    current_dt = reference_now if reference_now is not None else now_managua()
    all_appts = appointment_repo.list_student_appointments(conn, student_id)
    enriched = [_enrich_appointment(a, reference_now=current_dt) for a in all_appts]

    upcoming_booked = [
        a for a in enriched if a["booking_status"] == "Booked" and a["is_future"]
    ]
    next_appointment = upcoming_booked[0] if upcoming_booked else None

    available_slots = get_available_slots(conn, reference_now=current_dt)
    available_count = len(available_slots)

    # Calendar events combine student's appointments + available dates
    calendar_events: list[dict[str, Any]] = []
    for a in enriched:
        if a["booking_status"] == "Booked":
            calendar_events.append(
                {
                    "date": a["date_iso"],
                    "type": "booked" if a["is_future"] else "completed",
                    "title": f"{a['start_time_display']} – {a['advisor_name']}",
                    "subtitle": a["meeting_reason"],
                    "status": a["display_status"],
                }
            )

    available_by_date: dict[str, int] = {}
    for s in available_slots:
        available_by_date[s["date_iso"]] = available_by_date.get(s["date_iso"], 0) + 1

    for date_iso, count in available_by_date.items():
        calendar_events.append(
            {
                "date": date_iso,
                "type": "available",
                "title": f"{count} open {'slot' if count == 1 else 'slots'} available",
                "subtitle": "Click Book Appointment to reserve a 30-minute session.",
                "status": "Open",
            }
        )

    return {
        "next_appointment": next_appointment,
        "upcoming_count": len(upcoming_booked),
        "available_count": available_count,
        "available_preview": available_slots[:4],
        "calendar_events": calendar_events,
        "today_iso": current_dt.date().isoformat(),
    }


def get_advisor_dashboard_data(
    conn: sqlite3.Connection,
    advisor_id: int,
    reference_now: datetime | None = None,
) -> dict[str, Any]:
    """Build real DB-backed KPIs, today's schedule, and calendar events for an advisor."""
    current_dt = reference_now if reference_now is not None else now_managua()
    now_str = to_iso(current_dt)

    status_counts = appointment_repo.count_advisor_appointments_by_status(
        conn, advisor_id=advisor_id, now_iso=now_str
    )
    available_slots_count = slot_repo.count_available_future_slots(
        conn, now_iso=now_str, advisor_id=advisor_id
    )

    all_appts = appointment_repo.list_advisor_appointments(conn, advisor_id=advisor_id)
    enriched_appts = [_enrich_appointment(a, reference_now=current_dt) for a in all_appts]

    todays_schedule = [
        a
        for a in enriched_appts
        if a["booking_status"] == "Booked" and is_today_iso(a["start_datetime"], current_dt)
    ]

    upcoming_preview = [
        a
        for a in enriched_appts
        if a["booking_status"] == "Booked" and a["is_future"]
    ][:3]

    all_slots = slot_repo.list_advisor_slots(conn, advisor_id=advisor_id, from_iso=now_str)

    calendar_events: list[dict[str, Any]] = []
    for a in enriched_appts:
        calendar_events.append(
            {
                "date": a["date_iso"],
                "type": "booked" if a["booking_status"] == "Booked" else "canceled",
                "title": f"{a['start_time_display']} – {a['student_name']}",
                "subtitle": a["meeting_reason"],
                "status": a["display_status"],
            }
        )

    for s in all_slots:
        if not s["is_booked"]:
            st, _ = format_time_range(s["start_datetime"])
            calendar_events.append(
                {
                    "date": format_date_iso(s["start_datetime"]),
                    "type": "available",
                    "title": f"{st} – Open slot",
                    "subtitle": f"{format_date_display(s['start_datetime'])} (30 min)",
                    "status": "Available",
                }
            )

    return {
        "upcoming_count": status_counts["upcoming_booked"],
        "available_slots_count": available_slots_count,
        "canceled_count": status_counts["canceled_total"],
        "todays_schedule": todays_schedule,
        "upcoming_preview": upcoming_preview,
        "calendar_events": calendar_events,
        "today_iso": current_dt.date().isoformat(),
    }
