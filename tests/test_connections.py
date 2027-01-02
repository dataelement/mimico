"""Credential isolation at the owner console boundary."""

import json
import os
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from console_client import admin_client

from integrations import connections, search
from integrations.vault import Vault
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
        self.client = admin_client(app, headers={"X-Mimico": "console"})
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

    def test_edit_endpoint_and_rotate_with_a_fresh_key(self):
        self.save(provider="model", key=self.secret)
        old = self.engine.model
        fields = {
            "provider": "model",
            "model": "demo/agent",
            "base": "https://second.example:8443/api/v1/",
        }
        self.save(400, **fields)
        self.assertIs(self.engine.model, old)
        other = secrets.token_urlsafe(28)
        self.save(**fields, key=other)
        self.assertEqual(
            self.status()["model"],
            {
                "id": "demo/agent",
                "base": fields["base"][:-1],
                "context_window": 128000,
                "max_tokens": 4096,
            },
        )
        self.assertEqual(self.client.get("/api/state").json()["model"], fields["model"])
        self.assertNotIn(other, self.client.get(self.endpoint).text)
        self.save(400, provider="model", key=self.secret)  # stale key-only request

        def respond(request):
            self.assertEqual(str(request.url), fields["base"] + "chat/completions")
            self.assertEqual(request.headers["Authorization"], "Bearer " + other)
            self.assertEqual(json.loads(request.content)["model"], fields["model"])
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "finish_reason": "stop",
                            "message": {"role": "assistant", "content": "ok"},
                        }
                    ]
                },
            )

        self.engine.model.transport = httpx.MockTransport(respond)
        self.assertEqual(self.engine.model([], [])["content"], "ok")
        self.save(provider="model", clear=True)
        self.assertFalse(self.status()["connected"])
        self.assertIsNone(self.engine.model)

    def test_reject_invalid_edits_without_replacing_active_model(self):
        self.save(provider="model", key=self.secret)
        old = self.engine.model
        fields = dict(
            provider="model",
            base="https://valid.example/v1",
            model="test",
            key=self.secret,
        )
        for base in (
            None,
            [],
            "",
            " ",
            "http://insecure.example",
            "http://127.0.0.1:8080",
            "https://user:pass@example.org",
            "https://@example.org",
            "https://bad.example:99999",
            "https://bad.example:-5",
            "https://bad.example/#",
            "https://bad.example/path?key=" + self.secret,
            "https://bad.example/" + self.secret,
            "https://bad.example/v1/chat/completions/",
            "https://bad.example\\other",
            "https://[",
            "https://bad host",
        ):
            self.save(400, **dict(fields, base=base))
        for model in (None, {}, "", " ", "\x00", "n" * 257, self.secret):
            self.save(400, **dict(fields, model=model))
        self.save(400, **dict(fields, provider="brave"))
        self.save(400, **dict(fields, provider="tool/meter"))
        self.save(400, **dict(fields, key="", clear=True))
        self.save(400, provider="model", key=self.secret, base=fields["base"])
        self.assertIs(self.engine.model, old)
        self.assertEqual(self.status()["model"]["base"], old.base)

    def test_empty_defaults_and_host_managed_model(self):
        for managed in (False, True):
            with (
                tempfile.TemporaryDirectory() as home,
                patch.dict(os.environ, MIMICO_MODEL="", OPENAI_BASE_URL=""),
            ):
                if managed:
                    self.save(provider="model", key=self.secret)
                model = self.engine.model
                app = create(home, model=model, extensions=[connections.register])
                with admin_client(app, headers={"X-Mimico": "console"}) as client:
                    dest = client.get(self.endpoint).json()["model"]
                    self.assertEqual(
                        dest,
                        None
                        if managed
                        else {
                            "id": "",
                            "base": "",
                            "context_window": 128000,
                            "max_tokens": 4096,
                        },
                    )
                    self.assertEqual(
                        client.post(
                            self.endpoint,
                            json={"provider": "model", "key": self.secret},
                        ).status_code,
                        400,
                    )
                    reply = client.post(
                        self.endpoint,
                        json={
                            "provider": "model",
                            "key": self.secret,
                            "base": "https://custom.example/v1",
                            "model": "new",
                        },
                    )
                    self.assertEqual(reply.status_code, 400 if managed else 200)
                    if managed:
                        self.assertIs(app.state.engine.model, model)
                    else:
                        self.assertEqual(app.state.engine.model.model, "new")

    def test_no_arbitrary_providers_or_reflections(self):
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


