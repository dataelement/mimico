"""Local console identities. Keep passwords and sessions out of the agent's store."""

import argparse
import getpass
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import threading
import time
from collections import OrderedDict
from contextlib import contextmanager
from pathlib import Path

from cryptography.exceptions import InvalidKey
from cryptography.hazmat.primitives.kdf.argon2 import Argon2id

from .store import ROOT

DAY = 86400
ROLES = ("admin", "member")
_HASH_SLOTS = threading.BoundedSemaphore(3)


class AccountError(Exception):
    def __init__(self, detail, status=400):
        self.detail, self.status = detail, status
        super().__init__(detail)


def username(name):
    if not isinstance(name, str) or not re.fullmatch(
        r"[a-zA-Z0-9][a-zA-Z0-9._-]{1,39}", name
    ):
        raise AccountError("invalid_username")
    return name


def validate_password(password):
    if (
        not isinstance(password, str)
        or not 12 <= len(password) <= 128
        or not password.strip()
        or not password.isprintable()
    ):
        raise AccountError("invalid_password")


def password_hash(password):
    validate_password(password)
    with _HASH_SLOTS:
        return Argon2id(
            salt=secrets.token_bytes(16),
            length=32,
            iterations=2,
            lanes=1,
            memory_cost=19456,
        ).derive_phc_encoded(password.encode())


def verify(encoded, password):
    with _HASH_SLOTS:
        try:
            Argon2id.verify_phc_encoded(password.encode(), encoded)
        except (InvalidKey, UnicodeError):
            return False
    return True


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def public(row):
    return {k: row[k] for k in ("id", "username", "role")}


class Attempts:
    """Bound failed attempts per address and account, plus concurrent hashing."""

    def __init__(self):
        self.windows = OrderedDict()
        self.lock = threading.Lock()

    @contextmanager
    def check(self, ip, name):
        # Reserve slots while verifying, then release successful attempts. A
        # shared proxy must not exhaust its allowance as legitimate users log in.
        now = time.monotonic()
        slots = {}
        with self.lock:
            for key, cap in ((("client", ip), 20), (("name", name.lower()), 10)):
                since, count = self.windows.get(key, (now, 0))
                if now - since >= 60:
                    since, count = now, 0
                if count >= cap:
                    raise AccountError("rate_limited", 429)
                slots[key] = (since, count + 1)
            for key, value in slots.items():
                self.windows[key] = value
                self.windows.move_to_end(key)
                if len(self.windows) > 4096:
                    self.windows.popitem(last=False)
        yield
        with self.lock:
            for key, (since, _) in slots.items():
                start, count = self.windows.get(key, (None, 0))
                if start == since:
                    self.windows[key] = (start, count - 1)


