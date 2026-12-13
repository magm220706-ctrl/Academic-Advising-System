"""Repeatable database initialization and fictional sample data seeder."""

from __future__ import annotations

import argparse
from datetime import datetime, timedelta

from advisio.config import Config
from advisio.data.db import create_connection, immediate_transaction, init_schema
from advisio.utils.time_utils import MANAGUA_TZ, now_managua, to_iso

FICTIONAL_STUDENTS: list[tuple[str, str, str]] = [
    ("Elena", "Vega", "elena.vega@example.com"),
    ("Mateo", "Solis", "mateo.solis@example.com"),
    ("Camila", "Rojas", "camila.rojas@example.com"),
    ("Lucas", "Paredes", "lucas.paredes@example.com"),
    ("Valeria", "Castro", "valeria.castro@example.com"),
]

FICTIONAL_ADVISORS: list[tuple[str, str, str]] = [
    ("Clara", "Mendez", "clara.mendez@example.com"),
    ("David", "Chen", "david.chen@example.com"),
    ("Sofia", "Navarro", "sofia.navarro@example.com"),
]


def _at_local(base_date: datetime, day_offset: int, hour: int, minute: int) -> str:
    """Return an America/Managua ISO 8601 string at a fixed wall-clock time."""
    target = (base_date + timedelta(days=day_offset)).replace(
        hour=hour, minute=minute, second=0, microsecond=0, tzinfo=MANAGUA_TZ
    )
    return to_iso(target)


