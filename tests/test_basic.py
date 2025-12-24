import os
from pathlib import Path

import focuslog.db as db


def test_start_stop_creates_session(tmp_path: Path, monkeypatch):
    monkeypatch.setenv("FOCUSLOG_DIR", str(tmp_path))
    conn = db.connect()

    s1 = db.start_session(conn, "Test Task")
    assert s1.task == "Test Task"

    active = db.get_active(conn)
    assert active is not None
    assert active.task == "Test Task"

    s2 = db.stop_session(conn)
    assert s2.end_utc is not None

    assert db.get_active(conn) is None
