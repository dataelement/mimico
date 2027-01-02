"""Owner consent, grant lifecycle, binding and retry boundaries without a provider."""

import os
import secrets
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

from console_client import admin_client

from integrations import connections, oauth2
from integrations.vault import Vault
from mimico.api import create

ORIGIN = "http://127.0.0.1:3000"
OAUTH = {
    "authorization_url": "https://login.example.org/approve",
    "token_url": "https://api.example.org/token",
    "scopes": ["read", "edit"],
    "client_auth": "basic",
}
READ = {
    "name": "reader",
    "title": "Read",
    "description": "Read a sample",
    "method": "GET",
    "url": "https://api.example.org/read",
    "oauth2": OAUTH,
}
WRITE = {
    **READ,
    "name": "writer",
    "title": "Save",
    "description": "Save a sample",
    "method": "POST",
    "url": "https://api.example.org/save",
    "oauth2": {"connection": "reader"},
}
BASE = "/api/tool-connections/"
START = BASE + "reader/oauth/start"


class Grants(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.home = root / "data"
        key = root / "master"
        key.write_bytes(os.urandom(32))
        key.chmod(0o600)
        self.enterContext(
            patch.dict(
                os.environ,
                OPENAI_API_KEY="",
                MIMICO_GGUF="",
                MIMICO_NETWORK="public",
                MIMICO_VAULT_KEY_FILE=str(key),
            )
        )
        self.enterContext(
            patch(
                "mimico.egress._connect", side_effect=AssertionError("No real traffic")
            )
        )
        self.app_secret, self.code, self.access, self.refresh = [
            secrets.token_urlsafe(30) for _ in range(4)
        ]
        self.exchange = self.enterContext(
            patch.object(
                oauth2,
                "exchange",
                return_value={
                    "access_token": self.access,
                    "refresh_token": self.refresh,
                    "expires_at": None,
                },
            )
        )
        self.request = self.enterContext(
            patch("integrations.http_tools._request", return_value={"status": 200})
        )
        self.start()
        self.addCleanup(self.stop)
        self.propose(READ)

    def start(self):
        app = create(self.home, profile="mimico", extensions=[connections.register])
        self.engine = app.state.engine
        self.client = admin_client(
            app,
            base_url=ORIGIN,
            follow_redirects=False,
            headers={"X-Mimico": "console", "Origin": ORIGIN},
        )

    def stop(self):
        self.client.close()
        self.engine.close()

    def restart(self):
        self.stop()
        self.start()

    def propose(self, spec):
        return self.engine.assets.invoke("root", "create_http_tool", spec)

    def run_tool(self, name="reader"):
        return self.engine.assets.invoke("root", name, {})

    def card(self, name="reader"):
        page = self.client.get("/api/state")
        for value in (self.app_secret, self.code, self.access, self.refresh):
            self.assertNotIn(value, page.text)
        return next(
            item for item in page.json()["tool_connections"] if item["name"] == name
        )

    def update(self, name="reader", status=200, **data):
        data.setdefault("revision", self.card(name)["revision"])
        response = self.client.post(BASE + name, json=data)
        self.assertEqual(response.status_code, status)

    def begin(self):
        card = self.card()
        r = self.client.post(
            START,
            json={
                "client_id": "example",
                "client_secret": self.app_secret,
                "revision": card["revision"],
            },
        )
        self.assertEqual(r.status_code, 200)
        self.assertNotIn(self.app_secret, r.text)
        self.assertIn("HttpOnly", r.headers["set-cookie"])
        query = parse_qs(urlsplit(r.json()["authorization_url"]).query)
        return card["redirect_path"], query["state"][0]

    def finish(self, pair, expected="success", **params):
        path, state = pair
        response = self.client.get(
            path, params={"state": state, **(params or {"code": self.code})}
        )
        self.assertEqual(response.status_code, 303)
        self.assertEqual(response.headers["location"], "/#oauth/" + expected)
        self.assertEqual(response.headers["referrer-policy"], "no-referrer")

    def test_state_origin_cookie_redirect_and_one_use(self):
        payload = {
            "revision": self.card()["revision"],
            "client_id": "test",
            "client_secret": self.app_secret,
        }
        self.assertEqual(
            self.client.post(
                START, json=payload, headers={"Origin": "https://other.example.org"}
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                START, json={**payload, "redirect_uri": ORIGIN}
            ).status_code,
            400,
        )
        self.update(status=400, fields={"Authorization": self.access})
        path, state = self.begin()
        self.finish((path, state + "x"), "error")
        self.finish((path + "x", state), "error")
        self.finish((path, state), "error", code=["one", "two"])
        cookies = dict(self.client.cookies)
        # Remove only the OAuth binding cookie. The admin must stay signed in.
        for key in cookies:
            if not key.endswith("mimico-session"):
                del self.client.cookies[key]
        self.finish((path, state), "error")
        self.client.cookies.update(cookies)
        self.exchange.assert_not_called()
        self.finish((path, state))
        self.client.cookies.update(cookies)
        self.finish((path, state), "error")
        self.exchange.assert_called_once()
        self.assertTrue(self.card()["connected"])

    def test_refusal_expiry_and_revoke_do_not_dispatch(self):
        self.finish(
            self.begin(),
            "denied",
            error="access_denied",
            error_description=self.app_secret,
        )
        with patch("integrations.oauth_browser.time") as clock:
            clock.monotonic.return_value = 100
            flow = self.begin()
            clock.monotonic.return_value += 601
            self.finish(flow, "error")
        flow = self.begin()
        self.update(clear=True)
        self.finish(flow, "error")
        self.exchange.assert_not_called()
        self.assertFalse(self.card()["requested"])
        self.assertTrue(self.run_tool()["connection_required"])
        self.request.assert_not_called()

    def test_revocation_during_exchange_wins(self):
        flow = self.begin()

        def cancel(*args):
            self.update(clear=True)
            return self.exchange.return_value

        self.exchange.side_effect = cancel
        self.finish(flow, "error")
        self.assertFalse(self.card()["connected"])
        self.assertIsNone(Vault(self.home).get("http_tool/reader"))

    def test_only_same_host_binds_and_only_after_explicit_consent(self):
        for extra in (
            {"url": "https://unrelated.example.org/save"},
            {"url": OAUTH["token_url"]},
            {"oauth2": {"connection": "unavailable"}},
            {"fields": [{"header": "Authorization", "scheme": "bearer"}]},
            {"oauth2": {**OAUTH, "client_secret": "not-permitted"}},
        ):
            with self.assertRaises(ValueError):
                self.propose({**WRITE, **extra})
        self.propose(WRITE)
        self.update("writer", 400, approve=True)
        old = self.card("writer")["revision"]
        self.finish(self.begin())
        self.assertTrue(self.card("writer")["source_connected"])
        self.assertTrue(self.run_tool("writer")["connection_required"])
        self.update("writer", 409, approve=True, revision=old)
        self.update("writer", approve=True)
        self.restart()
        self.assertEqual(self.card()["dependents"], ["writer"])
        self.assertEqual(self.run_tool("writer")["status"], 200)
        self.assertEqual(
            self.request.call_args.args[1]["tokens"]["access_token"], self.access
        )
        self.update("writer", clear=True)
        self.assertTrue(self.card()["connected"])
        self.assertFalse(self.card("writer")["connected"])
        self.update("writer", approve=True)
        self.finish(self.begin())
        self.assertFalse(self.card("writer")["connected"])
        self.update("writer", approve=True)
        self.update(clear=True)
        self.restart()
        self.assertFalse(self.card("writer")["connected"])
        self.assertFalse(self.card()["connected"])

    def test_rotation_is_serialized_and_persists(self):
        self.exchange.return_value["expires_at"] = 1
        self.finish(self.begin())
        self.propose(WRITE)
        self.update("writer", approve=True)
        tokens = {
            "access_token": secrets.token_urlsafe(32),
            "refresh_token": secrets.token_urlsafe(32),
            "expires_at": None,
        }
        barrier = threading.Barrier(2)

        def invoke(name):
            barrier.wait(timeout=5)
            return self.run_tool(name)

        with (
            patch.object(oauth2, "refresh", return_value=tokens) as renew,
            ThreadPoolExecutor(2) as pool,
        ):
            outcomes = list(pool.map(invoke, ("reader", "writer")))
            self.assertEqual([x["status"] for x in outcomes], [200, 200])
            renew.assert_called_once()
        self.restart()
        self.run_tool("writer")
        for call in self.request.call_args_list:
            self.assertEqual(call.args[1]["tokens"], tokens)
        self.assertEqual(self.request.call_count, 3)
        for file in self.home.rglob("*"):
            if file.is_file():
                self.assertNotIn(tokens["refresh_token"].encode(), file.read_bytes())

    def test_transient_then_permanent_renewal_failure(self):
        self.exchange.return_value["expires_at"] = 1
        self.finish(self.begin())
        with patch.object(
            oauth2,
            "refresh",
            side_effect=[oauth2.OAuthError(True), oauth2.OAuthError()],
        ):
            self.assertIn("error", self.run_tool())
            self.assertTrue(self.card()["connected"])
            self.assertTrue(self.run_tool()["connection_required"])
        self.request.assert_not_called()
        self.restart()
        self.assertTrue(self.card()["rejected"])
        self.assertFalse(self.card()["connected"])

    def test_unauthorized_write_is_not_replayed(self):
        self.finish(self.begin())
        self.propose(WRITE)
        self.update("writer", approve=True)
        self.request.return_value = {"status": 401}
        with patch.object(
            oauth2, "refresh", return_value=self.exchange.return_value
        ) as renew:
            self.assertEqual(self.run_tool("writer")["status"], 401)
            renew.assert_called_once()
        self.request.assert_called_once()
        self.assertTrue(self.card("writer")["connected"])

    def test_failure_to_store_does_not_grant_access(self):
        with patch.object(Vault, "save", side_effect=OSError):
            self.finish(self.begin(), "error")
        self.assertFalse(self.card()["connected"])
        self.assertTrue(self.run_tool()["connection_required"])
        self.request.assert_not_called()

    def test_lost_rotation_does_not_reuse_stale_token_after_restart(self):
        self.exchange.return_value["expires_at"] = 1
        self.finish(self.begin())
        with (
            patch.object(
                oauth2, "refresh", return_value=self.exchange.return_value
            ) as renew,
            patch.object(Vault, "save", side_effect=OSError),
        ):
            self.assertTrue(self.run_tool()["connection_required"])
            self.restart()
            self.assertTrue(self.run_tool()["connection_required"])
            renew.assert_called_once()
        self.request.assert_not_called()

    def test_restarted_login_and_old_tab_cannot_complete(self):
        first = self.begin()
        second = self.begin()
        self.finish(first, "error")
        cookies = dict(self.client.cookies)
        self.restart()
        self.client.cookies.update(cookies)
        self.finish(second, "error")
        self.exchange.assert_not_called()
        self.assertFalse(self.card()["connected"])

    def test_no_refresh_token_requests_reconnection_only_when_expired(self):
        self.exchange.return_value.update(refresh_token="", expires_at=1)
        self.finish(self.begin())
        with patch.object(oauth2, "refresh") as renew:
            self.assertTrue(self.run_tool()["connection_required"])
            renew.assert_not_called()
        self.request.assert_not_called()
        self.assertTrue(self.card()["rejected"])