class ModelLimits(unittest.TestCase):
    """Use disposable connections without starting workers or a real provider."""

    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory())) / "home"
        self.home.mkdir()
        key_file = self.home.parent / "master"
        key_file.write_bytes(os.urandom(32))
        key_file.chmod(0o600)
        self.enterContext(
            patch.dict(
                os.environ,
                MIMICO_VAULT_KEY_FILE=str(key_file),
                OPENAI_BASE_URL="https://provider.example/v1",
                MIMICO_MODEL="sample",
                OPENAI_API_KEY="",
                MIMICO_GGUF="",
                MIMICO_CONTEXT_WINDOW="",
                MIMICO_MAX_TOKENS="",
                MIMICO_DATA_VOLUME="",
            )
        )
        self.enterContext(patch("mimico.engine.sandbox.available", return_value=False))
        self.secret = secrets.token_urlsafe(24)
        self.fields = {"model": "sample", "base": "https://provider.example/v1"}
        self.url = "/api/connections"

    def start(self):
        app = create(self.home, profile="mimico", extensions=[connections.register])
        self.engine = app.state.engine
        self.addCleanup(self.engine.close)
        self.client = admin_client(app, headers={"X-Mimico": "console"})
        self.addCleanup(self.client.close)

    def save(self, code=200, **body):
        reply = self.client.post(self.url, json={"provider": "model", **body})
        self.assertEqual(reply.status_code, code)
        self.assertNotIn(self.secret, reply.text)

    def test_legacy_and_updated_limits_survive_restart(self):
        Vault(self.home).save("model", {**self.fields, "key": self.secret})
        self.start()
        old = self.engine.model
        self.assertEqual((old.context_window, old.max_tokens), (128000, 4096))
        self.save(**self.fields, context_window=256000, max_tokens=8192)
        self.assertIsNot(old, self.engine.model)
        self.assertEqual(old.context_window, 128000)
        self.assertNotIn(
            self.secret.encode(), (self.home / "connections.enc").read_bytes()
        )
        self.client.close()
        self.engine.close()
        self.start()
        status = self.client.get(self.url)
        self.assertNotIn(self.secret, status.text)
        self.assertEqual(status.json()["model"]["max_tokens"], 8192)
        self.assertEqual(self.engine.model.context_window, 256000)
        self.assertEqual(self.engine.model.key, self.secret)

        def respond(req):
            payload = json.loads(req.content)
            self.assertEqual(payload["max_tokens"], 8192)
            self.assertNotIn("context_window", payload)
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "finish_reason": "stop",
                            "message": {"role": "assistant", "content": "ok"},
                        }
                    ]
                },
            )

        self.engine.model.transport = httpx.MockTransport(respond)
        self.assertEqual(self.engine.model([], [])["content"], "ok")

    def test_invalid_limits_do_not_replace_credentials_or_change_service(self):
        self.start()
        self.save(400, **self.fields, context_window=128000)
        self.save(**self.fields, key=self.secret, context_window=8192, max_tokens=4096)
        current = self.engine.model
        envelope = (self.home / "connections.enc").read_bytes()
        for invalid in (8191, 2000001, None, True, 10000.0, "80000", [], {}):
            self.save(400, **self.fields, context_window=invalid)
        for invalid in (-1, 0, 4097, False, True, "100", [], None):
            self.save(400, **self.fields, max_tokens=invalid)
        self.save(
            400,
            base="https://elsewhere.example/v1",
            model="sample",
            context_window=16384,
        )
        self.save(400, base=self.fields["base"], model="another", max_tokens=512)
        self.save(400, **self.fields, clear=True, context_window=8192)
        self.assertIs(current, self.engine.model)
        self.assertEqual((self.home / "connections.enc").read_bytes(), envelope)
        self.save(**self.fields, context_window=2_000_000)
        self.assertEqual(self.engine.model.context_window, 2_000_000)
        self.save(clear=True)
        self.save(400, **self.fields, max_tokens=2048)

    def test_host_managed_limits_are_not_browser_editable(self):
        os.environ.update(
            OPENAI_API_KEY=self.secret,
            MIMICO_CONTEXT_WINDOW="100000",
            MIMICO_MAX_TOKENS="1024",
        )
        self.start()
        current = self.engine.model
        self.assertEqual((current.context_window, current.max_tokens), (100000, 1024))
        self.save(400, **self.fields, context_window=128000)
        self.save(400, **self.fields, key=self.secret, context_window=128000)
        self.assertIs(current, self.engine.model)
