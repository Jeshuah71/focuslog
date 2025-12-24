from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

APP_DIR = Path(os.environ.get("FOCUSLOG_DIR", Path.home() / ".focuslog"))
DB_PATH = APP_DIR / "focuslog.db"


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect() -> sqlite3.Connection:
    APP_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS sessions (
          id INTEGER PRIMARY KEY AUTOINCREMENT,
          task TEXT NOT NULL,
          start_utc TEXT NOT NULL,
          end_utc TEXT
        )
        """
    )
    return conn


@dataclass(frozen=True)
class Session:
    id: int
    task: str
    start_utc: str
    end_utc: str | None


def get_active(conn: sqlite3.Connection) -> Session | None:
    row = conn.execute(
        "SELECT id, task, start_utc, end_utc FROM sessions WHERE end_utc IS NULL ORDER BY id DESC LIMIT 1"
    ).fetchone()
    return Session(**row) if row else None


def start_session(conn: sqlite3.Connection, task: str) -> Session:
    active = get_active(conn)
    if active:
        raise RuntimeError(f"Already tracking: {active.task} (started {active.start_utc})")

    cur = conn.execute(
        "INSERT INTO sessions(task, start_utc, end_utc) VALUES(?, ?, NULL)",
        (task.strip(), utc_now_iso()),
    )
    conn.commit()
    return Session(id=int(cur.lastrowid), task=task.strip(), start_utc=utc_now_iso(), end_utc=None)


def stop_session(conn: sqlite3.Connection) -> Session:
    active = get_active(conn)
    if not active:
        raise RuntimeError("No active session to stop.")

    end = utc_now_iso()
    conn.execute("UPDATE sessions SET end_utc = ? WHERE id = ?", (end, active.id))
    conn.commit()
    return Session(id=active.id, task=active.task, start_utc=active.start_utc, end_utc=end)
