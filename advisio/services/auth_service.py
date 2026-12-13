"""Demonstration authentication and session identity lookup."""

from __future__ import annotations

import sqlite3
from typing import Any

from advisio.data import advisor_repo, student_repo

ROLE_STUDENT = "STUDENT"
ROLE_ADVISOR = "ADVISOR"


def list_demo_accounts(conn: sqlite3.Connection) -> dict[str, list[dict[str, Any]]]:
    """Return available fictional Student and Advisor demo accounts."""
    return {
        "students": student_repo.list_all_students(conn),
        "advisors": advisor_repo.list_all_advisors(conn),
    }


def authenticate_demo_user(
    conn: sqlite3.Connection,
    role: str,
    email: str,
) -> tuple[dict[str, Any] | None, str | None]:
    """
    Resolve a fictional demo account by role and email.

    Returns (user_dict, error_message).
    """
    normalized_role = (role or "").strip().upper()
    normalized_email = (email or "").strip().lower()

    if normalized_role not in (ROLE_STUDENT, ROLE_ADVISOR):
        return None, "Please select whether you are signing in as a Student or Academic Advisor."

    if not normalized_email:
        return None, "Please select or enter a demonstration account email address to sign in."

    if normalized_role == ROLE_STUDENT:
        student = student_repo.get_student_by_email(conn, normalized_email)
        if student is None:
            return None, (
                f"No student account matched '{normalized_email}'. "
                "Select one of the fictional @example.com student accounts from the list."
            )
        return {
            "user_id": student["student_id"],
            "role": ROLE_STUDENT,
            "first_name": student["first_name"],
            "last_name": student["last_name"],
            "full_name": f"{student['first_name']} {student['last_name']}",
            "email": student["email"],
        }, None

    advisor = advisor_repo.get_advisor_by_email(conn, normalized_email)
    if advisor is None:
        return None, (
            f"No academic advisor account matched '{normalized_email}'. "
            "Select one of the fictional @example.com advisor accounts from the list."
        )
    return {
        "user_id": advisor["advisor_id"],
        "role": ROLE_ADVISOR,
        "first_name": advisor["first_name"],
        "last_name": advisor["last_name"],
        "full_name": f"{advisor['first_name']} {advisor['last_name']}",
        "email": advisor["email"],
    }, None


def load_session_user(
    conn: sqlite3.Connection,
    user_id: int | None,
    role: str | None,
) -> dict[str, Any] | None:
    """Resolve current user details from database using minimal session identifiers."""
    if user_id is None or role not in (ROLE_STUDENT, ROLE_ADVISOR):
        return None

    if role == ROLE_STUDENT:
        student = student_repo.get_student_by_id(conn, int(user_id))
        if student is None:
            return None
        return {
            "user_id": student["student_id"],
            "role": ROLE_STUDENT,
            "first_name": student["first_name"],
            "last_name": student["last_name"],
            "full_name": f"{student['first_name']} {student['last_name']}",
            "email": student["email"],
        }

    advisor = advisor_repo.get_advisor_by_id(conn, int(user_id))
    if advisor is None:
        return None
    return {
        "user_id": advisor["advisor_id"],
        "role": ROLE_ADVISOR,
        "first_name": advisor["first_name"],
        "last_name": advisor["last_name"],
        "full_name": f"{advisor['first_name']} {advisor['last_name']}",
        "email": advisor["email"],
    }
