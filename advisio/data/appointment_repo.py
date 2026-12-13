"""Parameterized repository queries for APPOINTMENT records."""

from __future__ import annotations

import sqlite3
from typing import Any


def insert_appointment(
    conn: sqlite3.Connection,
    student_id: int,
    slot_id: int,
    meeting_reason: str,
    created_at_iso: str,
) -> int:
    """Create a Booked appointment record and return its appointment_id."""
    cursor = conn.execute(
        """
        INSERT INTO APPOINTMENT (student_id, slot_id, meeting_reason, booking_status, created_at)
        VALUES (?, ?, ?, 'Booked', ?)
        """,
        (student_id, slot_id, meeting_reason, created_at_iso),
    )
    return int(cursor.lastrowid)


def get_appointment_detail(
    conn: sqlite3.Connection,
    appointment_id: int,
) -> dict[str, Any] | None:
    """Fetch a single appointment with student, slot, and advisor context."""
    row = conn.execute(
        """
        SELECT
            a.appointment_id,
            a.student_id,
            a.slot_id,
            a.meeting_reason,
            a.booking_status,
            a.created_at,
            s.advisor_id,
            s.start_datetime,
            st.first_name AS student_first_name,
            st.last_name AS student_last_name,
            st.email AS student_email,
            adv.first_name AS advisor_first_name,
            adv.last_name AS advisor_last_name,
            adv.email AS advisor_email
        FROM APPOINTMENT a
        JOIN APPOINTMENT_SLOT s ON s.slot_id = a.slot_id
        JOIN STUDENT st ON st.student_id = a.student_id
        JOIN ADVISOR adv ON adv.advisor_id = s.advisor_id
        WHERE a.appointment_id = ?
        """,
        (appointment_id,),
    ).fetchone()
    return dict(row) if row is not None else None


def list_student_appointments(
    conn: sqlite3.Connection,
    student_id: int,
) -> list[dict[str, Any]]:
    """Fetch all appointments belonging to a student, ordered by slot datetime."""
    rows = conn.execute(
        """
        SELECT
            a.appointment_id,
            a.student_id,
            a.slot_id,
            a.meeting_reason,
            a.booking_status,
            a.created_at,
            s.advisor_id,
            s.start_datetime,
            adv.first_name AS advisor_first_name,
            adv.last_name AS advisor_last_name,
            adv.email AS advisor_email
        FROM APPOINTMENT a
        JOIN APPOINTMENT_SLOT s ON s.slot_id = a.slot_id
        JOIN ADVISOR adv ON adv.advisor_id = s.advisor_id
        WHERE a.student_id = ?
        ORDER BY s.start_datetime ASC, a.appointment_id DESC
        """,
        (student_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def list_advisor_appointments(
    conn: sqlite3.Connection,
    advisor_id: int,
    min_start_iso: str | None = None,
    date_prefix: str | None = None,
    status_filter: str | None = None,
) -> list[dict[str, Any]]:
    """Fetch appointments for an advisor in chronological order with optional filters."""
    clauses = ["s.advisor_id = ?"]
    params: list[Any] = [advisor_id]

    if min_start_iso is not None:
        clauses.append("s.start_datetime >= ?")
        params.append(min_start_iso)

    if date_prefix is not None:
        clauses.append("substr(s.start_datetime, 1, 10) = ?")
        params.append(date_prefix)

    if status_filter in ("Booked", "Canceled"):
        clauses.append("a.booking_status = ?")
        params.append(status_filter)

    rows = conn.execute(
        f"""
        SELECT
            a.appointment_id,
            a.student_id,
            a.slot_id,
            a.meeting_reason,
            a.booking_status,
            a.created_at,
            s.advisor_id,
            s.start_datetime,
            st.first_name AS student_first_name,
            st.last_name AS student_last_name,
            st.email AS student_email
        FROM APPOINTMENT a
        JOIN APPOINTMENT_SLOT s ON s.slot_id = a.slot_id
        JOIN STUDENT st ON st.student_id = a.student_id
        WHERE {' AND '.join(clauses)}
        ORDER BY s.start_datetime ASC, a.appointment_id ASC
        """,
        tuple(params),
    ).fetchall()
    return [dict(row) for row in rows]


def mark_appointment_canceled(
    conn: sqlite3.Connection,
    appointment_id: int,
    student_id: int,
) -> int:
    """Update an active booking owned by student_id to Canceled; returns rowcount."""
    cursor = conn.execute(
        """
        UPDATE APPOINTMENT
        SET booking_status = 'Canceled'
        WHERE appointment_id = ?
          AND student_id = ?
          AND booking_status = 'Booked'
        """,
        (appointment_id, student_id),
    )
    return int(cursor.rowcount)


def count_advisor_appointments_by_status(
    conn: sqlite3.Connection,
    advisor_id: int,
    now_iso: str,
) -> dict[str, int]:
    """Return upcoming Booked count and total Canceled count for an advisor."""
    row = conn.execute(
        """
        SELECT
            COALESCE(SUM(CASE WHEN a.booking_status = 'Booked' AND s.start_datetime > ? THEN 1 ELSE 0 END), 0) AS upcoming_booked,
            COALESCE(SUM(CASE WHEN a.booking_status = 'Canceled' THEN 1 ELSE 0 END), 0) AS canceled_total
        FROM APPOINTMENT a
        JOIN APPOINTMENT_SLOT s ON s.slot_id = a.slot_id
        WHERE s.advisor_id = ?
        """,
        (now_iso, advisor_id),
    ).fetchone()
    if row is None:
        return {"upcoming_booked": 0, "canceled_total": 0}
    return {
        "upcoming_booked": int(row["upcoming_booked"]),
        "canceled_total": int(row["canceled_total"]),
    }
