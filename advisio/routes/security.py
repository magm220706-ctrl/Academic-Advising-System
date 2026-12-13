"""Request security helpers: CSRF protection and role-based access control."""

from __future__ import annotations

import secrets
from functools import wraps
from typing import Any, Callable

from flask import abort, flash, g, redirect, request, session, url_for


def get_csrf_token() -> str:
    """Return or initialize a per-session CSRF token."""
    token = session.get("csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["csrf_token"] = token
    return token


def validate_csrf() -> None:
    """Verify the submitted CSRF token for state-changing requests."""
    if request.method in ("POST", "PUT", "PATCH", "DELETE"):
        expected = session.get("csrf_token")
        submitted = request.form.get("csrf_token") or request.headers.get("X-CSRF-Token")
        if not expected or not submitted or not secrets.compare_digest(expected, submitted):
            abort(403, description="Invalid or missing security token. Please reload the page and try again.")


def login_required(view: Callable[..., Any]) -> Callable[..., Any]:
    """Require an authenticated demonstration user."""

    @wraps(view)
    def wrapped(*args: Any, **kwargs: Any) -> Any:
        if g.current_user is None:
            if request.path.startswith("/api/"):
                abort(401, description="Authentication required.")
            flash("Please sign in to access Advisio.", "error")
            return redirect(url_for("auth.login"))
        return view(*args, **kwargs)

    return wrapped


def role_required(required_role: str) -> Callable[[Callable[..., Any]], Callable[..., Any]]:
    """Require both authentication and an exact role match (NFR-03)."""

    def decorator(view: Callable[..., Any]) -> Callable[..., Any]:
        @wraps(view)
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            if g.current_user is None:
                if request.path.startswith("/api/"):
                    abort(401, description="Authentication required.")
                flash("Please sign in to access this page.", "error")
                return redirect(url_for("auth.login"))
            if g.current_user["role"] != required_role:
                abort(403, description="You do not have permission to access this portal.")
            return view(*args, **kwargs)

        return wrapped

    return decorator
