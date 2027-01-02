"""Exercise browser authentication in disposable homes with no running scheduler."""

import os
import secrets
import subprocess
import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from integrations import connections, welcome
from mimico.accounts import AccountError, Accounts
from mimico.api import create
from mimico.store import ROOT


class AccountStore(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.accounts = Accounts(self.home)
        self.password = secrets.token_urlsafe(24)

    def test_expiry_recovery_and_persistence_without_plaintext(self):
        code = self.accounts.setup_code()
        with (
            patch("mimico.accounts.time.time", return_value=time.time() + 901),
            self.assertRaisesRegex(AccountError, "invalid_setup"),
        ):
            self.accounts.setup(code, "Owner", self.password, True)
        code = self.accounts.setup_code()
        user, saved = self.accounts.setup(code, "Owner", self.password, True)
        reopened = Accounts(self.home)
        with self.assertRaisesRegex(AccountError, "already_configured"):
            reopened.setup_code()
        _, temporary = reopened.login("owner", self.password, False)
        db = reopened.path.read_bytes()
        for secret in (code, self.password, saved, temporary):
            self.assertNotIn(secret.encode(), db)
        self.assertEqual(reopened.session(saved), user)
        with patch("mimico.accounts.time.time", return_value=time.time() + 86401):
            self.assertIsNone(reopened.session(temporary))
            self.assertEqual(reopened.session(saved), user)
        with patch(
            "mimico.accounts.time.time", return_value=time.time() + 30 * 86400 + 1
        ):
            self.assertIsNone(reopened.session(saved))
        changed = secrets.token_urlsafe(24)
        reopened.recover("Owner", changed)
        self.assertIsNone(self.accounts.session(saved))
        self.assertIsNone(self.accounts.session(temporary))
        self.assertEqual(self.accounts.login("Owner", changed, False)[0], user)


class ConsoleAccounts(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.relay_key = secrets.token_urlsafe(32)
        env = patch.dict(
            os.environ,
            MIMICO_HOME=tmp.name,
            MIMICO_DATA_VOLUME="",
            MIMICO_VAULT_KEY_FILE="",
            MIMICO_GGUF="",
            MIMICO_MODEL="",
            OPENAI_BASE_URL="",
            OPENAI_API_KEY="",
            MIMICO_RELAY_KEYS="",
            MIMICO_RELAY_TOKEN=self.relay_key,
        )
        env.start()
        self.addCleanup(env.stop)
        with (
            patch("mimico.engine.sandbox.available", return_value=True),
            patch("mimico.engine.harness.available", return_value=False),
        ):
            self.app = create(
                self.home,
                profile="mimico",
                extensions=[connections.register, welcome.register],
            )
        self.addCleanup(self.app.state.engine.close)
        self.browser = self.client()
        self.owner = {"username": "Owner", "password": secrets.token_hex(16)}
        self.member = {"username": "Writer", "password": secrets.token_hex(16)}

    def client(self):
        c = TestClient(
            self.app,
            headers={"X-Mimico": "console"},
            base_url="https://testserver",
            follow_redirects=False,
        )
        self.addCleanup(c.close)
        return c

    def code(self):
        result = subprocess.run(
            [sys.executable, "-m", "mimico.accounts", "setup"],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            check=True,
        )
        self.assertTrue(result.stdout.strip())
        return result.stdout.strip()

    def setup_owner(self):
        reply = self.browser.post(
            "/api/auth/setup", json=dict(self.owner, code=self.code(), remember=True)
        )
        self.assertTrue(reply.is_success, reply.status_code)
        self.assertEqual(reply.json()["user"]["role"], "admin")
        return reply

    def add_member(self):
        self.setup_owner()
        self.assertTrue(
            self.browser.post(
                "/api/auth/users", json=dict(self.member, role="member")
            ).is_success
        )
        users = self.browser.get("/api/auth/users").json()["users"]
        self.assertEqual(len(users), 2)
        uid = next(u["id"] for u in users if u["role"] == "member")
        return f"/api/auth/users/{uid}"

    def login(self, credentials):
        c = self.client()
        reply = c.post("/api/auth/login", json=dict(credentials, remember=False))
        self.assertTrue(reply.is_success, reply.status_code)
        self.assertNotIn("max-age", reply.headers["set-cookie"].lower())
        return c

    def test_anonymous_guard_covers_extensions_and_preserves_worker_auth(self):
        c = self.browser
        self.assertEqual(c.get("/healthz", headers={"X-Mimico": ""}).status_code, 200)
        self.assertEqual(c.get("/").headers["location"], "/auth.html")
        self.assertEqual(c.get("/auth.html").status_code, 200)
        self.assertEqual(
            c.get("/api/auth/session").json(),
            {"enabled": True, "setup_required": True, "user": None},
        )
        for route in (
            "state",
            "events/1",
            "context/root",
            "images/test",
            "version/1",
            "connections",
            "welcome",
            "auth/users",
        ):
            with self.subTest(route=route):
                self.assertEqual(c.get("/api/" + route).status_code, 401)
        for route in ("chat", "action/goal", "connections", "tool-connections/test"):
            with self.subTest(route=route):
                self.assertEqual(c.post("/api/" + route, json={}).status_code, 401)
        self.assertEqual(
            c.post("/api/auth/setup", json={}, headers={"X-Mimico": ""}).status_code,
            403,
        )
        claim = {"lease": "a" * 32, "runtimes": ["codex"]}
        headers = {"X-Mimico-Device": "test", "X-Mimico": ""}
        route = "/api/relay/claim"
        self.assertEqual(c.post(route, headers=headers, json=claim).status_code, 401)
        headers["Authorization"] = "Bearer " + self.relay_key
        self.assertEqual(c.post(route, headers=headers, json=claim).status_code, 200)
        self.assertEqual(
            c.get(
                "/api/state", headers={"Authorization": headers["Authorization"]}
            ).status_code,
            401,
        )

    def test_existing_work_is_retained_and_valid_logins_do_not_use_failure_budget(self):
        # A previously open instance may still be working during initial setup.
        engine = self.app.state.engine
        goal = engine.goal(title="Existing work", status="active")
        self.setup_owner()
        self.assertEqual(
            self.browser.get("/api/state").json()["goals"][0]["id"], goal["id"]
        )
        for _ in range(11):
            c = self.login(self.owner)
            self.assertTrue(c.post("/api/auth/logout", json={}).is_success)
        self.assertEqual(
            engine.s.one("SELECT status FROM goals WHERE id=?", goal["id"])["status"],
            "active",
        )

    def test_bad_sign_ins_are_bounded_and_never_echo_input(self):
        c = self.browser
        url = "/api/auth/login"
        malformed = c.post(url, json=dict(self.member, remember="yes"))
        self.assertEqual(malformed.status_code, 400)
        self.assertNotIn(self.member["password"], malformed.text)
        self.assertEqual(c.post(url, json={"password": "a" * 8200}).status_code, 413)
        for i in range(10):
            name = "writer" if i % 2 else "Writer"
            failure = c.post(url, json=dict(self.member, username=name))
            self.assertEqual(failure.status_code, 401)
            self.assertNotIn(self.member["password"], failure.text)
        self.assertEqual(c.post(url, json=self.member).status_code, 429)

    def test_setup_requires_local_code_and_never_reopens(self):
        c = self.browser
        first = self.code()
        code = self.code()
        self.assertNotEqual(first, code)
        fields = dict(self.owner, remember=True)
        for invalid in ("invalid", first):
            self.assertFalse(
                c.post("/api/auth/setup", json=dict(fields, code=invalid)).is_success
            )
        payload = dict(fields, code=code)
        reply = c.post("/api/auth/setup", json=payload)
        self.assertTrue(reply.is_success, reply.status_code)
        for flag in ("httponly", "secure", "samesite", "max-age=2592000"):
            self.assertIn(flag, reply.headers["set-cookie"].lower())
        self.assertFalse(c.get("/api/auth/session").json()["setup_required"])
        self.assertTrue(c.get("/api/connections").is_success)
        anon = self.client()
        other = dict(payload, username="NewAdmin")
        self.assertFalse(anon.post("/api/auth/setup", json=other).is_success)
        self.assertEqual(anon.get("/api/state").status_code, 401)
        for response in (reply, c.get("/api/auth/users"), c.get("/api/state")):
            for secret in (code, self.owner["password"], self.relay_key):
                self.assertNotIn(secret, response.text)
        self.assertEqual(len(c.get("/api/auth/users").json()["users"]), 1)

    def test_logout_and_password_rotation_revoke_server_sessions(self):
        self.setup_owner()
        other = self.login(self.owner)
        prior = dict(other.cookies)
        self.assertTrue(other.post("/api/auth/logout", json={}).is_success)
        other.cookies.update(prior)
        self.assertEqual(other.get("/api/state").status_code, 401)
        another = self.login(self.owner)
        new = secrets.token_hex(16)
        url = "/api/auth/password"
        data = {"current_password": "wrong", "password": new}
        rejected = self.browser.post(url, json=data)
        self.assertFalse(rejected.is_success)
        self.assertNotIn(new, rejected.text)
        self.assertTrue(another.get("/api/state").is_success)
        data["current_password"] = self.owner["password"]
        self.assertTrue(self.browser.post(url, json=data).is_success)
        for client in (self.browser, another):
            self.assertEqual(client.get("/api/state").status_code, 401)
        self.assertFalse(
            self.browser.post("/api/auth/login", json=self.owner).is_success
        )
        self.login(dict(self.owner, password=new))

    def test_member_participates_without_direct_control_or_settings(self):
        path = self.add_member()
        c = self.login(self.member)
        self.assertEqual(c.get("/api/auth/session").json()["user"]["role"], "member")
        self.assertTrue(c.get("/api/state").is_success)
        self.assertTrue(
            c.post("/api/action/feedback", json={"text": "hello"}).is_success
        )
        goal = c.post("/api/action/goal", json={"text": "test goal"}).json()["id"]
        events = self.browser.get("/api/state").json()["events"]
        authors = {
            e["kind"]: e.get("account")
            for e in events
            if e["kind"] in ("feedback", "goal")
        }
        self.assertEqual(authors, {"feedback": "Writer", "goal": "Writer"})
        for route in ("auth/users", "connections", "context/root", "welcome"):
            self.assertEqual(c.get("/api/" + route).status_code, 403)
        for route, data in (
            ("auth/users", dict(self.member, role="admin")),
            (path.removeprefix("/api/"), {"role": "admin"}),
            ("connections", {"provider": "off"}),
            ("tool-connections/demo", {}),
            ("tool-connections/demo/oauth/start", {}),
            ("action/goal", {"id": goal, "status": "paused"}),
            ("action/pause", {}),
            ("action/install", {}),
            ("action/restore", {"id": 1}),
        ):
            with self.subTest(route=route):
                self.assertEqual(c.post("/api/" + route, json=data).status_code, 403)
        self.assertEqual(c.get("/api/state").json()["goals"][0]["status"], "active")
        self.assertEqual(
            self.browser.post(
                "/api/action/goal",
                headers={"Sec-Fetch-Site": "cross-site"},
                json={"id": goal, "status": "done"},
            ).status_code,
            403,
        )

    def test_member_can_open_dashboards_but_cannot_call_tools(self):
        self.add_member()
        c = self.login(self.member)
        assets = self.app.state.engine.assets
        with patch.object(assets, "_run", return_value={"value": 5}) as run:
            tool = assets.install("root", "calc", "Calc", "", "print(5)")["version"]
            old = assets.install(
                "root", "stats", "Stats", "", "print(4)", kind="app", html="<p>Old</p>"
            )["version"]
            app = assets.install(
                "root",
                "stats",
                "Stats",
                "",
                "print(5)",
                kind="app",
                html="<p>Stats</p>",
            )["version"]
            run.reset_mock()
            route = "/api/action/invoke"
            data = {"name": "calc", "id": tool}
            for vid in (old, tool):
                self.assertEqual(c.get(f"/api/version/{vid}").status_code, 403)
            self.assertEqual(
                c.post(route, json={"name": "stats", "id": old}).status_code, 403
            )
            self.assertEqual(c.post(route, json=data).status_code, 403)
            run.assert_not_called()
            dashboard = c.get(f"/api/version/{app}").json()
            self.assertEqual(dashboard["html"], "<p>Stats</p>")
            self.assertNotIn("code", dashboard)
            self.assertTrue(c.post(route, json={"name": "stats", "id": app}).is_success)
            run.assert_called_once()
            self.assertTrue(self.browser.post(route, json=data).is_success)

    def test_admin_updates_revoke_member_sessions(self):
        path = self.add_member()
        for update in (
            {"revoke": True},
            {"enabled": False},
            {"role": "admin"},
            {"role": "member"},
        ):
            c = self.login(self.member)
            self.assertTrue(self.browser.post(path, json=update).is_success)
            self.assertEqual(c.get("/api/state").status_code, 401)
            if update.get("enabled") is False:
                attempt = c.post(
                    "/api/auth/login", json=dict(self.member, remember=True)
                )
                self.assertFalse(attempt.is_success)
                self.assertTrue(
                    self.browser.post(path, json={"enabled": True}).is_success
                )
                self.assertEqual(c.get("/api/state").status_code, 401)
        c = self.login(self.member)
        replacement = secrets.token_hex(16)
        self.assertTrue(
            self.browser.post(path, json={"password": replacement}).is_success
        )
        self.assertEqual(c.get("/api/state").status_code, 401)
        self.login(dict(self.member, password=replacement))

    def test_no_duplicate_names_self_demotion_or_secret_reflection(self):
        owner_id = self.setup_owner().json()["user"]["id"]
        c = self.browser
        self.assertFalse(
            c.post(f"/api/auth/users/{owner_id}", json={"role": "member"}).is_success
        )
        for invalid in (
            {"username": self.owner["username"].lower()},
            {"username": "bad name"},
            {"password": "too-short"},
            {"role": "unlisted"},
        ):
            data = {**self.member, "role": "member", **invalid}
            reply = c.post("/api/auth/users", json=data)
            self.assertFalse(reply.is_success)
            self.assertNotIn(data["password"], reply.text)
        self.assertEqual(len(c.get("/api/auth/users").json()["users"]), 1)
