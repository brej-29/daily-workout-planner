"""SQLite persistence. One file in the user's data directory, no server."""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta
from typing import Any, Iterator

from .config import db_path

SCHEMA = """
CREATE TABLE IF NOT EXISTS kv (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS programs (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    created_at TEXT NOT NULL,
    active     INTEGER NOT NULL DEFAULT 1,
    data       TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    program_id  INTEGER NOT NULL,
    day_index   INTEGER NOT NULL,
    day_name    TEXT NOT NULL,
    started_at  TEXT NOT NULL,
    finished_at TEXT,
    brief       TEXT,
    debrief     TEXT
);
CREATE TABLE IF NOT EXISTS entries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id  INTEGER NOT NULL,
    position    INTEGER NOT NULL,
    exercise_id TEXT NOT NULL,
    block       TEXT NOT NULL,
    target      TEXT NOT NULL,
    sets        TEXT NOT NULL DEFAULT '[]',
    feel        INTEGER,
    done        INTEGER NOT NULL DEFAULT 0,
    skipped     INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS entries_ex ON entries(exercise_id);
CREATE TABLE IF NOT EXISTS chat (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,
    role    TEXT NOT NULL,
    content TEXT NOT NULL,
    ts      TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS ai_cache (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


@contextmanager
def conn() -> Iterator[sqlite3.Connection]:
    c = sqlite3.connect(db_path(), timeout=10)
    c.row_factory = sqlite3.Row
    try:
        yield c
        c.commit()
    finally:
        c.close()


def init() -> None:
    with conn() as c:
        c.executescript(SCHEMA)


# ------------------------------------------------------------------ kv
def kv_get(key: str, default: Any = None) -> Any:
    with conn() as c:
        row = c.execute("SELECT value FROM kv WHERE key=?", (key,)).fetchone()
    return json.loads(row["value"]) if row else default


def kv_set(key: str, value: Any) -> None:
    with conn() as c:
        c.execute(
            "INSERT INTO kv(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, json.dumps(value)),
        )


def get_profile() -> dict | None:
    return kv_get("profile")


def save_profile(p: dict) -> None:
    old = get_profile() or {}
    if old.get("units", "kg") != p.get("units", "kg"):
        _convert_weights(2.20462 if p["units"] == "lb" else 1 / 2.20462)
    kv_set("profile", p)


def _convert_weights(factor: float) -> None:
    """Weights are stored as plain numbers in the athlete's unit, so switching kg/lb has to rewrite the log."""
    def conv(w):
        return round(w * factor * 2) / 2 if w else w

    with conn() as c:
        for r in c.execute("SELECT id, sets, target FROM entries").fetchall():
            sets = [{**s, "w": conv(s["w"])} if "w" in s else s for s in json.loads(r["sets"])]
            target = json.loads(r["target"])
            target["weight"] = conv(target.get("weight"))
            c.execute("UPDATE entries SET sets=?, target=? WHERE id=?", (json.dumps(sets), json.dumps(target), r["id"]))


def get_ai_settings() -> dict:
    return kv_get("ai", {}) or {}


def save_ai_settings(s: dict) -> None:
    kv_set("ai", s)


# ------------------------------------------------------------------ programs
def active_program() -> dict | None:
    with conn() as c:
        row = c.execute("SELECT * FROM programs WHERE active=1 ORDER BY id DESC LIMIT 1").fetchone()
    if not row:
        return None
    data = json.loads(row["data"])
    data["id"] = row["id"]
    data["created_at"] = row["created_at"]
    return data


def save_program(program: dict) -> int:
    payload = {k: v for k, v in program.items() if k not in ("id", "created_at")}
    with conn() as c:
        c.execute("UPDATE programs SET active=0")
        cur = c.execute("INSERT INTO programs(created_at, active, data) VALUES(?,1,?)", (now(), json.dumps(payload)))
        return int(cur.lastrowid)


def update_program(program: dict) -> None:
    payload = {k: v for k, v in program.items() if k not in ("id", "created_at")}
    with conn() as c:
        c.execute("UPDATE programs SET data=? WHERE id=?", (json.dumps(payload), program["id"]))


# ------------------------------------------------------------------ sessions
def open_session() -> dict | None:
    with conn() as c:
        row = c.execute("SELECT * FROM sessions WHERE finished_at IS NULL ORDER BY id DESC LIMIT 1").fetchone()
    return dict(row) if row else None


def start_session(program_id: int, day_index: int, day_name: str, items: list[dict]) -> int:
    with conn() as c:
        cur = c.execute(
            "INSERT INTO sessions(program_id, day_index, day_name, started_at) VALUES(?,?,?,?)",
            (program_id, day_index, day_name, now()),
        )
        sid = int(cur.lastrowid)
        for pos, it in enumerate(items):
            c.execute(
                "INSERT INTO entries(session_id, position, exercise_id, block, target) VALUES(?,?,?,?,?)",
                (sid, pos, it["id"], it["block"], json.dumps(it["target"])),
            )
    return sid


