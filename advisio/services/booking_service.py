"""Student booking and cancellation business logic (UC-01, BR-01..BR-07)."""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from advisio.config import REASON_MAX_LENGTH, REASON_MIN_LENGTH
from advisio.data import appointment_repo, slot_repo
from advisio.data.db import immediate_transaction
from advisio.utils.time_utils import (
    format_date_display,
    format_date_iso,
    format_time_range,
    is_future_iso,
    now_iso,
    now_managua,
)


@dataclass
class ServiceResult:
    """Structured outcome returned by service-layer operations."""

    ok: bool
    data: Any = None
    error: str | None = None
    status_code: int = 200


def _enrich_slot(slot: dict[str, Any]) -> dict[str, Any]:
    """Attach formatted date, dynamic 30-min start/end times, and advisor display name."""
    start_time, end_time = format_time_range(slot["start_datetime"])
    return {
        **slot,
        "date_iso": format_date_iso(slot["start_datetime"]),
        "date_display": format_date_display(slot["start_datetime"]),
        "start_time_display": start_time,
        "end_time_display": end_time,
        "advisor_name": f"{slot['advisor_first_name']} {slot['advisor_last_name']}",
    }


def _enrich_appointment(
    appt: dict[str, Any],
    reference_now: datetime | None = None,
) -> dict[str, Any]:
    """Attach computed display fields and eligibility flags to an appointment row."""
    start_time, end_time = format_time_range(appt["start_datetime"])
    is_future = is_future_iso(appt["start_datetime"], reference_now=reference_now)
    is_booked = appt["booking_status"] == "Booked"

    if appt["booking_status"] == "Canceled":
        display_status = "Canceled"
    elif is_future:
        display_status = "Booked"
    else:
        display_status = "Completed"

    enriched: dict[str, Any] = {
        **appt,
        "date_iso": format_date_iso(appt["start_datetime"]),
        "date_display": format_date_display(appt["start_datetime"]),
        "start_time_display": start_time,
        "end_time_display": end_time,
        "is_future": is_future,
        "can_cancel": bool(is_booked and is_future),
        "display_status": display_status,
    }
    if "advisor_first_name" in appt:
        enriched["advisor_name"] = f"{appt['advisor_first_name']} {appt['advisor_last_name']}"
    if "student_first_name" in appt:
        enriched["student_name"] = f"{appt['student_first_name']} {appt['student_last_name']}"
    return enriched


def validate_meeting_reason(raw_reason: str | None) -> tuple[str | None, str | None]:
    """Validate and trim meeting reason according to BR-07 (5-250 chars)."""
    trimmed = (raw_reason or "").strip()
    length = len(trimmed)
    if length < REASON_MIN_LENGTH:
        return None, (
            f"Meeting reason is too short ({length} characters). "
            f"Please describe your advising topic using at least {REASON_MIN_LENGTH} characters."
        )
    if length > REASON_MAX_LENGTH:
        return None, (
            f"Meeting reason is too long ({length} characters). "
            f"Please shorten your description to {REASON_MAX_LENGTH} characters or fewer."
        )
    return trimmed, None


