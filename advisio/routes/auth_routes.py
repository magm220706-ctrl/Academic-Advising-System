"""Authentication and portal entry routes."""

from __future__ import annotations

from flask import Blueprint, flash, g, redirect, render_template, request, session, url_for

from advisio.data.db import get_db
from advisio.routes.security import get_csrf_token
from advisio.services import auth_service

auth_bp = Blueprint("auth", __name__)


def _redirect_for_role(role: str):
    if role == auth_service.ROLE_STUDENT:
        return redirect(url_for("student.dashboard"))
    return redirect(url_for("advisor.dashboard"))


@auth_bp.route("/")
def index():
    """Redirect authenticated users to their portal, otherwise show login."""
    if g.current_user is not None:
        return _redirect_for_role(g.current_user["role"])
    return redirect(url_for("auth.login"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    """Render demonstration login screen and establish server-side session."""
    if request.method == "GET" and g.current_user is not None:
        return _redirect_for_role(g.current_user["role"])

    conn = get_db()
    demo_accounts = auth_service.list_demo_accounts(conn)
    selected_role = (request.form.get("role") or request.args.get("role") or auth_service.ROLE_STUDENT).upper()
    if selected_role not in (auth_service.ROLE_STUDENT, auth_service.ROLE_ADVISOR):
        selected_role = auth_service.ROLE_STUDENT
    submitted_email = (request.form.get("email") or "").strip()

    if request.method == "POST":
        user, error = auth_service.authenticate_demo_user(conn, selected_role, submitted_email)
        if error or user is None:
            flash(error or "Unable to sign in with the selected account.", "error")
            return (
                render_template(
                    "auth/login.html",
                    demo_accounts=demo_accounts,
                    selected_role=selected_role,
                    submitted_email=submitted_email,
                ),
                400,
            )

        # Store only minimal opaque identity attributes in the signed cookie.
        csrf_token = get_csrf_token()
        session.clear()
        session["user_id"] = int(user["user_id"])
        session["role"] = user["role"]
        session["csrf_token"] = csrf_token

        flash(f"Welcome back, {user['full_name']}.", "success")
        return _redirect_for_role(user["role"])

    return render_template(
        "auth/login.html",
        demo_accounts=demo_accounts,
        selected_role=selected_role,
        submitted_email=submitted_email,
    )


@auth_bp.route("/logout", methods=["POST"])
def logout():
    """Clear the server-side session and return to the login screen."""
    session.clear()
    flash("You have been signed out of Advisio.", "success")
    return redirect(url_for("auth.login"))
