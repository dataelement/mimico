"""Exercise two real DSH wakes with a scripted model and simulated HTTPS peers."""

import json
import os
import secrets
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from console_client import admin_client

from integrations import connections
from mimico.api import create

ORIGIN = "http://127.0.0.1:3000"
CONSOLE = {"X-Mimico": "console", "Origin": ORIGIN}
SPEC = {
    "name": "meter",
    "title": "Read the meter",
    "description": "Read the test account's current measurement.",
    "url": "https://api.example.test/v1/meter",
    "method": "GET",
    "oauth2": {
        "authorization_url": "https://login.example.test/authorize",
        "token_url": "https://api.example.test/token",
        "scopes": ["read", "offline"],
        "client_auth": "basic",
    },
}


@unittest.skipUnless(os.getenv("MIMICO_TEST_DSH") == "1", "requires local SDK image")
class OAuthIntegration(unittest.TestCase):
    def test_owner_grant_wakes_agent_without_exposing_the_grant(self):
        tmp = Path(self.enterContext(tempfile.TemporaryDirectory()))
        master = tmp / "key"
        master.write_bytes(secrets.token_bytes(32))
        master.chmod(0o600)
        self.enterContext(
            patch.dict(
                os.environ, MIMICO_NETWORK="public", MIMICO_VAULT_KEY_FILE=str(master)
            )
        )
        private = [secrets.token_hex(24) for _ in range(6)]
        secret, code, access, refresh, fresh, rotated = private
        clock = self.enterContext(patch("integrations.oauth2.time"))
        clock.time.return_value = time.time()

        def peer(**data):
            conn = Mock()
            response = conn.getresponse.return_value
            response.status = 200
            response.read.return_value = json.dumps(data).encode()
            return conn

        token = {"token_type": "Bearer", "expires_in": 3600}
        auth = peer(access_token=access, refresh_token=refresh, **token)
        renew = peer(access_token=fresh, refresh_token=rotated, **token)
        resource = peer(reading=4235)
        dial = self.enterContext(
            patch("mimico.egress._connect", side_effect=AssertionError)
        )
        peers = self.enterContext(
            patch(
                "mimico.egress.PublicHTTPSConnection",
                side_effect=[auth, renew, resource],
            )
        )
        requests = []

        def model(messages, tools):
            step = len(requests)
            requests.append((messages, tools))
            if step in (1, 3):
                text = "Waiting" if step == 1 else "Done"
                return {"role": "assistant", "content": text}
            name, args = (
                ("ext_create_http_tool", SPEC) if step == 0 else ("ext_meter", {})
            )
            call = {
                "id": f"call_{step}",
                "type": "function",
                "function": {"name": name, "arguments": json.dumps(args)},
            }
            return {"role": "assistant", "content": None, "tool_calls": [call]}

        home = tmp / "home"
        app = create(home, model, profile="mimico", extensions=[connections.register])
        engine = app.state.engine
        self.addCleanup(engine.close)
        # Drive the wakes explicitly without a background scheduler.
        client = admin_client(app, base_url=ORIGIN, follow_redirects=False)
        self.addCleanup(client.close)
        engine.send("root", "Read the test meter.")
        engine.cycle("root")
        self.assertEqual(engine.s.agent("root")["result"], "Waiting")
        self.assertEqual(len(requests), 2)
        (card,) = client.get("/api/state", headers=CONSOLE).json()["tool_connections"]
        self.assertTrue(card["requested"])
        self.assertFalse(card["connected"])
        start = client.post(
            "/api/tool-connections/meter/oauth/start",
            headers=CONSOLE,
            json={
                "revision": card["revision"],
                "client_id": "test-app",
                "client_secret": secret,
            },
        )
        self.assertEqual(start.status_code, 200)
        query = parse_qs(urlsplit(start.json()["authorization_url"]).query)
        self.assertEqual(query["redirect_uri"], [ORIGIN + card["redirect_path"]])
        self.assertEqual(query["code_challenge_method"], ["S256"])
        self.assertNotIn(secret, start.text)
        peers.assert_not_called()

        state = query["state"][0]
        callback = client.get(
            card["redirect_path"], params={"state": state, "code": code}
        )
        self.assertEqual(callback.status_code, 303)
        self.assertEqual(callback.headers["location"], "/#oauth/success")
        self.assertEqual(auth.request.call_args.args[:2], ("POST", "/token"))
        exchange = parse_qs(auth.request.call_args.kwargs["body"].decode())
        self.assertEqual(exchange["code"], [code])
        self.assertEqual(engine.s.agent("root")["status"], "queued")
        self.assertEqual(peers.call_count, 1)
        # Expire the grant while the agent sleeps. The first business request
        # must receive the renewed access token and run exactly once.
        clock.time.return_value += 3601
        engine.cycle("root")
        self.assertEqual(engine.s.agent("root")["result"], "Done")
        self.assertEqual(len(requests), 4)
        self.assertIn("ext_meter", [t["function"]["name"] for t in requests[2][1]])
        self.assertIn("4235", requests[3][0][-1]["content"])
        renew.request.assert_called_once()
        renewal = parse_qs(renew.request.call_args.kwargs["body"].decode())
        self.assertEqual(renewal["refresh_token"], [refresh])
        resource.request.assert_called_once()
        args, kwargs = resource.request.call_args
        self.assertEqual(args[:2], ("GET", "/v1/meter"))
        self.assertEqual(kwargs["headers"]["Authorization"], "Bearer " + fresh)
        dial.assert_not_called()

        private.extend([state, exchange["code_verifier"][0]])
        private.append(auth.request.call_args.kwargs["headers"]["Authorization"])

        def check_private(data):
            self.assertFalse(any(s.encode() in data for s in private))

        check_private(json.dumps(requests).encode())
        check_private(client.get("/api/state", headers=CONSOLE).content)
        check_private(json.dumps(engine.s.all("SELECT * FROM events")).encode())
        for path in home.rglob("*"):
            if path.is_file():
                check_private(path.read_bytes())