def get_available_slots(
    conn: sqlite3.Connection,
    advisor_id: int | None = None,
    date_prefix: str | None = None,
    reference_now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Return all future unbooked slots formatted for the booking UI (FR-02)."""
    ref_iso = (reference_now.isoformat() if reference_now is not None else now_iso())
    rows = slot_repo.list_available_future_slots(
        conn,
        now_iso=ref_iso,
        advisor_id=advisor_id,
        date_prefix=date_prefix,
    )
    return [_enrich_slot(row) for row in rows]


def create_booking(
    conn: sqlite3.Connection,
    student_id: int,
    slot_id: int | None,
    raw_meeting_reason: str | None,
    reference_now: datetime | None = None,
) -> ServiceResult:
    """
    Execute UC-01: Book Appointment with full server-side rule validation.

    Enforces BR-01, BR-02, BR-06, BR-07 and NFR-05 using BEGIN IMMEDIATE
    and the partial unique index on APPOINTMENT(slot_id).
    """
    if slot_id is None:
        return ServiceResult(
            ok=False,
            error="No appointment time slot was selected. Choose an available 30-minute slot and try again.",
            status_code=400,
        )

    cleaned_reason, reason_error = validate_meeting_reason(raw_meeting_reason)
    if reason_error or cleaned_reason is None:
        return ServiceResult(ok=False, error=reason_error, status_code=400)

    current_dt = reference_now if reference_now is not None else now_managua()
    created_iso = current_dt.isoformat()

    try:
        with immediate_transaction(conn):
            slot = slot_repo.get_slot_by_id(conn, slot_id)
            if slot is None:
                return ServiceResult(
                    ok=False,
                    error="The selected appointment slot could not be found. Refresh available slots and select another time.",
                    status_code=404,
                )

            if not is_future_iso(slot["start_datetime"], reference_now=current_dt):
                return ServiceResult(
                    ok=False,
                    error="This appointment time has already passed. Select a future 30-minute slot instead.",
                    status_code=400,
                )

            if slot["is_booked"]:
                return ServiceResult(
                    ok=False,
                    error="This slot was just booked by another student. Please choose a different available time.",
                    status_code=409,
                )

            appointment_id = appointment_repo.insert_appointment(
                conn,
                student_id=student_id,
                slot_id=slot_id,
                meeting_reason=cleaned_reason,
                created_at_iso=created_iso,
            )
    except sqlite3.IntegrityError:
        return ServiceResult(
            ok=False,
            error="This slot is no longer available because another booking was confirmed first. Please choose another slot.",
            status_code=409,
        )

    detail = appointment_repo.get_appointment_detail(conn, appointment_id)
    return ServiceResult(
        ok=True,
        data=_enrich_appointment(detail, reference_now=current_dt) if detail else None,
        status_code=201,
    )


def get_student_confirmation(
    conn: sqlite3.Connection,
    student_id: int,
    appointment_id: int,
) -> ServiceResult:
    """Return a single appointment confirmation owned by the current student."""
    appt = appointment_repo.get_appointment_detail(conn, appointment_id)
    if appt is None:
        return ServiceResult(
            ok=False,
            error="Appointment confirmation not found.",
            status_code=404,
        )
    if int(appt["student_id"]) != int(student_id):
        return ServiceResult(
            ok=False,
            error="You are not authorized to view another student's appointment confirmation.",
            status_code=403,
        )
    return ServiceResult(ok=True, data=_enrich_appointment(appt), status_code=200)


def get_student_appointments_overview(
    conn: sqlite3.Connection,
    student_id: int,
    reference_now: datetime | None = None,
) -> dict[str, list[dict[str, Any]]]:
    """Split a student's appointments into upcoming (Booked + future) and history."""
    current_dt = reference_now if reference_now is not None else now_managua()
    rows = appointment_repo.list_student_appointments(conn, student_id)
    upcoming: list[dict[str, Any]] = []
    history: list[dict[str, Any]] = []

    for row in rows:
        item = _enrich_appointment(row, reference_now=current_dt)
        if item["booking_status"] == "Booked" and item["is_future"]:
            upcoming.append(item)
        else:
            history.append(item)

    # Show history most recent first for clarity
    history.sort(key=lambda x: x["start_datetime"], reverse=True)
    return {"upcoming": upcoming, "history": history}


def cancel_appointment(
    conn: sqlite3.Connection,
    student_id: int,
    appointment_id: int,
    reference_now: datetime | None = None,
) -> ServiceResult:
    """
    Cancel a student's own future Booked appointment (BR-03, BR-04, BR-05, NFR-03).
    """
    current_dt = reference_now if reference_now is not None else now_managua()

    with immediate_transaction(conn):
        appt = appointment_repo.get_appointment_detail(conn, appointment_id)
        if appt is None:
            return ServiceResult(
                ok=False,
                error="The requested appointment could not be found.",
                status_code=404,
            )

        if int(appt["student_id"]) != int(student_id):
            return ServiceResult(
                ok=False,
                error="You can only cancel your own appointments.",
                status_code=403,
            )

        if appt["booking_status"] != "Booked":
            return ServiceResult(
                ok=False,
                error="This appointment has already been canceled.",
                status_code=400,
            )

        if not is_future_iso(appt["start_datetime"], reference_now=current_dt):
            return ServiceResult(
                ok=False,
                error="Past or in-progress appointments cannot be canceled after their scheduled start time.",
                status_code=400,
            )

        updated = appointment_repo.mark_appointment_canceled(
            conn,
            appointment_id=appointment_id,
            student_id=student_id,
        )
        if updated != 1:
            return ServiceResult(
                ok=False,
                error="Unable to cancel the appointment. Please refresh your schedule and try again.",
                status_code=409,
            )

    updated_detail = appointment_repo.get_appointment_detail(conn, appointment_id)
    return ServiceResult(
        ok=True,
        data=_enrich_appointment(updated_detail, reference_now=current_dt)
        if updated_detail
        else None,
        status_code=200,
    )
