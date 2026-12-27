"""Credential isolation at the owner console boundary."""

import json
import os
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from integrations import connections, search
from mimico import sandbox
from mimico.api import create


@unittest.skipUnless(sandbox.available(), "requires Linux bwrap sandbox")
class Connections(unittest.TestCase):
    def setUp(self):
        home = tempfile.TemporaryDirectory()
        self.addCleanup(home.cleanup)
        env = patch.dict(
            os.environ,
            MIMICO_MODEL="chat",
            OPENAI_BASE_URL="https://model.example/v1",
            OPENAI_API_KEY="",
            MIMICO_GGUF="",
            MIMICO_SEARXNG_URL="",
            EXAMPLE_BEARER="",
        )
        env.start()
        self.addCleanup(env.stop)
        (Path(home.name) / "environment.json").write_text(
            json.dumps(
                [
                    {
                        "name": "meter",
                        "description": "test",
                        "url": "https://meter.example/api",
                        "token_env": "EXAMPLE_BEARER",
                    }
                ]
            )
        )
        app = create(home.name, extensions=[search.register, connections.register])
        self.engine = app.state.engine
        self.addCleanup(self.engine.close)
        self.client = TestClient(app, headers={"X-Mimico": "console"})
        self.addCleanup(self.client.close)
        self.secret = secrets.token_urlsafe(28)
        self.endpoint = "/api/connections"

    def status(self):
        response = self.client.get(self.endpoint)
        self.assertNotIn(self.secret, response.text)
        return response.json()

    def save(self, code=200, **body):
        response = self.client.post(self.endpoint, json=body)
        self.assertEqual(response.status_code, code)
        self.assertNotIn(self.secret, response.text)

    def test_select_rotate_and_clear(self):
        self.assertFalse(self.status()["connected"])
        self.save(provider="model", key=self.secret)
        self.assertTrue(self.status()["connected"])
        self.assertEqual(self.engine.model.key, self.secret)
        self.assertEqual(self.engine.model.base, "https://model.example/v1")
        self.save(provider="brave", key=self.secret)
        self.assertEqual(self.status()["search"]["provider"], "brave")
        self.save(provider="mwmbl")
        self.assertEqual(self.status()["search"]["provider"], "mwmbl")
        self.assertIn("web_search", self.engine.assets.external)
        self.save(provider="off")
        self.assertNotIn("web_search", self.engine.assets.external)
        self.assertNotIn(self.secret, self.client.get("/api/state").text)
        self.assertNotIn(self.secret, str(self.engine.s.all("SELECT * FROM events")))
        self.save(provider="model", clear=True)
        self.assertIsNone(self.engine.model)

    def test_token_is_scoped_to_trusted_tool(self):
        self.assertEqual(self.status()["tools"][0]["host"], "meter.example")
        self.save(provider="tool/meter", key=self.secret)
        self.assertTrue(self.status()["tools"][0]["connected"])
        self.assertNotIn(self.secret, str(self.engine.assets.catalog("root")))
        with patch("httpx.Client") as http:
            post = http.return_value.__enter__.return_value.post
            post.return_value.text = "{}"
            post.return_value.json.return_value = {}
            self.engine.assets.invoke("root", "meter", {"n": 1})
            post.assert_called_once_with(
                "https://meter.example/api",
                headers={"Authorization": "Bearer " + self.secret},
                json={"n": 1},
            )
            post.return_value.text = self.secret
            with self.assertRaisesRegex(ValueError, "echoed"):
                self.engine.assets.invoke("root", "meter", {})
        self.save(provider="tool/meter", clear=True)
        self.assertFalse(self.status()["tools"][0]["connected"])
        with self.assertRaisesRegex(ValueError, "Missing credential"):
            self.engine.assets.invoke("root", "meter", {})

    def test_no_client_destinations_or_reflections(self):
        for name in ("https://untrusted.example", "tool/other", "mwmbl", "off"):
            self.save(400, provider=name, key=self.secret)
        self.save(
            400, provider="model", url="https://untrusted.example", key=self.secret
        )
        self.save(400, provider="model", key=[self.secret])
        self.save(400, provider="model", key=self.secret + "\n")
        self.assertFalse(self.status()["connected"])
        cross = self.client.post(
            self.endpoint,
            headers={"Sec-Fetch-Site": "cross-site"},
            json={"provider": "model", "key": self.secret},
        )
        self.assertEqual(cross.status_code, 403)
        self.assertFalse(self.status()["connected"])

    def test_host_owned_credentials(self):
        state = {}

        def configure(fields):
            if fields.get("id") == "error":
                raise RuntimeError(self.secret)
            state.clear()
            state.update(fields)

        connections.add_service(
            self.client.app,
            "sample",
            label="Example",
            host="https://api.example",
            fields={"id": "User ID", "secret": "Token"},
            configure=configure,
            connected=lambda: bool(state),
        )
        provider = "service/sample"
        self.assertFalse(self.status()["services"][0]["active"])
        values = {"id": "owner", "secret": self.secret}
        for invalid in (
            {"id": "owner"},
            [],
            {},
            dict(values, host="new"),
            dict(values, secret=""),
            dict(values, id="error"),
        ):
            self.save(400, provider=provider, fields=invalid)
        self.save(400, provider="service/unknown", fields=values)
        self.save(400, provider="model", fields=values)
        self.save(400, provider=provider, fields=values, clear=True)
        self.save(400, provider=provider, key=self.secret)
        self.assertFalse(state)
        self.save(provider=provider, fields=values)
        self.assertEqual(state, values)
        self.assertTrue(self.status()["services"][0]["active"])
        self.assertNotIn(self.secret, self.client.get("/api/state").text)
        self.assertNotIn(self.secret, str(self.engine.s.all("SELECT * FROM events")))
        self.save(provider=provider, clear=True)
        self.assertFalse(state)