def seed_demo_data(db_path: str, reset: bool = False) -> bool:
    """
    Initialize schema and seed fictional data when the database has no users yet.

    Returns True if seeding was performed, False if existing data was preserved.
    When reset=True, clears all rows and re-seeds fresh demo records.
    """
    init_schema(db_path)
    conn = create_connection(db_path)
    try:
        with immediate_transaction(conn):
            if reset:
                conn.execute("DELETE FROM APPOINTMENT;")
                conn.execute("DELETE FROM APPOINTMENT_SLOT;")
                conn.execute("DELETE FROM STUDENT;")
                conn.execute("DELETE FROM ADVISOR;")
                conn.execute(
                    "DELETE FROM sqlite_sequence WHERE name IN ('APPOINTMENT', 'APPOINTMENT_SLOT', 'STUDENT', 'ADVISOR');"
                )

            student_count = conn.execute("SELECT COUNT(*) FROM STUDENT;").fetchone()[0]
            advisor_count = conn.execute("SELECT COUNT(*) FROM ADVISOR;").fetchone()[0]
            if student_count > 0 or advisor_count > 0:
                return False

            student_ids: list[int] = []
            for first_name, last_name, email in FICTIONAL_STUDENTS:
                cur = conn.execute(
                    "INSERT INTO STUDENT (first_name, last_name, email) VALUES (?, ?, ?)",
                    (first_name, last_name, email),
                )
                student_ids.append(int(cur.lastrowid))

            advisor_ids: list[int] = []
            for first_name, last_name, email in FICTIONAL_ADVISORS:
                cur = conn.execute(
                    "INSERT INTO ADVISOR (first_name, last_name, email) VALUES (?, ?, ?)",
                    (first_name, last_name, email),
                )
                advisor_ids.append(int(cur.lastrowid))

            now = now_managua()
            created_past = to_iso(now - timedelta(days=12))
            created_recent = to_iso(now - timedelta(days=1, hours=2))

            # Ensure today still has upcoming slots if seeded late at night by
            # anchoring future slots starting tomorrow (+1 day) through +12 days,
            # plus same-day upcoming slot if current time is before 16:00.
            future_slot_ids: list[tuple[int, int]] = []  # (advisor_idx, slot_id)

            # Optional same-day afternoon/late slot if still in the future
            if now.hour < 16:
                for adv_idx, adv_id in enumerate(advisor_ids):
                    hour = max(now.hour + 1, 14)
                    slot_iso = _at_local(now, 0, hour, 0 if adv_idx % 2 == 0 else 30)
                    cur = conn.execute(
                        "INSERT INTO APPOINTMENT_SLOT (advisor_id, start_datetime) VALUES (?, ?)",
                        (adv_id, slot_iso),
                    )
                    future_slot_ids.append((adv_idx, int(cur.lastrowid)))

            # Create 36 future slots across days +1 to +10 across all 3 advisors
            schedule_matrix = [
                # (day_offset, advisor_idx, [(hour, minute), ...])
                (1, 0, [(9, 0), (9, 30), (10, 30), (14, 0)]),
                (1, 1, [(10, 0), (11, 0), (15, 0)]),
                (1, 2, [(9, 30), (13, 30), (16, 0)]),
                (2, 0, [(9, 0), (11, 0), (14, 30)]),
                (2, 1, [(9, 30), (13, 0), (15, 30)]),
                (2, 2, [(10, 0), (11, 30), (14, 0)]),
                (3, 0, [(10, 0), (14, 0)]),
                (3, 1, [(9, 0), (11, 30)]),
                (3, 2, [(10, 30), (15, 0)]),
                (4, 0, [(9, 0), (10, 30), (15, 0)]),
                (5, 1, [(9, 30), (14, 0), (16, 0)]),
                (6, 2, [(9, 0), (11, 0), (14, 30)]),
                (7, 0, [(10, 0), (13, 30)]),
                (8, 1, [(10, 30), (14, 30)]),
                (9, 2, [(9, 30), (15, 30)]),
            ]

            for day_offset, adv_idx, times in schedule_matrix:
                adv_id = advisor_ids[adv_idx]
                for hour, minute in times:
                    slot_iso = _at_local(now, day_offset, hour, minute)
                    cur = conn.execute(
                        "INSERT INTO APPOINTMENT_SLOT (advisor_id, start_datetime) VALUES (?, ?)",
                        (adv_id, slot_iso),
                    )
                    future_slot_ids.append((adv_idx, int(cur.lastrowid)))

            # Create historical slots (days -7 to -1)
            past_slot_ids: list[int] = []
            past_matrix = [
                (-7, 0, (10, 0)),
                (-5, 1, (14, 0)),
                (-4, 2, (11, 0)),
                (-3, 0, (9, 30)),
                (-2, 1, (15, 0)),
                (-1, 2, (10, 30)),
            ]
            for day_offset, adv_idx, (hour, minute) in past_matrix:
                slot_iso = _at_local(now, day_offset, hour, minute)
                cur = conn.execute(
                    "INSERT INTO APPOINTMENT_SLOT (advisor_id, start_datetime) VALUES (?, ?)",
                    (advisor_ids[adv_idx], slot_iso),
                )
                past_slot_ids.append(int(cur.lastrowid))

            # Historical appointments (both Booked/Completed and Canceled)
            historical_bookings = [
                (
                    student_ids[0],
                    past_slot_ids[0],
                    "Degree audit review for Fall 2026 MIS core sequence.",
                    "Booked",
                    created_past,
                ),
                (
                    student_ids[1],
                    past_slot_ids[1],
                    "Discuss prerequisite waiver for ISM4113 Systems Design.",
                    "Booked",
                    created_past,
                ),
                (
                    student_ids[2],
                    past_slot_ids[2],
                    "Initial internship credit eligibility check.",
                    "Canceled",
                    created_past,
                ),
                (
                    student_ids[0],
                    past_slot_ids[3],
                    "Mid-semester academic progress check-in.",
                    "Booked",
                    created_past,
                ),
                (
                    student_ids[3],
                    past_slot_ids[4],
                    "Change minor concentration from Finance to Analytics.",
                    "Booked",
                    created_past,
                ),
                (
                    student_ids[4],
                    past_slot_ids[5],
                    "Transfer credit evaluation for statistics elective.",
                    "Canceled",
                    created_past,
                ),
            ]
            for stu_id, slot_id, reason, status, created in historical_bookings:
                conn.execute(
                    """
                    INSERT INTO APPOINTMENT (student_id, slot_id, meeting_reason, booking_status, created_at)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (stu_id, slot_id, reason, status, created),
                )

            # Active future bookings (keep plenty of slots open!)
            active_future_bookings = [
                (
                    student_ids[0],
                    future_slot_ids[0][1],
                    "Spring 2027 course registration plan and capstone timing.",
                ),
                (
                    student_ids[1],
                    future_slot_ids[4][1],
                    "Review graduation checklist and upper-division electives.",
                ),
                (
                    student_ids[2],
                    future_slot_ids[7][1],
                    "Discuss study abroad credit transfer equivalency.",
                ),
                (
                    student_ids[3],
                    future_slot_ids[10][1],
                    "Schedule adjustment for part-time work conflict.",
                ),
                (
                    student_ids[4],
                    future_slot_ids[14][1],
                    "Academic honors track application and advisor sign-off.",
                ),
            ]
            for stu_id, slot_id, reason in active_future_bookings:
                conn.execute(
                    """
                    INSERT INTO APPOINTMENT (student_id, slot_id, meeting_reason, booking_status, created_at)
                    VALUES (?, ?, ?, 'Booked', ?)
                    """,
                    (stu_id, slot_id, reason, created_recent),
                )

            # Canceled future appointments (these slots remain available for booking!)
            canceled_future_bookings = [
                (
                    student_ids[0],
                    future_slot_ids[2][1],
                    "Course add/drop question resolved prior to meeting.",
                ),
                (
                    student_ids[2],
                    future_slot_ids[5][1],
                    "Rescheduling advising session to next week.",
                ),
                (
                    student_ids[1],
                    future_slot_ids[8][1],
                    "Needed to swap morning slot due to lab schedule.",
                ),
            ]
            for stu_id, slot_id, reason in canceled_future_bookings:
                conn.execute(
                    """
                    INSERT INTO APPOINTMENT (student_id, slot_id, meeting_reason, booking_status, created_at)
                    VALUES (?, ?, ?, 'Canceled', ?)
                    """,
                    (stu_id, slot_id, reason, created_recent),
                )

            return True
    finally:
        conn.close()


def main() -> None:
    """CLI entry point for initializing or resetting the demo database."""
    parser = argparse.ArgumentParser(description="Initialize Advisio SQLite database.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Clear existing records and re-seed fresh demonstration data.",
    )
    parser.add_argument(
        "--db-path",
        default=Config.DATABASE_PATH,
        help="Path to SQLite database file.",
    )
    args = parser.parse_args()
    seeded = seed_demo_data(args.db_path, reset=args.reset)
    if seeded:
        print(f"Database initialized and seeded at: {args.db_path}")
    else:
        print(f"Existing database preserved at: {args.db_path} (use --reset to re-seed)")


if __name__ == "__main__":
    main()
