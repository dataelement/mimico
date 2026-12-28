"""Exercise the owner-only authorization boundary without a model or public network."""

import json
import os
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from integrations import connections
from integrations.vault import Vault
from mimico import dsh, egress
from mimico.api import create

SPEC = {
    "name": "forecast",
    "title": "Local forecast",
    "description": "Check the hourly forecast",
    "method": "POST",
    "url": "https://data.example.org/v1/forecast",
    "fields": [
        {"header": "Authorization", "scheme": "bearer"},
        {"header": "X-Api-Key", "scheme": "raw"},
    ],
}


class HttpTools(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        folder = Path(tmp.name)
        master = folder / "key"
        master.write_bytes(secrets.token_bytes(32))
        master.chmod(0o600)
        self.home = folder / "state"
        env = patch.dict(
            os.environ,
            OPENAI_API_KEY="",
            MIMICO_GGUF="",
            MIMICO_NETWORK="public",
            MIMICO_VAULT_KEY_FILE=str(master),
        )
        env.start()
        self.addCleanup(env.stop)
        self.fields = {
            "Authorization": secrets.token_urlsafe(32),
            "X-Api-Key": secrets.token_urlsafe(24),
        }
        self.start()
        self.addCleanup(self.stop)

    def start(self):
        app = create(self.home, profile="mimico", extensions=[connections.register])
        self.engine = app.state.engine
        self.assets = self.engine.assets
        self.client = TestClient(app, headers={"X-Mimico": "console"})

    def stop(self):
        self.client.close()
        self.engine.close()

    def restart(self):
        self.stop()
        self.start()

    def propose(self, **parts):
        return self.assets.invoke("root", "create_http_tool", {**SPEC, **parts})

    def invoke(self, **parts):
        return self.assets.invoke("root", "forecast", parts)

    def private(self, data):
        for key in self.fields.values():
            self.assertNotIn(key, str(data))

    def state(self):
        r = self.client.get("/api/state")
        self.assertEqual(r.status_code, 200)
        self.private(r.text)
        return r.json()["tool_connections"]

    def save(self, status=200, **data):
        data.setdefault("revision", self.state()[0]["revision"])
        r = self.client.post("/api/tool-connections/forecast", json=data)
        self.private(r.text)
        self.assertEqual(r.status_code, status)

    def test_owner_authorization_then_program_invocation_and_revocation(self):
        self.assertIn(
            "ext_create_http_tool",
            [t["function"]["name"] for t in dsh.schema(self.engine, "root")],
        )
        self.assertFalse(self.propose()["connected"])
        (initial,) = self.state()
        self.assertTrue(initial["requested"])
        self.assertFalse(initial["connected"])
        self.assertTrue(self.invoke()["connection_required"])
        child = self.engine.spawn("Helper", "Check")["agent"]
        for name in ("create_http_tool", "forecast"):
            with self.assertRaises(ValueError):
                self.assets.invoke(child, name, {})
        self.engine.s.execute("UPDATE agents SET status='sleeping' WHERE id='root'")
        self.save(fields=self.fields)
        self.assertEqual(self.engine.s.agent("root")["status"], "queued")
        self.assertEqual(
            len(self.engine.s.all("SELECT * FROM inbox WHERE sender='connection'")), 1
        )
        self.assertTrue(self.propose()["connected"])
        self.save(409, revision=initial["revision"], clear=True)
        with patch.object(egress, "PublicHTTPSConnection") as transport:
            client = transport.return_value
            reply = client.getresponse.return_value
            reply.status = 200
            reply.read.return_value = b'{"value":17}'
            self.engine.s.execute("UPDATE agents SET status='running' WHERE id='root'")
            program = self.engine.program("root", self.home / "agents/root")
            response = program(
                {
                    "op": "call",
                    "id": "x" * 24,
                    "name": "forecast",
                    "args": {"query": {"place": "A & B"}, "body": {"day": 3}},
                }
            )
            self.assertEqual(response["result"], {"status": 200, "data": {"value": 17}})
            transport.assert_called_once_with("data.example.org", timeout=15)
            args, kwargs = client.request.call_args
            self.assertEqual(args, ("POST", "/v1/forecast?place=A+%26+B"))
            self.assertEqual(json.loads(kwargs["body"]), {"day": 3})
            self.assertEqual(
                kwargs["headers"]["Authorization"],
                "Bearer " + self.fields["Authorization"],
            )
            self.assertEqual(kwargs["headers"]["X-Api-Key"], self.fields["X-Api-Key"])
            self.save(clear=True)
            self.assertFalse(self.invoke()["requested"])
            client.request.assert_called_once()
        self.private(self.engine.s.all("SELECT * FROM events"))
        self.private(self.engine.s.all("SELECT * FROM inbox"))
        self.private(self.engine.s.setting("http_tools"))
        self.private(self.client.get("/api/connections").text)
        self.restart()
        self.assertFalse(self.state()[0]["connected"])
        self.assertFalse(self.propose()["requested"])

    def test_reconnect_after_restart_only_for_identical_binding(self):
        self.propose()
        self.save(fields=self.fields)
        self.private((self.home / "connections.enc").read_bytes())
        self.restart()
        self.assertTrue(self.state()[0]["connected"])
        self.assertEqual(
            len(self.engine.s.all("SELECT * FROM inbox WHERE sender='connection'")), 1
        )
        with self.assertRaises(ValueError):
            self.propose(method="GET")
        rows = self.engine.s.setting("http_tools")
        rows["forecast"]["spec"]["url"] = "https://other.example.org/v1"
        self.engine.s.set("http_tools", rows)
        self.restart()
        self.assertFalse(self.state()[0]["connected"])
        self.assertTrue(self.invoke()["connection_required"])

    def test_preserves_a_preexisting_tool_named_like_the_creator(self):
        self.stop()
        (self.home / "environment.json").write_text(
            json.dumps(
                [
                    {
                        "name": "create_http_tool",
                        "url": SPEC["url"],
                        "description": "Existing tool",
                    }
                ]
            )
        )
        self.start()
        self.assertEqual(self.assets.external["create_http_tool"]["url"], SPEC["url"])
        result = self.assets.invoke("root", "create_http_tool_2", SPEC)
        self.assertTrue(result["requested"])
        visible = self.client.get("/api/state").json()["environment"]
        self.assertEqual([t["name"] for t in visible], ["create_http_tool", "forecast"])

    def test_memory_only_and_offline(self):
        os.environ["MIMICO_VAULT_KEY_FILE"] = ""
        self.restart()
        self.propose()
        self.save(fields=self.fields)
        self.assertFalse(self.state()[0]["persistent"])
        self.restart()
        self.assertFalse(self.state()[0]["connected"])
        self.assertTrue(self.state()[0]["requested"])
        os.environ["MIMICO_NETWORK"] = "offline"
        self.restart()
        self.assertEqual(self.state(), [])
        self.assertNotIn("create_http_tool", self.assets.external)
        self.assertNotIn("forecast", self.assets.external)

    def test_cannot_replace_endpoint_headers_or_values(self):
        for url in (
            "http://data.example.org",
            "https://127.0.0.1",
            "https://data.internal",
            "https://data.example.org:8443",
            "https://user@data.example.org",
            SPEC["url"] + "?key=test",
            SPEC["url"] + "#",
            "https://data.example.org/../",
            "https://data.example.org/%2f",
            "https://data.example.org/\n",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                self.propose(url=url)
        for header in (
            "Host",
            "X-Api-Key\nOther",
            "Connection",
            "Cookie",
            "Authorization",
            "Proxy-Token",
        ):
            with self.subTest(header=header), self.assertRaises(ValueError):
                self.propose(fields=[{"header": header, "scheme": "raw"}])
        with self.assertRaises(ValueError):
            self.propose(
                fields=SPEC["fields"]
                + [{"header": "authorization", "scheme": "bearer"}]
            )
        with self.assertRaises(ValueError):
            self.propose(fields=[{**SPEC["fields"][0], "value": "unexpected"}])
        self.propose()
        self.save(400, fields={"Authorization": self.fields["Authorization"]})
        self.save(400, fields={**self.fields, "Authorization": "\r\nabc"})
        self.save(400, fields=self.fields, extra=True)
        with patch.object(Vault, "save", side_effect=OSError("disk full")):
            self.save(503, fields=self.fields)
        self.assertFalse(self.state()[0]["connected"])
        self.save(fields=self.fields)
        for key in ("headers", "method", "url", "fields"):
            with self.assertRaises(ValueError):
                self.invoke(**{key: "override"})
        self.save(clear=True)
        self.assertFalse(self.state()[0]["requested"])

    def test_authentication_failure_reopens_the_card_without_retry(self):
        self.propose()
        self.save(fields=self.fields)
        with patch.object(egress, "PublicHTTPSConnection") as transport:
            response = transport.return_value.getresponse.return_value
            response.status = 401
            self.assertEqual(self.invoke()["status"], 401)
            self.assertTrue(self.invoke()["connection_required"])
            transport.return_value.request.assert_called_once()
            response.read.assert_not_called()
        self.restart()
        (card,) = self.state()
        self.assertTrue(card["requested"])
        self.assertFalse(card["connected"])
        self.save(fields=self.fields)
        self.assertTrue(self.state()[0]["connected"])

    def test_provider_echo_redirect_and_errors_stay_private(self):
        self.propose()
        self.save(fields=self.fields)
        with patch.object(egress, "PublicHTTPSConnection") as transport:
            client = transport.return_value
            response = client.getresponse.return_value
            response.status = 307
            self.assertEqual(self.invoke(), {"status": 307})
            client.request.assert_called_once()
            response.read.assert_not_called()
            response.status = 200
            secret = self.fields["Authorization"]
            response.read.return_value = json.dumps({"x": secret}).encode()
            self.assertIn("withheld", self.invoke()["error"])
            response.read.return_value = b"x" * (2 << 20)
            self.assertIn("exceeds", self.invoke()["error"])
            client.request.side_effect = OSError(secret)
            result = self.invoke()
            self.assertIn("error", result)
            self.private(result)
            self.assertEqual(client.request.call_count, 4)

    def test_pin_checked_ip_and_keep_hostname_for_tls(self):
        self.propose()
        self.save(fields=self.fields)
        with (
            patch(
                "socket.getaddrinfo",
                return_value=[
                    (None, None, None, None, ("8.8.8.8", 443)),
                    (None, None, None, None, ("10.0.0.1", 443)),
                ],
            ),
            patch.object(egress, "_connect") as dial,
        ):
            self.assertIn("error", self.invoke())
            dial.assert_not_called()
        conn = egress.PublicHTTPSConnection("data.example.org", timeout=15)
        conn._context = Mock()
        with (
            patch(
                "socket.getaddrinfo",
                return_value=[(None, None, None, None, ("8.8.8.8", 443))],
            ) as resolve,
            patch.object(egress, "_connect") as dial,
        ):
            conn.connect()
            resolve.assert_called_once()
            self.assertEqual(str(dial.call_args.args[0][0]), "8.8.8.8")
            conn._context.wrap_socket.assert_called_once_with(
                dial.return_value, server_hostname="data.example.org"
            )
        conn.close()
