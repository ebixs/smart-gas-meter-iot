"""Storage for the telemetry API: SQLite for the bench, PostgreSQL for a hosted service.

``SGM_DATABASE_URL`` picks the backend:

* unset, or ``sqlite:///path/to/file.sqlite3`` -> SQLite (default ``data/telemetry.sqlite3``,
  or ``SGM_DATABASE_PATH`` for backward compatibility);
* ``postgresql://user:pass@host/db`` -> PostgreSQL through psycopg 3 (``pip install "psycopg[binary]"``).

SQL in the application is written once with ``?`` placeholders; this module adapts it.
The schema is versioned: each migration runs once per database and is recorded in
``schema_migrations``. Every write runs in one transaction that first takes a per-device
lock, so two uploads for the same meter cannot interleave their ordering checks.
"""
from __future__ import annotations

import os
import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator, Sequence

# (version, description, SQLite DDL, PostgreSQL DDL)
MIGRATIONS: list[tuple[int, str, str, str]] = [
    (
        1,
        "readings: one row per (device, sequence), canonical JSON payload",
        """CREATE TABLE IF NOT EXISTS readings (
            device_id TEXT NOT NULL,
            sequence INTEGER NOT NULL,
            timestamp TEXT NOT NULL,
            uptime_ms INTEGER NOT NULL,
            pulse_count_total INTEGER NOT NULL,
            input_mode TEXT NOT NULL CHECK (input_mode IN ('simulated', 'bench_pulse')),
            payload_json TEXT NOT NULL,
            PRIMARY KEY (device_id, sequence)
        )""",
        """CREATE TABLE IF NOT EXISTS readings (
            device_id TEXT NOT NULL,
            sequence BIGINT NOT NULL CHECK (sequence >= 1),
            timestamp TEXT NOT NULL,
            uptime_ms BIGINT NOT NULL CHECK (uptime_ms >= 0),
            pulse_count_total BIGINT NOT NULL CHECK (pulse_count_total >= 0),
            input_mode TEXT NOT NULL CHECK (input_mode IN ('simulated', 'bench_pulse')),
            payload_json TEXT NOT NULL,
            received_at TIMESTAMPTZ NOT NULL DEFAULT now(),
            PRIMARY KEY (device_id, sequence)
        )""",
    ),
    (
        2,
        "readings: index for time-range reports",
        "CREATE INDEX IF NOT EXISTS readings_device_time ON readings (device_id, timestamp)",
        "CREATE INDEX IF NOT EXISTS readings_device_time ON readings (device_id, timestamp)",
    ),
    (
        3,
        "devices: per-device credentials (only a SHA-256 of each key is stored)",
        """CREATE TABLE IF NOT EXISTS devices (
            device_id TEXT PRIMARY KEY,
            label TEXT NOT NULL DEFAULT '',
            key_hash TEXT NOT NULL UNIQUE,
            key_prefix TEXT NOT NULL,
            created_at TEXT NOT NULL,
            rotated_at TEXT,
            revoked_at TEXT,
            last_seen_at TEXT
        )""",
        """CREATE TABLE IF NOT EXISTS devices (
            device_id TEXT PRIMARY KEY,
            label TEXT NOT NULL DEFAULT '',
            key_hash TEXT NOT NULL UNIQUE,
            key_prefix TEXT NOT NULL,
            created_at TEXT NOT NULL,
            rotated_at TEXT,
            revoked_at TEXT,
            last_seen_at TEXT
        )""",
    ),
]

_ready: set[str] = set()
_ready_lock = threading.Lock()


def database_url() -> str:
    url = os.environ.get("SGM_DATABASE_URL", "").strip()
    if url:
        return url
    from backend import app as api  # the bench default, overridable in tests via app.DB_PATH

    return f"sqlite:///{Path(api.DB_PATH)}"


class IntegrityError(Exception):
    """A uniqueness or constraint violation, whichever database raised it."""


class Database:
    def __init__(self, url: str) -> None:
        self.url = url
        if url.startswith("sqlite:///"):
            self.dialect = "sqlite"
            path = Path(url[len("sqlite:///"):])
            path.parent.mkdir(parents=True, exist_ok=True)
            self.conn: Any = sqlite3.connect(path, timeout=10, isolation_level=None)
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA journal_mode=WAL")
            self.conn.execute("PRAGMA busy_timeout=10000")
        elif url.startswith(("postgresql://", "postgres://")):
            self.dialect = "postgresql"
            try:
                import psycopg
                from psycopg.rows import dict_row
            except ImportError as exc:  # pragma: no cover - only without the optional driver
                raise RuntimeError('PostgreSQL needs psycopg 3: pip install "psycopg[binary]"') from exc
            self.conn = psycopg.connect(url, row_factory=dict_row, autocommit=True)
        else:
            raise ValueError("SGM_DATABASE_URL must start with sqlite:/// or postgresql://")

    # -- SQL helpers ---------------------------------------------------------------------
    def _sql(self, sql: str) -> str:
        return sql.replace("?", "%s") if self.dialect == "postgresql" else sql

    def _execute(self, sql: str, params: Sequence[Any] = ()) -> Any:
        try:
            return self.conn.execute(self._sql(sql), tuple(params))
        except sqlite3.IntegrityError as exc:
            raise IntegrityError(str(exc)) from exc
        except Exception as exc:
            if type(exc).__name__ in ("UniqueViolation", "IntegrityError", "CheckViolation"):
                raise IntegrityError(str(exc)) from exc
            raise

    def one(self, sql: str, params: Sequence[Any] = ()) -> Any:
        return self._execute(sql, params).fetchone()

    def all(self, sql: str, params: Sequence[Any] = ()) -> list[Any]:
        return self._execute(sql, params).fetchall()

    def run(self, sql: str, params: Sequence[Any] = ()) -> int:
        return self._execute(sql, params).rowcount

    # -- transactions ----------------------------------------------------------------------
    @contextmanager
    def transaction(self, lock_key: str | None = None) -> Iterator["Database"]:
        """One atomic unit of work. ``lock_key`` serialises writers for the same device."""
        if self.dialect == "sqlite":
            self.conn.execute("BEGIN IMMEDIATE")  # SQLite: one writer at a time
            try:
                yield self
                self.conn.execute("COMMIT")
            except BaseException:
                self.conn.execute("ROLLBACK")
                raise
        else:
            with self.conn.transaction():
                if lock_key is not None:
                    self.conn.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (lock_key,))
                yield self

    def migrate(self) -> list[int]:
        """Apply any migration this database has not recorded yet; return the versions applied."""
        applied: list[int] = []
        with self.transaction(lock_key="sgm-schema-migrations"):
            self.run(
                "CREATE TABLE IF NOT EXISTS schema_migrations (version INTEGER PRIMARY KEY, description TEXT NOT NULL)"
            )
            done = {row["version"] for row in self.all("SELECT version FROM schema_migrations")}
            for version, description, sqlite_ddl, pg_ddl in MIGRATIONS:
                if version in done:
                    continue
                self.run(sqlite_ddl if self.dialect == "sqlite" else pg_ddl)
                self.run("INSERT INTO schema_migrations (version, description) VALUES (?, ?)", (version, description))
                applied.append(version)
        return applied

    def close(self) -> None:
        self.conn.close()


@contextmanager
def connect() -> Iterator[Database]:
    url = database_url()
    db = Database(url)
    try:
        if url not in _ready:
            with _ready_lock:
                if url not in _ready:
                    db.migrate()
                    _ready.add(url)
        yield db
    finally:
        db.close()
