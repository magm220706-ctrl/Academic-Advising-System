# Advisio — Academic Advising Appointment Management System

**Advisio** is a centralized academic advising appointment web application built for **ISM4113 Systems Design at Keiser University**. It replaces ad-hoc email scheduling with real-time 30-minute slot availability, atomic booking protection, and automatic reopening of canceled slots in the **America/Managua (UTC-6)** time zone.

---

## Technology Stack

- **Backend**: Python 3.13, Flask 3.1.3, Jinja2 3.1.6, `zoneinfo.ZoneInfo("America/Managua")` (`tzdata`)
- **Database**: SQLite 3 (parameterized queries, foreign key constraints, `BEGIN IMMEDIATE` transactions, partial unique index)
- **Frontend**: HTML5, CSS3 (Apple Liquid Glass design system with light/dark modes and solid fallbacks), Vanilla JavaScript, Inter typography, local Lucide outline SVG icons
- **Architecture**: Three-layer separation across Presentation (`app.py`, `advisio/routes/`, `templates/`, `static/`), Business Logic (`advisio/services/`, `advisio/utils/`), and Data Access (`advisio/data/`)

---

## Prerequisites (Windows)

- **Python 3.13** installed and available
- Existing `.venv` virtual environment in the project root
- Modern desktop or mobile web browser (Chrome, Edge, Firefox, or Safari)

---

## Installation Instructions (Windows PowerShell)

1. Open PowerShell in the project root (`Academic-Advising-System`).
2. Activate the existing virtual environment:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
3. Verify or install pinned dependencies inside `.venv`:
   ```powershell
   pip install -r requirements.txt
   ```

---

## Database Initialization & Sample Data

On first startup, `python app.py` automatically creates `instance/advisio.db` from `advisio/data/schema.sql` and seeds fictional sample data **only if the database has no users yet**. Restarting the application preserves all user-created slots, bookings, and cancellations.

To initialize or explicitly reset the demonstration database from the command line:

```powershell
# Initialize database if empty (safe: preserves existing user data)
python -m advisio.data.seed

# Explicitly reset and re-seed fresh relative-date sample data
python -m advisio.data.seed --reset
```

The sample dataset creates:
- **5 fictional students** (`@example.com`)
- **3 fictional academic advisors** (`@example.com`)
- **36+ future 30-minute slots** relative to the current `America/Managua` date
- **Active future bookings**, **canceled future appointments** (with reopened slots), and **historical appointments**

---

## Demonstration Login Accounts

Sign in at `/login` by choosing **Student** or **Academic Advisor** and selecting an account:

### Students
- `elena.vega@example.com` (Elena Vega)
- `mateo.solis@example.com` (Mateo Solis)
- `camila.rojas@example.com` (Camila Rojas)
- `lucas.paredes@example.com` (Lucas Paredes)
- `valeria.castro@example.com` (Valeria Castro)

### Academic Advisors
- `clara.mendez@example.com` (Clara Mendez)
- `david.chen@example.com` (David Chen)
- `sofia.navarro@example.com` (Sofia Navarro)

---

## Running the Application

With `.venv` activated:

```powershell
python app.py
```

Then open **http://127.0.0.1:5000** in your browser.

---

## Reproducing UC-01: Book Appointment

1. Navigate to **http://127.0.0.1:5000/login**, keep the **Student** role active, select `elena.vega@example.com`, and click **Continue to Portal**.
2. From the Student Dashboard, click **Book Appointment** in the sidebar (or **Book** on the quick-action card).
3. Filter optionally by **Academic Advisor** and **Available Date**, then click an available **30-minute time slot** pill.
4. Enter a **Meeting Reason** between 5 and 250 trimmed characters (for example: `Review Spring 2027 course plan and capstone prerequisites.`).
5. Inspect the live **Appointment Review** summary card and click **Confirm Booking**.
6. Verify the **Booking Confirmation** screen displays the advisor name, date, 30-minute start/end time, and `Booked` status.
7. Navigate to **My Appointments** to view the new session or test the **Cancel** confirmation modal, which reopens the slot for booking.

---

## Running Automated Tests

All tests use Python's standard `unittest` framework and execute against isolated temporary SQLite databases (without modifying `instance/advisio.db`):

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

---

## Requirement Coverage Matrix (27 Identifiers)

