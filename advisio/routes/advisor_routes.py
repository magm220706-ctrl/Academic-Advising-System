"""Academic advisor portal routes and JSON endpoints."""

from __future__ import annotations

from flask import Blueprint, flash, g, jsonify, redirect, render_template, request, url_for

from advisio.data.db import get_db
from advisio.routes.security import role_required
from advisio.services import advisor_service, auth_service, dashboard_service
from advisio.utils.time_utils import now_managua

advisor_bp = Blueprint("advisor", __name__, url_prefix="/advisor")


@advisor_bp.route("/dashboard")
@role_required(auth_service.ROLE_ADVISOR)
def dashboard():
    """Advisor home dashboard with KPIs, today's schedule, and calendar."""
    conn = get_db()
    data = dashboard_service.get_advisor_dashboard_data(
        conn, advisor_id=int(g.current_user["user_id"])
    )
    return render_template("advisor/dashboard.html", dashboard=data)


@advisor_bp.route("/availability", methods=["GET", "POST"])
@role_required(auth_service.ROLE_ADVISOR)
def availability():
    """Manage Availability: publish 30-minute slots with overlap prevention."""
    conn = get_db()
    advisor_id = int(g.current_user["user_id"])
    today_iso = now_managua().date().isoformat()
    selected_date = (request.form.get("slot_date") or request.args.get("date") or today_iso).strip()
    selected_time = (request.form.get("start_time") or "").strip()

    if request.method == "POST":
        result = advisor_service.publish_slot(
            conn=conn,
            advisor_id=advisor_id,
            date_str=selected_date,
            time_str=selected_time,
        )
        if result.ok and result.data is not None:
            flash(
                f"Published 30-minute slot on {result.data['date_display']} "
                f"({result.data['start_time_display']} – {result.data['end_time_display']}).",
                "success",
            )
            return redirect(url_for("advisor.availability", date=selected_date))

        flash(result.error or "Could not publish appointment slot.", "error")
        published_slots = advisor_service.list_advisor_published_slots(conn, advisor_id=advisor_id)
        return (
            render_template(
                "advisor/availability.html",
                published_slots=published_slots,
                time_presets=advisor_service.build_time_presets(),
                selected_date=selected_date,
                selected_time=selected_time,
                today_iso=today_iso,
            ),
            result.status_code,
        )

    published_slots = advisor_service.list_advisor_published_slots(conn, advisor_id=advisor_id)
    return render_template(
        "advisor/availability.html",
        published_slots=published_slots,
        time_presets=advisor_service.build_time_presets(),
        selected_date=selected_date,
        selected_time=selected_time,
        today_iso=today_iso,
    )


@advisor_bp.route("/appointments")
@role_required(auth_service.ROLE_ADVISOR)
def appointments():
    """Chronological upcoming appointments with date and status filters (default: All)."""
    conn = get_db()
    advisor_id = int(g.current_user["user_id"])
    date_filter = request.args.get("date", "").strip()
    status_filter = request.args.get("status", "All").strip()
    if status_filter not in ("All", "Booked", "Canceled"):
        status_filter = "All"

    items = advisor_service.list_advisor_upcoming_appointments(
        conn=conn,
        advisor_id=advisor_id,
        date_filter=date_filter or None,
        status_filter=status_filter,
    )
    return render_template(
        "advisor/appointments.html",
        appointments=items,
        date_filter=date_filter,
        status_filter=status_filter,
    )


@advisor_bp.route("/api/slots")
@role_required(auth_service.ROLE_ADVISOR)
def api_slots():
    """Return future published slots for the logged-in advisor, optionally filtered by date."""
    conn = get_db()
    advisor_id = int(g.current_user["user_id"])
    date_filter = request.args.get("date", "").strip()
    slots = advisor_service.list_advisor_published_slots(conn, advisor_id=advisor_id)
    if date_filter:
        slots = [s for s in slots if s["date_iso"] == date_filter]
    return jsonify({"slots": slots})
