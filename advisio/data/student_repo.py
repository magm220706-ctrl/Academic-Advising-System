"""Parameterized repository queries for STUDENT records."""

from __future__ import annotations

import sqlite3
from typing import Any


def list_all_students(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Return all students ordered alphabetically by last and first name."""
    rows = conn.execute(
        """
        SELECT student_id, first_name, last_name, email
        FROM STUDENT
        ORDER BY last_name ASC, first_name ASC
        """
    ).fetchall()
    return [dict(row) for row in rows]


def get_student_by_id(conn: sqlite3.Connection, student_id: int) -> dict[str, Any] | None:
    """Fetch a single student by primary key."""
    row = conn.execute(
        """
        SELECT student_id, first_name, last_name, email
        FROM STUDENT
        WHERE student_id = ?
        """,
        (student_id,),
    ).fetchone()
    return dict(row) if row is not None else None


def get_student_by_email(conn: sqlite3.Connection, email: str) -> dict[str, Any] | None:
    """Fetch a single student by case-insensitive email address."""
    row = conn.execute(
        """
        SELECT student_id, first_name, last_name, email
        FROM STUDENT
        WHERE lower(email) = lower(?)
        """,
        (email.strip(),),
    ).fetchone()
    return dict(row) if row is not None else None
