"""Unit and integration tests for Advisio business rules and database persistence."""

from __future__ import annotations

import os
import sqlite3
import tempfile
import unittest
from datetime import timedelta

from advisio.data import appointment_repo, slot_repo
from advisio.data.db import create_connection
from advisio.data.seed import seed_demo_data
from advisio.services import advisor_service, booking_service
from advisio.utils.time_utils import now_managua, to_iso
from app import create_app


class BookingRulesTestCase(unittest.TestCase):
    """Verify BR-01 through BR-08 and database persistence on isolated temp DBs."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_advisio.db")
        seed_demo_data(self.db_path, reset=True)
        self.conn = create_connection(self.db_path)

    def tearDown(self) -> None:
        self.conn.close()
        self.temp_dir.cleanup()

    def _create_future_slot(self, advisor_id: int = 1, hours_ahead: int = 48) -> int:
        future_dt = (now_managua() + timedelta(hours=hours_ahead)).replace(
            minute=0, second=0, microsecond=0
        )
        return slot_repo.insert_slot(self.conn, advisor_id=advisor_id, start_datetime_iso=to_iso(future_dt))

    def _create_past_slot(self, advisor_id: int = 1, hours_ago: int = 24) -> int:
        past_dt = (now_managua() - timedelta(hours=hours_ago)).replace(
            minute=0, second=0, microsecond=0
        )
        return slot_repo.insert_slot(self.conn, advisor_id=advisor_id, start_datetime_iso=to_iso(past_dt))

    def test_successful_appointment_booking(self) -> None:
        slot_id = self._create_future_slot(advisor_id=1, hours_ahead=72)
        result = booking_service.create_booking(
            self.conn,
            student_id=1,
            slot_id=slot_id,
            raw_meeting_reason="  Discuss ISM4113 Systems Design capstone milestones.  ",
        )
        self.assertTrue(result.ok)
        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.data["booking_status"], "Booked")
        self.assertEqual(
            result.data["meeting_reason"],
            "Discuss ISM4113 Systems Design capstone milestones.",
        )

        # Slot is no longer returned in available slots
        open_slot_ids = {s["slot_id"] for s in booking_service.get_available_slots(self.conn)}
        self.assertNotIn(slot_id, open_slot_ids)

    def test_invalid_meeting_reason_rejected(self) -> None:
        slot_id = self._create_future_slot(advisor_id=1, hours_ahead=74)
        invalid_reasons = ["", "    ", "abc", "  hi  ", "x" * 251]

        for reason in invalid_reasons:
            res = booking_service.create_booking(
                self.conn, student_id=1, slot_id=slot_id, raw_meeting_reason=reason
            )
            self.assertFalse(res.ok, f"Expected failure for reason length {len(reason.strip())}")
            self.assertEqual(res.status_code, 400)

        # Verify slot remained unbooked
        slot = slot_repo.get_slot_by_id(self.conn, slot_id)
        self.assertIsNotNone(slot)
        self.assertEqual(slot["is_booked"], 0)

    def test_duplicate_booking_prevented(self) -> None:
        slot_id = self._create_future_slot(advisor_id=2, hours_ahead=76)
        first = booking_service.create_booking(
            self.conn, student_id=1, slot_id=slot_id, raw_meeting_reason="First student booking."
        )
        self.assertTrue(first.ok)

        second = booking_service.create_booking(
            self.conn, student_id=2, slot_id=slot_id, raw_meeting_reason="Second student booking."
        )
        self.assertFalse(second.ok)
        self.assertEqual(second.status_code, 409)

        # Direct database partial unique index check
        with self.assertRaises(sqlite3.IntegrityError):
            appointment_repo.insert_appointment(
                self.conn,
                student_id=3,
                slot_id=slot_id,
                meeting_reason="Direct SQL bypass attempt.",
                created_at_iso=to_iso(now_managua()),
            )

    def test_past_appointment_rejected(self) -> None:
        past_slot_id = self._create_past_slot(advisor_id=1, hours_ago=12)
        res = booking_service.create_booking(
            self.conn,
            student_id=1,
            slot_id=past_slot_id,
            raw_meeting_reason="Attempting to book a past slot.",
        )
        self.assertFalse(res.ok)
        self.assertEqual(res.status_code, 400)

        slot = slot_repo.get_slot_by_id(self.conn, past_slot_id)
        self.assertEqual(slot["is_booked"], 0)

    def test_unauthorized_cancellation_blocked(self) -> None:
        slot_id = self._create_future_slot(advisor_id=1, hours_ahead=80)
        booked = booking_service.create_booking(
            self.conn,
            student_id=1,
            slot_id=slot_id,
            raw_meeting_reason="Student 1 advising check-in.",
        )
        self.assertTrue(booked.ok)
        appt_id = booked.data["appointment_id"]

        # Student 2 attempts to cancel Student 1's appointment
        unauth = booking_service.cancel_appointment(self.conn, student_id=2, appointment_id=appt_id)
        self.assertFalse(unauth.ok)
        self.assertEqual(unauth.status_code, 403)

        still_booked = appointment_repo.get_appointment_detail(self.conn, appt_id)
        self.assertEqual(still_booked["booking_status"], "Booked")

    def test_successful_cancellation_and_past_cancellation_rejected(self) -> None:
        slot_id = self._create_future_slot(advisor_id=1, hours_ahead=84)
        booked = booking_service.create_booking(
            self.conn,
            student_id=1,
            slot_id=slot_id,
            raw_meeting_reason="Need help selecting electives.",
        )
        appt_id = booked.data["appointment_id"]

        canceled = booking_service.cancel_appointment(self.conn, student_id=1, appointment_id=appt_id)
        self.assertTrue(canceled.ok)
        self.assertEqual(canceled.data["booking_status"], "Canceled")

        # Past appointment cancellation must be rejected (BR-04)
        past_slot_id = self._create_past_slot(advisor_id=1, hours_ago=6)
        past_appt_id = appointment_repo.insert_appointment(
            self.conn,
            student_id=1,
            slot_id=past_slot_id,
            meeting_reason="Historical completed meeting.",
            created_at_iso=to_iso(now_managua() - timedelta(days=2)),
        )
        past_cancel = booking_service.cancel_appointment(
            self.conn, student_id=1, appointment_id=past_appt_id
        )
        self.assertFalse(past_cancel.ok)
        self.assertEqual(past_cancel.status_code, 400)

    def test_reopening_canceled_slot(self) -> None:
        slot_id = self._create_future_slot(advisor_id=3, hours_ahead=90)
        first = booking_service.create_booking(
            self.conn,
            student_id=1,
            slot_id=slot_id,
            raw_meeting_reason="Initial degree audit review.",
        )
        self.assertTrue(first.ok)

        cancel_res = booking_service.cancel_appointment(
            self.conn, student_id=1, appointment_id=first.data["appointment_id"]
        )
        self.assertTrue(cancel_res.ok)

        # Slot is open again and can be booked by another student
        open_slot_ids = {s["slot_id"] for s in booking_service.get_available_slots(self.conn)}
        self.assertIn(slot_id, open_slot_ids)

        rebooked = booking_service.create_booking(
            self.conn,
            student_id=2,
            slot_id=slot_id,
            raw_meeting_reason="Re-booking newly reopened slot.",
        )
        self.assertTrue(rebooked.ok)
        self.assertEqual(rebooked.data["booking_status"], "Booked")
        self.assertEqual(rebooked.data["student_id"], 2)

    def test_overlapping_advisor_slots_rejected(self) -> None:
        target_day = (now_managua() + timedelta(days=20)).date().isoformat()

        first = advisor_service.publish_slot(self.conn, advisor_id=1, date_str=target_day, time_str="10:00")
        self.assertTrue(first.ok)

        # Exact duplicate start time
        dup = advisor_service.publish_slot(self.conn, advisor_id=1, date_str=target_day, time_str="10:00")
        self.assertFalse(dup.ok)
        self.assertEqual(dup.status_code, 409)

        # Overlap within +15 minutes (10:15 - 10:45 overlaps 10:00 - 10:30)
        overlap_after = advisor_service.publish_slot(
            self.conn, advisor_id=1, date_str=target_day, time_str="10:15"
        )
        self.assertFalse(overlap_after.ok)
        self.assertEqual(overlap_after.status_code, 409)

        # Overlap starting 15 minutes earlier (09:45 - 10:15 overlaps 10:00 - 10:30)
        overlap_before = advisor_service.publish_slot(
            self.conn, advisor_id=1, date_str=target_day, time_str="09:45"
        )
        self.assertFalse(overlap_before.ok)
        self.assertEqual(overlap_before.status_code, 409)

        # Adjacent +30 minute slot (10:30 - 11:00) is valid
        adjacent = advisor_service.publish_slot(
            self.conn, advisor_id=1, date_str=target_day, time_str="10:30"
        )
        self.assertTrue(adjacent.ok)

        # Same time for a different advisor is valid
        other_advisor = advisor_service.publish_slot(
            self.conn, advisor_id=2, date_str=target_day, time_str="10:00"
        )
        self.assertTrue(other_advisor.ok)

    def test_database_persistence_across_app_restart(self) -> None:
        slot_id = self._create_future_slot(advisor_id=2, hours_ahead=96)
        unique_reason = "Persistent booking across app restart verification."
        booked = booking_service.create_booking(
            self.conn,
            student_id=1,
            slot_id=slot_id,
            raw_meeting_reason=unique_reason,
        )
        self.assertTrue(booked.ok)
        appt_id = booked.data["appointment_id"]
        self.conn.close()

        # Simulate restarting the Flask app on the existing SQLite database file
        restarted_app = create_app(
            {
                "DATABASE_PATH": self.db_path,
                "TESTING": True,
                "SECRET_KEY": "test-restart-secret-key",
            }
        )
        with restarted_app.app_context():
            verify_conn = create_connection(self.db_path)
            try:
                persisted = appointment_repo.get_appointment_detail(verify_conn, appt_id)
                self.assertIsNotNone(persisted)
                self.assertEqual(persisted["meeting_reason"], unique_reason)
                self.assertEqual(persisted["booking_status"], "Booked")
            finally:
                verify_conn.close()

        # Re-open self.conn for tearDown cleanliness
        self.conn = create_connection(self.db_path)


if __name__ == "__main__":
    unittest.main()
