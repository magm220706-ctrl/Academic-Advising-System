"""Parameterized repository queries for APPOINTMENT_SLOT records."""

from __future__ import annotations

import sqlite3
from typing import Any


def get_slot_by_id(conn: sqlite3.Connection, slot_id: int) -> dict[str, Any] | None:
    """Fetch a slot joined with its advisor details and active booking flag."""
    row = conn.execute(
        """
        SELECT
            s.slot_id,
            s.advisor_id,
            s.start_datetime,
            adv.first_name AS advisor_first_name,
            adv.last_name AS advisor_last_name,
            adv.email AS advisor_email,
            EXISTS (
                SELECT 1
                FROM APPOINTMENT a
                WHERE a.slot_id = s.slot_id
                  AND a.booking_status = 'Booked'
            ) AS is_booked
        FROM APPOINTMENT_SLOT s
        JOIN ADVISOR adv ON adv.advisor_id = s.advisor_id
        WHERE s.slot_id = ?
        """,
        (slot_id,),
    ).fetchone()
    return dict(row) if row is not None else None


def list_advisor_slots(
    conn: sqlite3.Connection,
    advisor_id: int,
    from_iso: str | None = None,
) -> list[dict[str, Any]]:
    """Return slots for an advisor ordered chronologically with derived booking state."""
    params: list[Any] = [advisor_id]
    where_extra = ""
    if from_iso is not None:
        where_extra = "AND s.start_datetime >= ?"
        params.append(from_iso)

    rows = conn.execute(
        f"""
        SELECT
            s.slot_id,
            s.advisor_id,
            s.start_datetime,
            EXISTS (
                SELECT 1
                FROM APPOINTMENT a
                WHERE a.slot_id = s.slot_id
                  AND a.booking_status = 'Booked'
            ) AS is_booked
        FROM APPOINTMENT_SLOT s
        WHERE s.advisor_id = ?
          {where_extra}
        ORDER BY s.start_datetime ASC
        """,
        tuple(params),
    ).fetchall()
    return [dict(row) for row in rows]


def list_available_future_slots(
    conn: sqlite3.Connection,
    now_iso: str,
    advisor_id: int | None = None,
    date_prefix: str | None = None,
) -> list[dict[str, Any]]:
    """Return future unbooked slots ordered chronologically (FR-02)."""
    clauses = [
        "s.start_datetime > ?",
        """NOT EXISTS (
            SELECT 1
            FROM APPOINTMENT a
            WHERE a.slot_id = s.slot_id
              AND a.booking_status = 'Booked'
        )""",
    ]
    params: list[Any] = [now_iso]

    if advisor_id is not None:
        clauses.append("s.advisor_id = ?")
        params.append(advisor_id)

    if date_prefix is not None:
        clauses.append("substr(s.start_datetime, 1, 10) = ?")
        params.append(date_prefix)

    where_sql = " AND ".join(clauses)
    rows = conn.execute(
        f"""
        SELECT
            s.slot_id,
            s.advisor_id,
            s.start_datetime,
            adv.first_name AS advisor_first_name,
            adv.last_name AS advisor_last_name,
            adv.email AS advisor_email
        FROM APPOINTMENT_SLOT s
        JOIN ADVISOR adv ON adv.advisor_id = s.advisor_id
        WHERE {where_sql}
        ORDER BY s.start_datetime ASC, adv.last_name ASC
        """,
        tuple(params),
    ).fetchall()
    return [dict(row) for row in rows]


def count_available_future_slots(
    conn: sqlite3.Connection,
    now_iso: str,
    advisor_id: int | None = None,
) -> int:
    """Count future slots that currently have no active Booked appointment."""
    clauses = [
        "s.start_datetime > ?",
        """NOT EXISTS (
            SELECT 1
            FROM APPOINTMENT a
            WHERE a.slot_id = s.slot_id
              AND a.booking_status = 'Booked'
        )""",
    ]
    params: list[Any] = [now_iso]
    if advisor_id is not None:
        clauses.append("s.advisor_id = ?")
        params.append(advisor_id)

    row = conn.execute(
        f"""
        SELECT COUNT(*) AS total
        FROM APPOINTMENT_SLOT s
        WHERE {' AND '.join(clauses)}
        """,
        tuple(params),
    ).fetchone()
    return int(row["total"]) if row is not None else 0


def insert_slot(
    conn: sqlite3.Connection,
    advisor_id: int,
    start_datetime_iso: str,
) -> int:
    """Insert a new appointment slot and return its generated slot_id."""
    cursor = conn.execute(
        """
        INSERT INTO APPOINTMENT_SLOT (advisor_id, start_datetime)
        VALUES (?, ?)
        """,
        (advisor_id, start_datetime_iso),
    )
    return int(cursor.lastrowid)
