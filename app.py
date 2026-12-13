"""Flask application factory and local runner for Advisio."""

from __future__ import annotations

from typing import Any

from flask import Flask, g, render_template, session

from advisio.config import Config, INSTANCE_DIR, get_or_create_secret_key
from advisio.data.db import close_db, get_db
from advisio.data.seed import seed_demo_data
from advisio.routes.advisor_routes import advisor_bp
from advisio.routes.auth_routes import auth_bp
from advisio.routes.security import get_csrf_token, validate_csrf
from advisio.routes.student_routes import student_bp
from advisio.services import auth_service
from advisio.utils.time_utils import now_managua


def create_app(test_config: dict[str, Any] | None = None) -> Flask:
    """Create and configure the Advisio Flask application."""
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    if not app.config.get("SECRET_KEY"):
        app.config["SECRET_KEY"] = get_or_create_secret_key(INSTANCE_DIR)

    # Ensure database schema exists and demo data is seeded only if empty.
    # Existing user-created appointments are never overwritten on restart.
    if not app.config.get("SKIP_STARTUP_SEED", False):
        seed_demo_data(app.config["DATABASE_PATH"], reset=False)

    app.teardown_appcontext(close_db)

    @app.before_request
    def load_request_context() -> None:
        conn = get_db()
        user_id = session.get("user_id")
        role = session.get("role")
        g.current_user = auth_service.load_session_user(conn, user_id, role)
        if g.current_user is None and ("user_id" in session or "role" in session):
            session.pop("user_id", None)
            session.pop("role", None)
        validate_csrf()

    @app.context_processor
    def inject_template_globals() -> dict[str, Any]:
        return {
            "current_user": getattr(g, "current_user", None),
            "csrf_token": get_csrf_token(),
            "timezone_name": app.config["TIMEZONE_NAME"],
            "current_year": now_managua().year,
        }

    app.register_blueprint(auth_bp)
    app.register_blueprint(student_bp)
    app.register_blueprint(advisor_bp)

    @app.errorhandler(403)
    def handle_forbidden(error: Any):
        return (
            render_template(
                "errors/error.html",
                code=403,
                title="Access Restricted",
                message=getattr(
                    error,
                    "description",
                    "You do not have permission to view or modify this resource.",
                ),
            ),
            403,
        )

    @app.errorhandler(404)
    def handle_not_found(error: Any):
        return (
            render_template(
                "errors/error.html",
                code=404,
                title="Page Not Found",
                message=getattr(
                    error,
                    "description",
                    "The page or appointment record you requested could not be found.",
                ),
            ),
            404,
        )

    @app.errorhandler(500)
    def handle_server_error(_error: Any):
        return (
            render_template(
                "errors/error.html",
                code=500,
                title="Unexpected Application Error",
                message="Something went wrong while processing your request. Please try again.",
            ),
            500,
        )

    return app


if __name__ == "__main__":
    application = create_app()
    application.run(host="127.0.0.1", port=5000, debug=False)
