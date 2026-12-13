"""Parameterized repository queries for ADVISOR records."""

from __future__ import annotations

import sqlite3
from typing import Any


def list_all_advisors(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    """Return all advisors ordered alphabetically by last and first name."""
    rows = conn.execute(
        """
        SELECT advisor_id, first_name, last_name, email
        FROM ADVISOR
        ORDER BY last_name ASC, first_name ASC
        """
    ).fetchall()
    return [dict(row) for row in rows]


def get_advisor_by_id(conn: sqlite3.Connection, advisor_id: int) -> dict[str, Any] | None:
    """Fetch a single advisor by primary key."""
    row = conn.execute(
        """
        SELECT advisor_id, first_name, last_name, email
        FROM ADVISOR
        WHERE advisor_id = ?
        """,
        (advisor_id,),
    ).fetchone()
    return dict(row) if row is not None else None


def get_advisor_by_email(conn: sqlite3.Connection, email: str) -> dict[str, Any] | None:
    """Fetch a single advisor by case-insensitive email address."""
    row = conn.execute(
        """
        SELECT advisor_id, first_name, last_name, email
        FROM ADVISOR
        WHERE lower(email) = lower(?)
        """,
        (email.strip(),),
    ).fetchone()
    return dict(row) if row is not None else None
