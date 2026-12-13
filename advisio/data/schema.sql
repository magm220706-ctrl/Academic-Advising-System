-- Advisio SQLite Schema
-- Preserves the four core domain entities and enforces integrity constraints.

CREATE TABLE IF NOT EXISTS STUDENT (
    student_id INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name TEXT NOT NULL,
    last_name  TEXT NOT NULL,
    email      TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS ADVISOR (
    advisor_id INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name TEXT NOT NULL,
    last_name  TEXT NOT NULL,
    email      TEXT NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS APPOINTMENT_SLOT (
    slot_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    advisor_id     INTEGER NOT NULL,
    start_datetime TEXT NOT NULL,
    FOREIGN KEY (advisor_id) REFERENCES ADVISOR (advisor_id) ON DELETE RESTRICT,
    UNIQUE (advisor_id, start_datetime)
);

CREATE TABLE IF NOT EXISTS APPOINTMENT (
    appointment_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id     INTEGER NOT NULL,
    slot_id        INTEGER NOT NULL,
    meeting_reason TEXT NOT NULL CHECK (length(trim(meeting_reason)) BETWEEN 5 AND 250),
    booking_status TEXT NOT NULL DEFAULT 'Booked' CHECK (booking_status IN ('Booked', 'Canceled')),
    created_at     TEXT NOT NULL,
    FOREIGN KEY (student_id) REFERENCES STUDENT (student_id) ON DELETE RESTRICT,
    FOREIGN KEY (slot_id) REFERENCES APPOINTMENT_SLOT (slot_id) ON DELETE RESTRICT
);

-- BR-01 & NFR-05: Guarantee at most one active ('Booked') appointment per slot
-- while preserving historical and canceled appointment records (BR-05).
CREATE UNIQUE INDEX IF NOT EXISTS idx_unique_active_booking_per_slot
ON APPOINTMENT (slot_id)
WHERE booking_status = 'Booked';

CREATE INDEX IF NOT EXISTS idx_slot_start_datetime
ON APPOINTMENT_SLOT (start_datetime);

CREATE INDEX IF NOT EXISTS idx_appointment_student
ON APPOINTMENT (student_id, booking_status);
