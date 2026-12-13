"""Application configuration for Advisio."""

from __future__ import annotations

import os
import secrets
from pathlib import Path
from zoneinfo import ZoneInfo

BASE_DIR = Path(__file__).resolve().parent.parent
INSTANCE_DIR = BASE_DIR / "instance"

APP_TIMEZONE_NAME = "America/Managua"
APP_TIMEZONE = ZoneInfo(APP_TIMEZONE_NAME)

SLOT_DURATION_MINUTES = 30
REASON_MIN_LENGTH = 5
REASON_MAX_LENGTH = 250

SQLITE_TIMEOUT_SECONDS = 2.5
SQLITE_BUSY_TIMEOUT_MS = 2000


def get_or_create_secret_key(instance_path: Path) -> str:
    """Return an env secret key or persist a locally generated key in instance/."""
    env_key = os.environ.get("ADVISIO_SECRET_KEY")
    if env_key:
        return env_key

    instance_path.mkdir(parents=True, exist_ok=True)
    key_file = instance_path / ".secret_key"
    if key_file.exists():
        stored = key_file.read_text(encoding="utf-8").strip()
        if stored:
            return stored

    generated = secrets.token_hex(32)
    key_file.write_text(generated, encoding="utf-8")
    return generated


class Config:
    """Default Flask configuration for Advisio."""

    DATABASE_PATH = str(INSTANCE_DIR / "advisio.db")
    TIMEZONE_NAME = APP_TIMEZONE_NAME
    TIMEZONE = APP_TIMEZONE
    SLOT_DURATION_MINUTES = SLOT_DURATION_MINUTES
    REASON_MIN_LENGTH = REASON_MIN_LENGTH
    REASON_MAX_LENGTH = REASON_MAX_LENGTH
    SQLITE_TIMEOUT_SECONDS = SQLITE_TIMEOUT_SECONDS
    SQLITE_BUSY_TIMEOUT_MS = SQLITE_BUSY_TIMEOUT_MS
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_NAME = "advisio_session"
    TESTING = False
