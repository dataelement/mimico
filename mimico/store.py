"""One supervisor per home. SQLite transactions are short; no model I/O in them."""

import json
import sqlite3
import time
from contextlib import contextmanager
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def dump(obj):
    return json.dumps(obj, ensure_ascii=False, allow_nan=False)


class Store:
    def __init__(self, home):
        self.home = Path(home).resolve()
        self.home.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = self.home / "mimico.sqlite"
        with self.db() as db:
            db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS agents(
                id TEXT PRIMARY KEY, name TEXT, parent TEXT, runtime TEXT, seed TEXT,
                task TEXT, status TEXT, due REAL, reason TEXT DEFAULT '', job TEXT,
                checkpoint TEXT, wakes INT DEFAULT 0, turns INT DEFAULT 0, ts REAL,
                result TEXT DEFAULT '', step INT DEFAULT 0, active INT DEFAULT 0,
                cost INT DEFAULT 0, notify INT DEFAULT 0);
            CREATE TABLE IF NOT EXISTS goals(
                id INTEGER PRIMARY KEY, title TEXT, status TEXT, author TEXT, ts REAL, result TEXT DEFAULT '');
            CREATE TABLE IF NOT EXISTS inbox(
                id INTEGER PRIMARY KEY, agent TEXT, sender TEXT, text TEXT, ts REAL, goal_id INTEGER);
            CREATE TABLE IF NOT EXISTS events(
                id INTEGER PRIMARY KEY, ts REAL, agent TEXT, kind TEXT, text TEXT, detail TEXT);
            CREATE INDEX IF NOT EXISTS events_by_agent_kind ON events(agent, kind);
            CREATE TABLE IF NOT EXISTS chat_images(
                id TEXT PRIMARY KEY, agent TEXT NOT NULL, client_id TEXT NOT NULL,
                goal_id INTEGER, mime TEXT NOT NULL, body BLOB NOT NULL, thumb BLOB NOT NULL);
            CREATE INDEX IF NOT EXISTS images_by_submission ON chat_images(client_id);
            CREATE INDEX IF NOT EXISTS images_by_goal ON chat_images(goal_id);
            CREATE TABLE IF NOT EXISTS versions(
                id INTEGER PRIMARY KEY, ts REAL, name TEXT, kind TEXT, owner TEXT,
                title TEXT, description TEXT, code TEXT, html TEXT, active INT DEFAULT 0);
            CREATE UNIQUE INDEX IF NOT EXISTS live ON versions(name) WHERE active=1;
            CREATE TABLE IF NOT EXISTS grants(name TEXT, agent TEXT, PRIMARY KEY(name, agent));
            CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT);
            """)
            db.execute("BEGIN IMMEDIATE")
            for table, column, kind in (
                ("inbox", "goal_id", "INTEGER"),
                ("inbox", "images", "TEXT"),
                ("agents", "example_version", "INTEGER"),
                ("goals", "example_version", "INTEGER"),
                ("versions", "example_id", "TEXT"),
            ):
                if not any(
                    r["name"] == column
                    for r in db.execute(f"PRAGMA table_info({table})")
                ):
                    db.execute(f"ALTER TABLE {table} ADD COLUMN {column} {kind}")
                    if table == "versions":
                        from .examples import identify_legacy

                        identify_legacy(db)

    @contextmanager
    def db(self, write=False):
        db = sqlite3.connect(self.path, timeout=12)
        db.row_factory = sqlite3.Row
        try:
            if write:
                db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        finally:
            db.close()

    def all(self, sql, *params):
        with self.db() as db:
            return [dict(r) for r in db.execute(sql, params)]

    def one(self, sql, *params):
        rows = self.all(sql, *params)
        if not rows:
            raise KeyError("记录不存在")
        return rows[0]

    def execute(self, sql, *params):
        with self.db(True) as db:
            return db.execute(sql, params).lastrowid

    def log(self, actor, kind, text, detail=None, db=None):
        if db is None:
            with self.db(True) as tx:
                return self.log(actor, kind, text, detail, tx)
        return db.execute(
            "INSERT INTO events(ts,agent,kind,text,detail) VALUES(?,?,?,?,?)",
            (
                time.time(),
                actor,
                kind,
                str(text)[:16000],
                dump(detail) if detail is not None else None,
            ),
        ).lastrowid

    def agent(self, aid):
        # Keep the original column so existing installations can upgrade in place.
        return self.one("SELECT *, seed AS template FROM agents WHERE id=?", aid)

    def setting(self, key, default=None):
        rows = self.all("SELECT value FROM settings WHERE key=?", key)
        return json.loads(rows[0]["value"]) if rows else default

    def set(self, key, value):
        self.execute("INSERT OR REPLACE INTO settings VALUES (?,?)", key, dump(value))
