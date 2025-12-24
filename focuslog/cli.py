from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone

from .db import connect, get_active, start_session, stop_session


def parse_iso(dt: str) -> datetime:
    # Stored values are ISO with offset, e.g. 2025-12-24T12:34:56+00:00
    return datetime.fromisoformat(dt).astimezone(timezone.utc)


def fmt_duration(seconds: int) -> str:
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    if h:
        return f"{h}h {m}m"
    if m:
        return f"{m}m {s}s"
    return f"{s}s"


def cmd_start(args: argparse.Namespace) -> int:
    with connect() as conn:
        s = start_session(conn, args.task)
        print(f"Started: {args.task}")
    return 0


def cmd_stop(_: argparse.Namespace) -> int:
    with connect() as conn:
        s = stop_session(conn)
        print(f"Stopped: {s.task}")
    return 0


def cmd_status(_: argparse.Namespace) -> int:
    with connect() as conn:
        active = get_active(conn)
        if not active:
            print("No active session.")
            return 0
        started = parse_iso(active.start_utc)
        elapsed = int((datetime.now(timezone.utc) - started).total_seconds())
        print(f"Tracking: {active.task} — {fmt_duration(elapsed)} elapsed")
    return 0


def cmd_summary(args: argparse.Namespace) -> int:
    now = datetime.now(timezone.utc)
    since = now - timedelta(days=args.days)

    with connect() as conn:
        rows = conn.execute(
            """
            SELECT task, start_utc, COALESCE(end_utc, ?) AS end_utc
            FROM sessions
            WHERE start_utc >= ?
            ORDER BY start_utc ASC
            """,
            (now.isoformat(timespec="seconds"), since.isoformat(timespec="seconds")),
        ).fetchall()

    totals: dict[str, int] = {}
    for r in rows:
        start = parse_iso(r["start_utc"])
        end = parse_iso(r["end_utc"])
        seconds = max(0, int((end - start).total_seconds()))
        totals[r["task"]] = totals.get(r["task"], 0) + seconds

    if not totals:
        print(f"No sessions in the last {args.days} day(s).")
        return 0

    width = max(len(k) for k in totals)
    for task, sec in sorted(totals.items(), key=lambda kv: kv[1], reverse=True):
        print(f"{task:<{width}}  {fmt_duration(sec)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="focuslog", description="Tiny CLI time tracker (SQLite).")
    sub = p.add_subparsers(required=True)

    ps = sub.add_parser("start", help="Start tracking a task.")
    ps.add_argument("task", help="Task name, e.g. 'Deep work'")
    ps.set_defaults(func=cmd_start)

    pe = sub.add_parser("stop", help="Stop the active session.")
    pe.set_defaults(func=cmd_stop)

    pst = sub.add_parser("status", help="Show current active session.")
    pst.set_defaults(func=cmd_status)

    psm = sub.add_parser("summary", help="Summarize time by task.")
    psm.add_argument("--days", type=int, default=7, help="Look back N days (default: 7).")
    psm.set_defaults(func=cmd_summary)

    return p


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    try:
        return int(args.func(args))
    except RuntimeError as e:
        print(f"Error: {e}")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