class Accounts:
    def __init__(self, home):
        home = Path(home).resolve()
        home.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = home / "accounts.sqlite"
        # The service runs under a dedicated local OS account.
        fd = os.open(self.path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
        os.close(fd)
        self.attempts = Attempts()
        with self.db() as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS users(
                id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','member')),
                enabled INTEGER NOT NULL DEFAULT 1);
            CREATE TABLE IF NOT EXISTS sessions(
                token TEXT PRIMARY KEY, uid INTEGER NOT NULL REFERENCES users(id),
                expires INTEGER NOT NULL);
            CREATE INDEX IF NOT EXISTS sessions_uid ON sessions(uid);
            CREATE TABLE IF NOT EXISTS bootstrap(token TEXT NOT NULL, expires INTEGER NOT NULL);
            """)
        self.dummy = password_hash(secrets.token_urlsafe(32))

    @contextmanager
    def db(self, write=False):
        db = sqlite3.connect(self.path, timeout=5)
        db.row_factory = sqlite3.Row
        try:
            with db:
                if write:
                    db.execute("BEGIN IMMEDIATE")
                yield db
        finally:
            db.close()

    def unclaimed(self):
        with self.db() as db:
            return db.execute("SELECT 1 FROM users LIMIT 1").fetchone() is None

    def setup_code(self):
        code = secrets.token_urlsafe(24)
        with self.db(True) as db:
            if db.execute("SELECT 1 FROM users LIMIT 1").fetchone():
                raise AccountError("already_configured")
            db.execute("DELETE FROM bootstrap")
            db.execute(
                "INSERT INTO bootstrap VALUES (?,?)",
                (digest(code), int(time.time()) + 900),
            )
        return code

    @staticmethod
    def _session(db, user, remember):
        now = int(time.time())
        token = secrets.token_urlsafe(32)
        db.execute("DELETE FROM sessions WHERE expires <= ?", (now,))
        db.execute(
            "INSERT INTO sessions VALUES (?,?,?)",
            (digest(token), user["id"], now + (30 if remember else 1) * DAY),
        )
        return public(user), token

    def setup(self, code, name, password, remember):
        username(name)
        validate_password(password)
        if not code.isascii():
            raise AccountError("invalid_setup")
        with self.db(True) as db:
            entry = db.execute("SELECT * FROM bootstrap").fetchone()
            if (
                not entry
                or entry["expires"] <= time.time()
                or not hmac.compare_digest(entry["token"], digest(code))
                or db.execute("SELECT 1 FROM users LIMIT 1").fetchone()
            ):
                raise AccountError("invalid_setup")
            db.execute(
                "INSERT INTO users(username,password,role) VALUES (?,?,'admin')",
                (name, password_hash(password)),
            )
            db.execute("DELETE FROM bootstrap")
            return self._session(
                db, db.execute("SELECT * FROM users").fetchone(), remember
            )

    def login(self, name, password, remember):
        with self.db() as db:
            user = db.execute(
                "SELECT * FROM users WHERE username=?", (name,)
            ).fetchone()
        if not verify(user["password"] if user else self.dummy, password) or not user:
            raise AccountError("invalid_credentials", 401)
        # A concurrent reset or suspension must invalidate the in-flight login.
        with self.db(True) as db:
            latest = db.execute(
                "SELECT * FROM users WHERE id=? AND enabled AND password=?",
                (user["id"], user["password"]),
            ).fetchone()
            if not latest:
                raise AccountError("invalid_credentials", 401)
            return self._session(db, latest, remember)

    @staticmethod
    def _lookup(db, token):
        row = db.execute(
            """SELECT u.* FROM sessions s JOIN users u ON u.id=s.uid
                         WHERE s.token=? AND s.expires>? AND u.enabled""",
            (digest(token), time.time()),
        ).fetchone()
        if not row:
            raise AccountError("unauthorized", 401)
        return row

    def session(self, token):
        if not token or not re.fullmatch("[A-Za-z0-9_-]{43}", token):
            return None
        with self.db() as db:
            try:
                return public(self._lookup(db, token))
            except AccountError:
                return None

    def logout(self, token):
        with self.db(True) as db:
            db.execute("DELETE FROM sessions WHERE token=?", (digest(token),))

    def change(self, token, current, password):
        with self.db() as db:
            row = self._lookup(db, token)
        if not verify(row["password"], current):
            raise AccountError("invalid_credentials", 401)
        encoded = password_hash(password)
        with self.db(True) as db:
            user = self._lookup(db, token)
            self._reset(db, user["id"], encoded)

    @staticmethod
    def _reset(db, uid, encoded):
        db.execute("UPDATE users SET password=? WHERE id=?", (encoded, uid))
        db.execute("DELETE FROM sessions WHERE uid=?", (uid,))

    def recover(self, name, password):
        encoded = password_hash(password)
        with self.db(True) as db:
            row = db.execute(
                "SELECT id FROM users WHERE username=? AND role='admin' AND enabled",
                (name,),
            ).fetchone()
            if not row:
                raise AccountError("unknown_admin")
            self._reset(db, row["id"], encoded)

    def manage(self, token, fields=None, uid=None):
        with self.db(write=fields is not None) as db:
            actor = self._lookup(db, token)
            if actor["role"] != "admin" or actor["id"] == uid:
                raise AccountError("forbidden", 403)
            if fields is not None:
                if "role" in fields and fields["role"] not in ROLES:
                    raise AccountError("invalid_request")
                if uid is None:
                    name = username(fields["username"])
                    try:
                        db.execute(
                            "INSERT INTO users(username,role,password) VALUES (?,?,?)",
                            (name, fields["role"], password_hash(fields["password"])),
                        )
                    except sqlite3.IntegrityError:
                        raise AccountError("username_taken", 409) from None
                else:
                    if not db.execute(
                        "SELECT 1 FROM users WHERE id=?", (uid,)
                    ).fetchone():
                        raise AccountError("invalid_request", 404)
                    if "role" in fields:
                        db.execute(
                            "UPDATE users SET role=? WHERE id=?", (fields["role"], uid)
                        )
                    elif "enabled" in fields:
                        db.execute(
                            "UPDATE users SET enabled=? WHERE id=?",
                            (fields["enabled"], uid),
                        )
                    elif "password" in fields:
                        self._reset(db, uid, password_hash(fields["password"]))
                    db.execute("DELETE FROM sessions WHERE uid=?", (uid,))
            return {
                "users": [
                    dict(public(r), enabled=bool(r["enabled"]))
                    for r in db.execute(
                        "SELECT id,username,role,enabled FROM users ORDER BY id"
                    )
                ]
            }


def main():
    parser = argparse.ArgumentParser(description="Local Mimico administrator recovery")
    commands = parser.add_subparsers(dest="cmd", required=True)
    commands.add_parser(
        "setup", help="Print a single-use initial setup code valid for 15 minutes"
    )
    commands.add_parser("reset", help="Reset an administrator password").add_argument(
        "username"
    )
    args = parser.parse_args()
    os.umask(0o077)
    accounts = Accounts(os.environ.get("MIMICO_HOME") or ROOT / ".var")
    try:
        if args.cmd == "setup":
            print(accounts.setup_code())
        else:
            password = getpass.getpass("New password (12–128 characters): ")
            if password != getpass.getpass("Repeat password: "):
                parser.error("Passwords differ")
            accounts.recover(args.username, password)
            print("Password reset. Sessions revoked.")
    except AccountError as exc:
        parser.error(exc.detail)


if __name__ == "__main__":
    main()
