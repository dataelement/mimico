"""All credentials in this suite are generated locally. No network requests."""

import json
import os
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

from integrations import connections, search
from integrations.vault import Vault
from mimico.api import create


class OwnerVault(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name) / "home"
        self.home.mkdir()
        self.file = self.home / "connections.enc"
        self.master = self.home.parent / "master"
        self.master.write_bytes(secrets.token_bytes(32))
        self.master.chmod(0o600)
        env = patch.dict(
            os.environ,
            MIMICO_VAULT_KEY_FILE=str(self.master),
            MIMICO_MODEL="demo",
            OPENAI_BASE_URL="https://default.example/v1",
            MIMICO_SEARXNG_URL="",
            OPENAI_API_KEY="",
            MIMICO_GGUF="",
            MIMICO_TEST_TOOL_TOKEN="",
        )
        env.start()
        self.addCleanup(env.stop)
        self.secret = secrets.token_urlsafe(24)
        self.tool = {
            "name": "meter",
            "description": "test",
            "url": "https://tool.example/read",
            "token_env": "MIMICO_TEST_TOOL_TOKEN",
        }
        self.host = "https://service.example/api"
        self.service = {}
        self.client = None
        self.addCleanup(self.stop)

    def attach(self, app):
        def save(data):
            if data.get("id") == "invalid":
                raise ValueError(self.secret)
            self.service.clear()
            self.service.update(data)

        connections.add_service(
            app,
            "sample",
            host=self.host,
            label="Sample",
            fields={"id": "Id", "token": "Token"},
            configure=save,
            connected=lambda: bool(self.service),
        )

    def stop(self):
        if self.client:
            self.client.close()
            self.engine.close()
            self.client = None

    def start(self, *, late=False):
        self.stop()
        self.service.clear()
        (self.home / "environment.json").write_text(json.dumps([self.tool]))
        extensions = [connections.register, search.register]
        if not late:
            extensions.append(self.attach)
        self.app = create(self.home, extensions=extensions, profile="mimico")
        self.engine = self.app.state.engine
        self.client = TestClient(self.app, headers={"X-Mimico": "console"})
        if late:
            self.attach(self.app)

    def save(self, provider, code=200, **body):
        r = self.client.post("/api/connections", json=dict(provider=provider, **body))
        self.assertNotIn(self.secret, r.text)
        self.assertEqual(r.status_code, code)

    def all_providers(self):
        self.save(
            "model", base="https://selected.example/v1", model="custom", key=self.secret
        )
        self.save("brave", key=self.secret)
        self.save("tool/meter", key=self.secret)
        self.save("service/sample", fields={"id": "owner", "token": self.secret})

    def status(self):
        r = self.client.get("/api/connections")
        self.assertEqual(r.status_code, 200)
        self.assertNotIn(self.secret, r.text)
        self.assertNotIn(self.secret, self.client.get("/api/state").text)
        return r.json()

    def test_restore_rotate_and_remove_before_scheduler_starts(self):
        self.start()
        self.assertTrue(self.status()["persistent"])
        self.all_providers()
        self.assertEqual(self.file.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(b"selected.example", self.file.read_bytes())
        for path in self.home.rglob("*"):
            if path.is_file():
                self.assertNotIn(self.secret.encode(), path.read_bytes())
                self.assertNotIn(self.master.read_bytes(), path.read_bytes())
        self.start(late=True)
        self.assertEqual(self.engine.model.key, self.secret)
        self.assertEqual(self.engine.model.model, "custom")
        self.assertEqual(self.engine.model.base, "https://selected.example/v1")
        self.assertEqual(self.status()["search"]["provider"], "brave")
        self.assertEqual(self.app.state.web_search._key, self.secret)
        self.assertEqual(self.engine.assets.bearer_tokens["meter"], self.secret)
        self.assertEqual(self.service["token"], self.secret)
        self.save("model", 400, key=self.secret)  # a stale tab using host defaults
        other = secrets.token_urlsafe(25)
        self.save("model", model="other", base="https://other.example/v1", key=other)
        self.save("tavily", key=other)
        self.save("tool/meter", key=other)
        self.save("service/sample", fields={"id": "new", "token": other})
        self.start()
        self.assertEqual(self.engine.model.key, other)
        self.assertEqual(self.engine.model.model, "other")
        self.assertEqual(self.engine.model.base, "https://other.example/v1")
        self.assertEqual(self.status()["search"]["provider"], "tavily")
        self.assertEqual(self.app.state.web_search._key, other)
        self.assertEqual(self.engine.assets.bearer_tokens["meter"], other)
        self.assertEqual(self.service["token"], other)
        for name in ("model", "tool/meter", "service/sample"):
            self.save(name, clear=True)
        self.save("off")
        self.start()
        self.assertIsNone(self.engine.model)
        self.assertFalse(self.service)
        self.assertFalse(self.engine.assets.bearer_tokens)
        self.assertFalse(self.status()["search"]["enabled"])
        vault = Vault(self.home)
        self.assertFalse(vault.get("search")["key"])
        for name in ("model", "tool/meter", "service/sample"):
            self.assertIsNone(vault.get(name))

    def test_no_key_file_for_fresh_home_keeps_process_only_mode(self):
        del os.environ["MIMICO_VAULT_KEY_FILE"]
        self.start()
        self.assertFalse(self.status()["persistent"])
        self.all_providers()
        self.assertFalse(self.file.exists())
        self.start()
        self.assertFalse(self.service)
        self.assertIsNone(self.engine.model)
        self.assertFalse(self.engine.assets.bearer_tokens)
        self.assertFalse(self.status()["search"]["enabled"])

    def test_do_not_restore_to_new_url_or_override_host(self):
        self.start()
        self.all_providers()
        self.host += "/different"
        self.tool["url"] += "/different"
        self.start()
        self.assertFalse(self.status()["tools"][0]["connected"])
        self.assertFalse(self.service)
        self.tool["url"] = "https://tool.example/read"
        os.environ.update(OPENAI_API_KEY="admin", MIMICO_TEST_TOOL_TOKEN="admin")
        self.start()
        self.assertEqual(self.engine.model.key, "admin")
        self.assertIsNone(self.status()["model"])
        self.assertFalse(self.status()["tools"])
        self.assertFalse(self.engine.assets.bearer_tokens)
        self.save("model", 400, key=self.secret)
        self.save("tool/meter", 400, key=self.secret)

    def test_user_search_preferences_never_follow_changed_private_endpoint(self):
        os.environ["MIMICO_SEARXNG_URL"] = "https://private.example"
        self.start()
        self.save("searxng")
        del os.environ["MIMICO_SEARXNG_URL"]
        self.start()
        self.assertFalse(self.status()["search"]["enabled"])
        os.environ["MIMICO_SEARXNG_URL"] = "https://new.example"
        self.start()
        self.assertFalse(self.status()["search"]["enabled"])
        self.save("brave", key=self.secret)
        self.save("off")
        self.start()
        self.assertFalse(self.status()["search"]["enabled"])

    def test_bad_or_missing_key_and_corruption_do_not_overwrite_ciphertext(self):
        self.start()
        self.save("model", key=self.secret)
        self.stop()
        initial = self.file.read_bytes()
        key = self.master.read_bytes()
        for content in (secrets.token_bytes(32), key[:16], key + b"\n"):
            self.master.write_bytes(content)
            with self.assertRaisesRegex(RuntimeError, "Cannot open owner connections"):
                self.start()
            self.assertEqual(self.file.read_bytes(), initial)
        self.master.write_bytes(key)
        with (
            patch.dict(os.environ, MIMICO_VAULT_KEY_FILE=""),
            self.assertRaises(RuntimeError),
        ):
            self.start()
        self.file.write_bytes(initial[:-1] + bytes([initial[-1] ^ 1]))
        with self.assertRaises(RuntimeError) as failure:
            self.start()
        self.assertNotIn(self.secret, str(failure.exception))
        self.file.write_bytes(initial)
        self.start()
        self.assertEqual(self.secret, self.engine.model.key)

    def test_refuse_unprotected_keys_and_symlinks(self):
        self.master.chmod(0o644)
        with self.assertRaises(RuntimeError):
            self.start()
        self.master.chmod(0o600)
        inner = self.home / "key"
        self.master.rename(inner)
        self.master.symlink_to(inner)
        with self.assertRaises(RuntimeError):
            self.start()
        os.environ["MIMICO_VAULT_KEY_FILE"] = str(inner)
        with self.assertRaises(RuntimeError):
            self.start()

    def test_validation_and_disk_failure_leave_active_connections_unchanged(self):
        self.start()
        self.all_providers()
        initial = self.file.read_bytes()
        self.save("service/sample", 400, fields={"id": "invalid", "token": self.secret})
        self.save("brave", 400, key="tiny")
        self.save("not-registered", 400, key=self.secret)
        with patch("integrations.vault.os.replace", side_effect=OSError(self.secret)):
            for name in ("model", "tool/meter", "service/sample"):
                self.save(name, 503, clear=True)
            self.save("off", 503)
        self.assertEqual(self.file.read_bytes(), initial)
        self.assertEqual(self.service["token"], self.secret)
        self.assertEqual(self.engine.model.key, self.secret)
        self.assertEqual(self.engine.assets.bearer_tokens["meter"], self.secret)
        self.assertEqual(self.app.state.web_search._key, self.secret)
