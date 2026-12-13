"""HTTP route, authorization, UC-01, and performance tests for Advisio."""

from __future__ import annotations

import os
import re
import tempfile
import time
import unittest
from datetime import timedelta

from advisio.data import slot_repo
from advisio.data.db import create_connection
from advisio.services import booking_service
from advisio.utils.time_utils import now_managua, to_iso
from app import create_app


class RouteWorkflowTestCase(unittest.TestCase):
    """Verify Student and Advisor HTTP workflows, NFR-02 timing, and NFR-03 access control."""

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp_dir.name, "test_routes.db")
        self.app = create_app(
            {
                "DATABASE_PATH": self.db_path,
                "TESTING": True,
                "SECRET_KEY": "test-routes-secret-key",
            }
        )
        self.client = self.app.test_client()

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def _extract_csrf(self, html: str) -> str:
        match = re.search(r'name="csrf_token"\s+value="([^"]+)"', html)
        self.assertIsNotNone(match, "Expected CSRF token hidden input in HTML form")
        return match.group(1)

    def _login_as(self, role: str, email: str) -> str:
        login_page = self.client.get("/login")
        self.assertEqual(login_page.status_code, 200)
        token = self._extract_csrf(login_page.get_data(as_text=True))
        resp = self.client.post(
            "/login",
            data={"csrf_token": token, "role": role, "email": email},
            follow_redirects=True,
        )
        self.assertEqual(resp.status_code, 200)
        return token

    def test_uc01_booking_and_measured_response_time(self) -> None:
        self._login_as("STUDENT", "elena.vega@example.com")

        book_page = self.client.get("/student/book")
        self.assertEqual(book_page.status_code, 200)
        csrf_token = self._extract_csrf(book_page.get_data(as_text=True))

        conn = create_connection(self.db_path)
        try:
            open_slots = booking_service.get_available_slots(conn)
            self.assertGreater(len(open_slots), 0)
            target_slot_id = open_slots[0]["slot_id"]
        finally:
            conn.close()

        start_time = time.perf_counter()
        response = self.client.post(
            "/student/book",
            data={
                "csrf_token": csrf_token,
                "slot_id": str(target_slot_id),
                "meeting_reason": "Review degree audit and Spring semester registration.",
            },
            follow_redirects=True,
        )
        elapsed_seconds = time.perf_counter() - start_time

        self.assertEqual(response.status_code, 200)
        body = response.get_data(as_text=True)
        self.assertIn("Your appointment is confirmed", body)
        self.assertLess(elapsed_seconds, 3.0)
        print(f"[PERF] UC-01 HTTP booking + confirmation response time: {elapsed_seconds:.4f}s")

    def test_role_isolation_and_cross_student_cancellation_forbidden(self) -> None:
        # Student 1 books a slot
        self._login_as("STUDENT", "elena.vega@example.com")
        book_page = self.client.get("/student/book")
        csrf_s1 = self._extract_csrf(book_page.get_data(as_text=True))

        conn = create_connection(self.db_path)
        try:
            future_dt = (now_managua() + timedelta(days=5)).replace(
                hour=11, minute=0, second=0, microsecond=0
            )
            slot_id = slot_repo.insert_slot(conn, advisor_id=1, start_datetime_iso=to_iso(future_dt))
            created = booking_service.create_booking(
                conn,
                student_id=1,
                slot_id=slot_id,
                raw_meeting_reason="Student 1 private advising session.",
            )
            appt_id = created.data["appointment_id"]
        finally:
            conn.close()

        # Student 1 cannot open Advisor routes
        advisor_attempt = self.client.get("/advisor/dashboard")
        self.assertEqual(advisor_attempt.status_code, 403)

        # Log out Student 1 and log in as Student 2
        self.client.post("/logout", data={"csrf_token": csrf_s1}, follow_redirects=True)
        self._login_as("STUDENT", "mateo.solis@example.com")
        appts_page = self.client.get("/student/appointments")
        csrf_s2 = self._extract_csrf(appts_page.get_data(as_text=True))

        # Student 2 tries direct HTTP POST cancellation on Student 1's appointment (NFR-03)
        cancel_attempt = self.client.post(
            f"/student/appointments/{appt_id}/cancel",
            data={"csrf_token": csrf_s2},
        )
        self.assertEqual(cancel_attempt.status_code, 403)

        # Student 2 tries viewing Student 1's confirmation page
        conf_attempt = self.client.get(f"/student/confirmation/{appt_id}")
        self.assertEqual(conf_attempt.status_code, 403)

    def test_advisor_workflow_and_default_all_filter(self) -> None:
        self._login_as("ADVISOR", "clara.mendez@example.com")

        # Advisor cannot access student portal
        student_attempt = self.client.get("/student/dashboard")
        self.assertEqual(student_attempt.status_code, 403)

        # Advisor publishes a new future slot
        avail_page = self.client.get("/advisor/availability")
        self.assertEqual(avail_page.status_code, 200)
        csrf_adv = self._extract_csrf(avail_page.get_data(as_text=True))

        target_date = (now_managua() + timedelta(days=15)).date().isoformat()
        pub_resp = self.client.post(
            "/advisor/availability",
            data={"csrf_token": csrf_adv, "slot_date": target_date, "start_time": "13:30"},
            follow_redirects=True,
        )
        self.assertEqual(pub_resp.status_code, 200)
        self.assertIn("1:30 PM", pub_resp.get_data(as_text=True))

        # Advisor upcoming appointments defaults to 'All' status (includes Booked & Canceled)
        appts_resp = self.client.get("/advisor/appointments")
        self.assertEqual(appts_resp.status_code, 200)
        html = appts_resp.get_data(as_text=True)
        self.assertIn('<option value="All" selected>', html)
        self.assertIn("Booked", html)
        self.assertIn("Canceled", html)


if __name__ == "__main__":
    unittest.main()