def session_entries(session_id: int) -> list[dict]:
    with conn() as c:
        rows = c.execute("SELECT * FROM entries WHERE session_id=? ORDER BY position", (session_id,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["target"] = json.loads(d["target"])
        d["sets"] = json.loads(d["sets"])
        out.append(d)
    return out


def save_entry(entry_id: int, sets: list[dict], feel: int | None, done: bool, skipped: bool = False) -> None:
    with conn() as c:
        c.execute(
            "UPDATE entries SET sets=?, feel=?, done=?, skipped=? WHERE id=?",
            (json.dumps(sets), feel, int(done), int(skipped), entry_id),
        )


def swap_entry(entry_id: int, exercise_id: str, target: dict) -> None:
    with conn() as c:
        c.execute(
            "UPDATE entries SET exercise_id=?, target=?, sets='[]', feel=NULL, done=0, skipped=0 WHERE id=?",
            (exercise_id, json.dumps(target), entry_id),
        )


def set_session_field(session_id: int, field: str, value: str) -> None:
    assert field in ("brief", "debrief")
    with conn() as c:
        c.execute(f"UPDATE sessions SET {field}=? WHERE id=?", (value, session_id))


def finish_session(session_id: int) -> None:
    with conn() as c:
        c.execute("UPDATE sessions SET finished_at=? WHERE id=?", (now(), session_id))


def discard_session(session_id: int) -> None:
    with conn() as c:
        c.execute("DELETE FROM entries WHERE session_id=?", (session_id,))
        c.execute("DELETE FROM sessions WHERE id=?", (session_id,))


def get_session(session_id: int) -> dict | None:
    with conn() as c:
        row = c.execute("SELECT * FROM sessions WHERE id=?", (session_id,)).fetchone()
    return dict(row) if row else None


def finished_sessions(limit: int = 500) -> list[dict]:
    with conn() as c:
        rows = c.execute(
            "SELECT * FROM sessions WHERE finished_at IS NOT NULL ORDER BY finished_at DESC LIMIT ?", (limit,)
        ).fetchall()
    return [dict(r) for r in rows]


def last_finished(program_id: int | None = None) -> dict | None:
    q = "SELECT * FROM sessions WHERE finished_at IS NOT NULL"
    args: tuple = ()
    if program_id is not None:
        q += " AND program_id=?"
        args = (program_id,)
    with conn() as c:
        row = c.execute(q + " ORDER BY finished_at DESC LIMIT 1", args).fetchone()
    return dict(row) if row else None


def history(exercise_id: str, limit: int = 12) -> list[dict]:
    """Completed entries for one exercise, most recent first."""
    with conn() as c:
        rows = c.execute(
            """SELECT e.*, s.finished_at FROM entries e JOIN sessions s ON s.id=e.session_id
               WHERE e.exercise_id=? AND e.done=1 AND e.skipped=0 AND s.finished_at IS NOT NULL
               ORDER BY s.finished_at DESC LIMIT ?""",
            (exercise_id, limit),
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["target"] = json.loads(d["target"])
        d["sets"] = json.loads(d["sets"])
        out.append(d)
    return out


def all_done_entries(since_days: int | None = None) -> list[dict]:
    q = """SELECT e.*, s.finished_at FROM entries e JOIN sessions s ON s.id=e.session_id
           WHERE e.done=1 AND e.skipped=0 AND s.finished_at IS NOT NULL"""
    args: tuple = ()
    if since_days is not None:
        q += " AND s.finished_at >= ?"
        args = ((datetime.now() - timedelta(days=since_days)).isoformat(timespec="seconds"),)
    with conn() as c:
        rows = c.execute(q + " ORDER BY s.finished_at", args).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["target"] = json.loads(d["target"])
        d["sets"] = json.loads(d["sets"])
        out.append(d)
    return out


# ------------------------------------------------------------------ chat & cache
def chat_history(limit: int = 40) -> list[dict]:
    with conn() as c:
        rows = c.execute("SELECT role, content, ts FROM chat ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in reversed(rows)]


def chat_add(role: str, content: str) -> None:
    with conn() as c:
        c.execute("INSERT INTO chat(role, content, ts) VALUES(?,?,?)", (role, content, now()))


def chat_clear() -> None:
    with conn() as c:
        c.execute("DELETE FROM chat")


def cache_get(key: str) -> Any:
    with conn() as c:
        row = c.execute("SELECT value FROM ai_cache WHERE key=?", (key,)).fetchone()
    return json.loads(row["value"]) if row else None


def cache_set(key: str, value: Any) -> None:
    with conn() as c:
        c.execute(
            "INSERT INTO ai_cache(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
            (key, json.dumps(value)),
        )


def export_all() -> dict:
    with conn() as c:
        out = {t: [dict(r) for r in c.execute(f"SELECT * FROM {t}").fetchall()]
               for t in ("kv", "programs", "sessions", "entries", "chat")}
    out["kv"] = [r for r in out["kv"] if r["key"] != "ai"]  # people share exports; the API key lives in here
    return out


def reset_all() -> None:
    with conn() as c:
        for t in ("programs", "sessions", "entries", "chat", "ai_cache"):
            c.execute(f"DELETE FROM {t}")
        c.execute("DELETE FROM kv WHERE key != 'ai'")  # keep the coach connection
