"""SQLite connection, schema initialization, and transaction helpers."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from flask import current_app, g

from advisio.config import SQLITE_BUSY_TIMEOUT_MS, SQLITE_TIMEOUT_SECONDS

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def create_connection(
    db_path: str,
    timeout: float = SQLITE_TIMEOUT_SECONDS,
    busy_timeout_ms: int = SQLITE_BUSY_TIMEOUT_MS,
) -> sqlite3.Connection:
    """Open a SQLite connection with foreign keys and busy timeout enabled."""
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(
        db_path,
        timeout=timeout,
        isolation_level=None,  # Explicit transaction control (BEGIN IMMEDIATE / COMMIT)
    )
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute(f"PRAGMA busy_timeout = {int(busy_timeout_ms)};")
    return conn


def get_db() -> sqlite3.Connection:
    """Return the request-scoped SQLite connection."""
    if "db_conn" not in g:
        g.db_conn = create_connection(
            current_app.config["DATABASE_PATH"],
            timeout=current_app.config.get("SQLITE_TIMEOUT_SECONDS", SQLITE_TIMEOUT_SECONDS),
            busy_timeout_ms=current_app.config.get(
                "SQLITE_BUSY_TIMEOUT_MS", SQLITE_BUSY_TIMEOUT_MS
            ),
        )
    return g.db_conn


def close_db(_exc: BaseException | None = None) -> None:
    """Close the request-scoped SQLite connection if present."""
    conn: sqlite3.Connection | None = g.pop("db_conn", None)
    if conn is not None:
        conn.close()


@contextmanager
def immediate_transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Execute statements inside an exclusive write transaction (BEGIN IMMEDIATE)."""
    conn.execute("BEGIN IMMEDIATE;")
    try:
        yield conn
        conn.execute("COMMIT;")
    except Exception:
        if conn.in_transaction:
            conn.execute("ROLLBACK;")
        raise


def init_schema(db_path: str) -> None:
    """Create tables and indexes idempotently from schema.sql."""
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn = create_connection(db_path)
    try:
        conn.executescript(schema_sql)
        conn.execute("PRAGMA foreign_keys = ON;")
    finally:
        conn.close()