| ID | Description | Implementation |
|---|---|---|
| **BR-01** | Each slot can have only one active booking | Partial unique index `idx_unique_active_booking_per_slot` + `BEGIN IMMEDIATE` in `booking_service.create_booking` |
| **BR-02** | Students can only book future appointments | `is_future_iso()` check in `booking_service.create_booking` + `list_available_future_slots` query |
| **BR-03** | Students can only cancel their own appointments | Ownership check `appt["student_id"] == student_id` in `booking_service.cancel_appointment` (HTTP `403` on mismatch) |
| **BR-04** | Appointments can only be canceled before start time | `is_future_iso()` check in `booking_service.cancel_appointment` |
| **BR-05** | Valid cancellation reopens the corresponding slot | Updates `booking_status = 'Canceled'`; partial unique index frees `slot_id` immediately |
| **BR-06** | Each appointment lasts exactly 30 minutes | `SLOT_DURATION_MINUTES = 30`; end times computed dynamically via `time_utils.compute_end_datetime` |
| **BR-07** | Meeting reason must be 5–250 trimmed characters | `booking_service.validate_meeting_reason` + SQLite `CHECK (length(trim(meeting_reason)) BETWEEN 5 AND 250)` |
| **BR-08** | Advisor cannot publish overlapping slots | Interval overlap check inside `BEGIN IMMEDIATE` in `advisor_service.publish_slot` |
| **FR-01** | Advisors can publish 30-minute appointment slots | `POST /advisor/availability` -> `advisor_service.publish_slot` |
| **FR-02** | Display available future appointment slots | `slot_repo.list_available_future_slots` + `/student/book` & `/student/api/slots` |
| **FR-03** | Allow students to select a slot and enter a reason | Interactive `/student/book` workflow (`booking.js`) |
| **FR-04** | Validate the meeting reason length | Server-side check in `validate_meeting_reason` + live client counter |
| **FR-05** | Verify availability and future date before saving | Transactional validation in `booking_service.create_booking` |
| **FR-06** | Save valid appointments with `Booked` status | `appointment_repo.insert_appointment` sets `booking_status = 'Booked'` |
| **FR-07** | Display booking confirmation | `GET /student/confirmation/<appointment_id>` (`templates/student/confirmation.html`) |
| **FR-08** | Allow students to view their own appointments | `GET /student/appointments` (`booking_service.get_student_appointments_overview`) |
| **FR-09** | Allow eligible appointment cancellations | `POST /student/appointments/<id>/cancel` + confirmation modal |
| **FR-10** | Update canceled appointments and reopen slots | `appointment_repo.mark_appointment_canceled` + derived availability query |
| **FR-11** | Display advisor's upcoming appointments chronologically | `GET /advisor/appointments` ordered by `s.start_datetime ASC` with date & status filters (`All` default) |
| **FR-12** | Reject invalid requests without modifying records | Early return / `ROLLBACK` on validation failure or `IntegrityError` |
| **FR-13** | Reject overlapping slots for the same advisor | Overlap rejection in `advisor_service.publish_slot` returning HTTP `409` |
| **NFR-01** | Every input has a visible descriptive label | Explicit `<label for="...">` elements on all inputs across all templates |
| **NFR-02** | Booking results appear within 3 seconds locally | Indexed SQLite queries + `SQLITE_TIMEOUT_SECONDS = 2.5`; measured in `test_routes.py` |
| **NFR-03** | Students cannot access/modify another student's records | `@role_required`, session-derived `user_id`, and `403` ownership checks on confirmation & cancel routes |
| **NFR-04** | Appointment records persist after app restart | File-backed `instance/advisio.db` with non-destructive startup initialization |
| **NFR-05** | Prevent simultaneous duplicate active bookings | `BEGIN IMMEDIATE` write lock + SQLite partial unique index |
| **NFR-06** | Error messages identify problem and correction | Descriptive, actionable validation messages in `auth_service`, `booking_service`, and `advisor_service` |

---

## Known Limitations

- **Demonstration Authentication**: Login uses fictional `@example.com` demonstration profiles without passwords so the strict four-entity database schema (`STUDENT`, `ADVISOR`, `APPOINTMENT_SLOT`, `APPOINTMENT`) remains unmodified. This is suitable only for local academic demonstration and must not be deployed to production without adding password hashing (e.g., Argon2/bcrypt) or institutional SSO.
- **Excluded Scope**: External calendar synchronization, email/SMS notifications, confidential advising notes, multiple advising offices, variable appointment durations, external credentialed APIs, and payment processing are intentionally omitted per project scope.

---

## AI Disclosure

*(To be completed by the student after personally reviewing, running, and testing the codebase.)*

- **Tools Used**: _[Specify AI tools used]_
- **Scope of AI Assistance**: _[Describe what was generated vs. manually reviewed/edited]_
- **Verification Performed**: _[Document tests and manual walkthroughs you personally verified]_
