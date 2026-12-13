"""Student portal routes and JSON endpoints."""

from __future__ import annotations

from flask import Blueprint, abort, flash, g, jsonify, redirect, render_template, request, url_for

from advisio.config import REASON_MAX_LENGTH, REASON_MIN_LENGTH
from advisio.data import advisor_repo
from advisio.data.db import get_db
from advisio.routes.security import role_required
from advisio.services import auth_service, booking_service, dashboard_service

student_bp = Blueprint("student", __name__, url_prefix="/student")


@student_bp.route("/dashboard")
@role_required(auth_service.ROLE_STUDENT)
def dashboard():
    """Student home dashboard with real KPIs, next appointment, and calendar."""
    conn = get_db()
    data = dashboard_service.get_student_dashboard_data(
        conn, student_id=int(g.current_user["user_id"])
    )
    return render_template("student/dashboard.html", dashboard=data)


@student_bp.route("/book", methods=["GET", "POST"])
@role_required(auth_service.ROLE_STUDENT)
def book():
    """UC-01: Interactive Book Appointment workflow."""
    conn = get_db()
    advisors = advisor_repo.list_all_advisors(conn)
    available_slots = booking_service.get_available_slots(conn)

    form_state = {
        "advisor_id": request.form.get("advisor_id") or request.args.get("advisor_id") or "",
        "date": request.form.get("date") or request.args.get("date") or "",
        "slot_id": request.form.get("slot_id") or request.args.get("slot_id") or "",
        "meeting_reason": request.form.get("meeting_reason") or "",
    }

    if request.method == "POST":
        raw_slot_id = request.form.get("slot_id", "").strip()
        try:
            slot_id = int(raw_slot_id) if raw_slot_id else None
        except ValueError:
            slot_id = None

        result = booking_service.create_booking(
            conn=conn,
            student_id=int(g.current_user["user_id"]),
            slot_id=slot_id,
            raw_meeting_reason=form_state["meeting_reason"],
        )
        if result.ok and result.data is not None:
            flash("Appointment booked successfully.", "success")
            return redirect(
                url_for("student.confirmation", appointment_id=result.data["appointment_id"])
            )

        flash(result.error or "Could not complete booking.", "error")
        # Refresh open slots after failure (e.g., if slot was just booked by someone else)
        available_slots = booking_service.get_available_slots(conn)
        return (
            render_template(
                "student/book.html",
                advisors=advisors,
                available_slots=available_slots,
                form_state=form_state,
                reason_min=REASON_MIN_LENGTH,
                reason_max=REASON_MAX_LENGTH,
            ),
            result.status_code,
        )

    return render_template(
        "student/book.html",
        advisors=advisors,
        available_slots=available_slots,
        form_state=form_state,
        reason_min=REASON_MIN_LENGTH,
        reason_max=REASON_MAX_LENGTH,
    )


@student_bp.route("/confirmation/<int:appointment_id>")
@role_required(auth_service.ROLE_STUDENT)
def confirmation(appointment_id: int):
    """Display booking confirmation owned by the logged-in student."""
    conn = get_db()
    result = booking_service.get_student_confirmation(
        conn,
        student_id=int(g.current_user["user_id"]),
        appointment_id=appointment_id,
    )
    if not result.ok:
        abort(result.status_code, description=result.error)
    return render_template("student/confirmation.html", appointment=result.data)


@student_bp.route("/appointments")
@role_required(auth_service.ROLE_STUDENT)
def appointments():
    """Display upcoming appointments and appointment history."""
    conn = get_db()
    overview = booking_service.get_student_appointments_overview(
        conn, student_id=int(g.current_user["user_id"])
    )
    return render_template(
        "student/appointments.html",
        upcoming=overview["upcoming"],
        history=overview["history"],
    )


@student_bp.route("/appointments/<int:appointment_id>/cancel", methods=["POST"])
@role_required(auth_service.ROLE_STUDENT)
def cancel(appointment_id: int):
    """Cancel an eligible appointment owned by the logged-in student."""
    conn = get_db()
    result = booking_service.cancel_appointment(
        conn=conn,
        student_id=int(g.current_user["user_id"]),
        appointment_id=appointment_id,
    )
    if result.ok:
        flash("Appointment canceled. The 30-minute slot has been reopened for booking.", "success")
        return redirect(url_for("student.appointments"))

    if result.status_code == 403:
        abort(403, description=result.error)
    if result.status_code == 404:
        abort(404, description=result.error)

    flash(result.error or "Unable to cancel appointment.", "error")
    return redirect(url_for("student.appointments"))


@student_bp.route("/api/slots")
@role_required(auth_service.ROLE_STUDENT)
def api_slots():
    """Return available future slots as JSON filtered by optional advisor_id and date."""
    conn = get_db()
    raw_advisor = request.args.get("advisor_id", "").strip()
    date_prefix = request.args.get("date", "").strip() or None
    advisor_id: int | None = None
    if raw_advisor:
        try:
            advisor_id = int(raw_advisor)
        except ValueError:
            return jsonify({"error": "Invalid advisor filter."}), 400

    slots = booking_service.get_available_slots(
        conn, advisor_id=advisor_id, date_prefix=date_prefix
    )
    return jsonify({"slots": slots})
