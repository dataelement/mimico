"""Single-writer claim transactions for workers that execute outside Mimico."""

import hmac
import json
import os
import sqlite3
import time
import uuid
from contextlib import contextmanager, nullcontext
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field


class Claim(BaseModel):
    lease: str = Field(pattern=r"^[0-9a-f]{32}$")
    runtimes: list[Literal["codex", "claude"]] = Field(min_length=1, max_length=2)


class Ticket(BaseModel):
    lease: str = Field(pattern=r"^[0-9a-f]{32}$")
    id: str = Field(pattern=r"^[0-9a-f]{32}$")


class Report(Ticket):
    status: Literal["succeeded", "failed", "cancelled"]
    result: str = Field(max_length=64000)


class Relay:
    """The console never receives a worker credential or a job lease."""

    def __init__(self, db_path: str, *, ttl=45, clock=time.time):
        self.db_path, self.ttl, self.clock = db_path, ttl, clock
        self.keys = json.loads(os.getenv("MIMICO_RELAY_KEYS") or "{}")
        # Single shared token is useful for a single trusted host. A key map
        # always takes precedence so removing a host actually revokes access.
        self.token = os.getenv("MIMICO_RELAY_TOKEN", "") if not self.keys else ""
        if not isinstance(self.keys, dict) or any(
            not isinstance(k, str)
            or len(k) < 24
            or not k.isascii()
            or any(c.isspace() for c in k)
            for k in [*self.keys.values(), *([self.token] if self.token else [])]
        ):
            raise ValueError("Use a 24+ character ASCII relay secret per worker")
        with self._db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS relay_devices(
                id TEXT PRIMARY KEY, runtimes TEXT NOT NULL, last_seen REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS relay_jobs(
                id TEXT PRIMARY KEY, runtime TEXT NOT NULL, agent_id TEXT NOT NULL,
                task TEXT NOT NULL, created_at REAL NOT NULL, updated_at REAL NOT NULL,
                device_id TEXT, lease TEXT UNIQUE, status TEXT NOT NULL,
                cancel_requested INTEGER NOT NULL DEFAULT 0,
                result TEXT NOT NULL DEFAULT ''
            );
            CREATE INDEX IF NOT EXISTS relay_queue ON relay_jobs(status,created_at);
            CREATE INDEX IF NOT EXISTS relay_worker ON relay_jobs(device_id,status);
            """)
        router = self.router = APIRouter(prefix="/api/relay")

        def auth(
            x_mimico_device: str = Header(pattern=r"^[A-Za-z0-9_.-]{1,80}$"),
            authorization: str = Header(default=""),
        ):
            secret = self.keys.get(x_mimico_device, self.token)
            if not secret or not hmac.compare_digest(
                authorization.encode(), f"Bearer {secret}".encode()
            ):
                raise HTTPException(401, "Invalid or disabled worker")
            return x_mimico_device

        @router.post("/claim")
        def claim(body: Claim, device: str = Depends(auth)):
            return self._claim(device, body)

        @router.post("/heartbeat")
        def heartbeat(body: Ticket, device: str = Depends(auth)):
            return self._report(device, body, "running")

        @router.post("/lost")
        def lost(body: Ticket, device: str = Depends(auth)):
            return self._report(device, body, "unknown")

        @router.post("/finish")
        def finish(body: Report, device: str = Depends(auth)):
            return self._report(device, body, body.status, body.result)

    @contextmanager
    def _db(self, write=True):
        db = sqlite3.connect(self.db_path, timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:
                if write:
                    db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    def _public(self, row, now):
        if not row:
            raise KeyError("Unknown relay job")
        item = dict(row)
        item.pop("lease")
        item["cancel_requested"] = bool(item["cancel_requested"])
        # Expiration is derived on read. A late receipt can still reconcile it.
        if item["status"] == "running" and item["updated_at"] < now - self.ttl:
            item["status"] = "unknown"
        return item

    def snapshot(self):
        now = self.clock()
        with self._db(False) as db:
            devices = [
                dict(
                    id=d["id"],
                    name=d["id"],
                    runtimes=json.loads(d["runtimes"]),
                    last_seen=d["last_seen"],
                    job_id=d["job_id"],
                    status="offline" if d["last_seen"] < now - self.ttl else "online",
                )
                for d in db.execute("""
                    SELECT d.*,j.id AS job_id FROM relay_devices d LEFT JOIN relay_jobs j
                    ON j.device_id=d.id AND j.status IN ('running','unknown')
                    ORDER BY d.last_seen DESC""")
            ]
            jobs = [
                self._public(r, now)
                for r in db.execute(
                    "SELECT * FROM relay_jobs ORDER BY created_at DESC, rowid DESC LIMIT 100"
                )
            ]
        return dict(enabled=bool(self.keys or self.token), devices=devices, jobs=jobs)

    def submit(self, runtime: str, task: str, agent_id: str, transaction=None) -> str:
        runtime = {"claude-code": "claude", "claude_code": "claude"}.get(
            runtime, runtime
        )
        if runtime not in ("codex", "claude"):
            raise ValueError("Unknown external runtime")
        if not task.strip() or len(task) > 64000:
            raise ValueError("Expected 1–64000 characters")
        job_id, now = uuid.uuid4().hex, self.clock()
        with nullcontext(transaction) if transaction is not None else self._db() as db:
            db.execute(
                """INSERT INTO relay_jobs
                (id,runtime,task,agent_id,created_at,updated_at,status)
                VALUES(?,?,?,?,?,?,'queued')""",
                (job_id, runtime, task, agent_id, now, now),
            )
        return job_id

    def get(self, job_id: str) -> dict:
        with self._db(False) as db:
            row = db.execute(
                "SELECT * FROM relay_jobs WHERE id=?", (job_id,)
            ).fetchone()
        return self._public(row, self.clock())

    def cancel(self, job_id: str) -> dict:
        with self._db() as db:
            # Keep updated_at unchanged on running jobs. It is the last
            # positive evidence of activity, not the time the owner clicked.
            db.execute(
                """UPDATE relay_jobs SET cancel_requested=1,
                updated_at=CASE WHEN status='queued' THEN ? ELSE updated_at END,
                status=CASE WHEN status='queued' THEN 'cancelled' ELSE status END
                WHERE id=? AND status IN ('queued','running','unknown')""",
                (self.clock(), job_id),
            )
        return self.get(job_id)

    def _claim(self, device, body):
        now = self.clock()
        with self._db() as db:
            db.execute(
                """INSERT INTO relay_devices VALUES(?,?,?) ON CONFLICT(id)
                DO UPDATE SET runtimes=excluded.runtimes,last_seen=excluded.last_seen""",
                (device, json.dumps(body.runtimes), now),
            )
            # One lease per assignment. The worker writes the lease locally
            # BEFORE polling, allowing safe recovery if a response is lost.
            row = db.execute(
                "SELECT * FROM relay_jobs WHERE lease=?", (body.lease,)
            ).fetchone()
            if row:
                if row["device_id"] != device or row["runtime"] not in body.runtimes:
                    raise HTTPException(409, "Lease mismatch")
                if row["status"] != "running":
                    return {"job": None}
            else:
                active = db.execute(
                    """SELECT id FROM relay_jobs WHERE device_id=?
                    AND status IN ('running','unknown')""",
                    (device,),
                ).fetchone()
                if active:
                    return {"job": None, "blocked_by": active["id"]}
                row = db.execute(
                    """SELECT * FROM relay_jobs
                    WHERE status='queued' AND runtime IN (?,?)
                    ORDER BY created_at, rowid LIMIT 1""",
                    (body.runtimes[0], body.runtimes[-1]),
                ).fetchone()
                if row is None:
                    return {"job": None}
                db.execute(
                    """UPDATE relay_jobs SET status='running',device_id=?,
                    lease=?,updated_at=? WHERE id=?""",
                    (device, body.lease, now, row["id"]),
                )
            return {
                "job": dict(
                    id=row["id"],
                    runtime=row["runtime"],
                    task=row["task"],
                    cancel_requested=bool(row["cancel_requested"]),
                )
            }

    def _report(self, device, body, state, result=""):
        now = self.clock()
        with self._db() as db:
            row = db.execute(
                """SELECT * FROM relay_jobs
                    WHERE id=? AND device_id=? AND lease=?""",
                (body.id, device, body.lease),
            ).fetchone()
            if not row:
                raise HTTPException(409, "Lease mismatch")
            db.execute("UPDATE relay_devices SET last_seen=? WHERE id=?", (now, device))
            if row["status"] in ("running", "unknown"):
                db.execute(
                    "UPDATE relay_jobs SET status=?,updated_at=?,result=? WHERE id=?",
                    (state, now, result, body.id),
                )
            else:
                # Repeating finish after a lost ACK must not change history.
                state = row["status"]
            return {"status": state, "cancel_requested": bool(row["cancel_requested"])}
