"""Owner approvals for sharing credentials between fixed HTTPS operations."""

import json
import os
import secrets
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from console_client import admin_client

from integrations import connections
from integrations.vault import Vault
from mimico import egress
from mimico.api import create

HOST = "data.example.org"
HEADERS = {"key_id": "EXAMPLE-API-KEY-ID", "secret": "EXAMPLE-API-SECRET-KEY"}
RAW = [{"header": h.lower(), "scheme": "raw"} for h in reversed(HEADERS.values())]
MIXED = [
    {"header": "Authorization", "scheme": "bearer"},
    {"header": "X-Api-Key", "scheme": "raw"},
]


class CredentialReuse(unittest.TestCase):
    def setUp(self):
        folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.home = folder / "state"
        key = folder / "key"
        key.write_bytes(secrets.token_bytes(32))
        key.chmod(0o600)
        self.enterContext(
            patch.dict(
                os.environ,
                MIMICO_VAULT_KEY_FILE=str(key),
                MIMICO_NETWORK="public",
                MIMICO_DATA_VOLUME="",
                OPENAI_API_KEY="",
                MIMICO_GGUF="",
            )
        )
        self.enterContext(patch("mimico.engine.sandbox.available", return_value=False))
        self.transport = self.enterContext(
            patch.object(egress, "PublicHTTPSConnection")
        )
        self.request = self.transport.return_value.request
        self.reply = self.transport.return_value.getresponse.return_value
        self.reply.status = 200
        self.reply.read.return_value = b'{"count":5}'
        self.fields = {f["header"]: secrets.token_urlsafe(24) for f in MIXED}
        self.keys = {k: secrets.token_urlsafe(24) for k in HEADERS}
        self.rotated = secrets.token_urlsafe(24)
        self.secrets = [*self.fields.values(), *self.keys.values(), self.rotated]
        self.start()
        self.addCleanup(self.stop)

    def start(self, *extensions):
        app = create(
            self.home, profile="mimico", extensions=[*extensions, connections.register]
        )
        self.engine = app.state.engine
        self.client = admin_client(app, headers={"X-Mimico": "console"})

    def stop(self):
        self.client.close()
        self.engine.close()

    def restart(self, *extensions):
        self.stop()
        self.start(*extensions)

    def service(self, app, name="reports", *, allow=True, host_connected=False):
        active = {}

        def configure(values):
            active.clear()
            active.update(values)

        connections.add_service(
            app,
            name,
            label="Reports",
            host="https://" + HOST,
            fields={"key_id": "Key", "secret": "Secret"},
            configure=configure,
            connected=lambda: host_connected or bool(active),
            **({"reuse": {"host": HOST, "headers": HEADERS}} if allow else {}),
        )

    def private(self, result):
        for value in self.secrets:
            self.assertNotIn(value, str(result))

    def propose(self, name, *, host=HOST, fields=MIXED, method="GET"):
        spec = {
            "name": name,
            "title": name,
            "description": "Read data",
            "fields": fields,
            "method": method,
            "url": f"https://{host}/v1/{name}",
        }
        self.assertFalse(
            self.engine.assets.invoke("root", "create_http_tool", spec)["connected"]
        )

    def invoke(self, name):
        result = self.engine.assets.invoke("root", name, {})
        self.private(result)
        return result

    def card(self, name):
        response = self.client.get("/api/state")
        self.assertEqual(response.status_code, 200)
        self.private(response.text)
        return next(c for c in response.json()["tool_connections"] if c["name"] == name)

    def sources(self, name):
        return {s["id"]: s for s in self.card(name).get("credential_sources", [])}

    def save(self, name, *, status=200, **body):
        if name.startswith("service/"):
            path = "/api/connections"
            body["provider"] = name
        else:
            path = "/api/tool-connections/" + name
            body.setdefault("revision", self.card(name)["revision"])
        response = self.client.post(path, json=body)
        self.private(response.text)
        self.assertIn(
            response.status_code, (status,) if isinstance(status, int) else status
        )

    def approve(self, name, source):
        selected = self.sources(name)[source]
        self.assertEqual(set(selected), {"id", "revision", "label"})
        self.save(name, reuse=source, source_revision=selected["revision"])
        card = self.card(name)
        self.assertTrue(card["connected"])
        self.assertEqual(
            card["credential_source"], {"id": source, "label": selected["label"]}
        )

    def pair(self):
        self.propose("report")
        self.propose("summary")
        self.save("report", fields=self.fields)
        self.approve("summary", "tool/report")

    def test_tool_approval_is_per_operation_and_survives_restart(self):
        # The dependent may appear before the source in storage order.
        self.propose(
            "summary",
            fields=[{**f, "header": f["header"].lower()} for f in reversed(MIXED)],
        )
        self.propose("report")
        self.propose("detail")
        self.save("report", fields=self.fields)
        self.assertTrue(self.invoke("summary")["connection_required"])
        self.transport.assert_not_called()
        self.approve("summary", "tool/report")
        self.assertEqual(self.card("report")["dependents"], ["summary"])
        self.restart()
        self.assertTrue(self.invoke("detail")["connection_required"])
        self.assertEqual(self.invoke("summary"), {"status": 200, "data": {"count": 5}})
        self.transport.assert_called_once_with(HOST, timeout=15)
        self.assertEqual(self.request.call_args.args, ("GET", "/v1/summary"))
        headers = self.request.call_args.kwargs["headers"]
        self.assertEqual(
            headers["authorization"], "Bearer " + self.fields["Authorization"]
        )
        self.assertEqual(headers["x-api-key"], self.fields["X-Api-Key"])
        self.reply.read.return_value = json.dumps(self.fields).encode()
        self.assertIn("withheld", self.invoke("summary")["error"])
        self.private(self.engine.s.all("SELECT * FROM events"))
        self.private(self.engine.s.all("SELECT * FROM inbox"))
        self.private(self.engine.s.setting("http_tools"))
        self.private(Vault(self.home).get("http_tool/summary"))
        self.approve("detail", "tool/report")
        self.save("summary", clear=True)
        self.restart()
        self.assertFalse(self.card("summary")["connected"])
        self.assertEqual(self.card("report")["dependents"], ["detail"])
        self.assertTrue(self.card("detail")["connected"])
        self.assertTrue(self.card("report")["connected"])

    def test_forged_approval_cannot_change_host_headers_or_chain(self):
        self.pair()
        self.propose("detail")
        source = self.sources("detail")
        self.assertEqual(set(source), {"tool/report"})
        revision = source["tool/report"]["revision"]
        self.save(
            "detail",
            reuse="tool/report",
            source_revision=revision,
            revision="outdated-card",
            status=409,
        )
        self.save(
            "detail",
            reuse="tool/summary",
            source_revision=self.card("summary")["revision"],
            status=(400, 409),
        )
        self.save("detail", reuse="tool/report", status=(400, 409))
        for name, options in (
            ("other", {"host": "sub." + HOST}),
            ("partial", {"fields": MIXED[:1]}),
            ("extra", {"fields": MIXED + RAW}),
            ("different", {"fields": RAW}),
        ):
            with self.subTest(name=name):
                self.propose(name, **options)
                self.assertEqual(self.sources(name), {})
                self.save(
                    name,
                    reuse="tool/report",
                    source_revision=revision,
                    status=(400, 409),
                )
                self.assertTrue(self.invoke(name)["connection_required"])
        self.transport.assert_not_called()

    def test_tool_rotation_and_revocation_require_fresh_approval(self):
        self.pair()
        self.propose("detail")
        stale = self.sources("detail")["tool/report"]["revision"]
        self.save("report", fields={**self.fields, "X-Api-Key": self.rotated})
        self.save("detail", reuse="tool/report", source_revision=stale, status=409)
        self.assertTrue(self.invoke("summary")["connection_required"])
        self.approve("summary", "tool/report")
        self.save("report", clear=True)
        self.assertTrue(self.invoke("summary")["connection_required"])
        self.restart()
        self.save("report", fields=self.fields)
        self.assertTrue(self.invoke("summary")["connection_required"])
        self.transport.assert_not_called()

    def test_memory_only_service_reuse_expires_on_restart(self):
        self.home = self.home.parent / "transient"
        with patch.dict(os.environ, MIMICO_VAULT_KEY_FILE=""):
            self.restart(self.service)
            self.save("service/reports", fields=self.keys)
            self.propose("summary", fields=RAW)
            self.approve("summary", "service/reports")
            self.assertFalse(self.card("summary")["persistent"])
            self.assertEqual(self.invoke("summary")["status"], 200)
            self.restart(self.service)
            self.assertEqual(self.sources("summary"), {})
            self.assertTrue(self.invoke("summary")["connection_required"])
            self.assertFalse((self.home / "connections.enc").exists())

    def test_401_suspends_only_the_rejected_operation_without_replay(self):
        self.pair()
        self.reply.status = 401
        self.assertEqual(self.invoke("summary")["status"], 401)
        self.assertTrue(self.invoke("summary")["connection_required"])
        self.request.assert_called_once()
        self.reply.read.assert_not_called()
        self.restart()
        self.assertTrue(self.card("summary")["requested"])
        self.assertFalse(self.card("summary")["connected"])
        self.assertTrue(self.card("report")["connected"])

    def test_changed_path_cannot_reuse_an_old_approval_after_restart(self):
        self.pair()
        rows = self.engine.s.setting("http_tools")
        rows["summary"]["spec"]["url"] = f"https://{HOST}/v1/other"
        self.engine.s.set("http_tools", rows)
        self.restart()
        self.assertTrue(self.card("report")["connected"])
        self.assertTrue(self.invoke("summary")["connection_required"])
        self.transport.assert_not_called()

    def test_service_requires_explicit_export_and_exact_get_target(self):
        self.service(self.client.app, "private", allow=False)
        self.save("service/private", fields=self.keys)
        self.propose("summary", fields=RAW)
        self.assertEqual(self.sources("summary"), {})
        self.service(self.client.app)
        self.save("service/reports", fields=self.keys)
        metadata = self.client.get("/api/connections").text
        self.private(metadata)
        for header in HEADERS.values():
            self.assertNotIn(header, metadata)
        source = self.sources("summary")
        self.assertEqual(set(source), {"service/reports"})
        revision = source["service/reports"]["revision"]
        self.save(
            "summary",
            reuse="service/private",
            source_revision=revision,
            status=(400, 409),
        )
        for name, options in (
            ("write", {"method": "POST"}),
            ("other", {"host": "api.example.org"}),
            ("partial", {"fields": RAW[:1]}),
        ):
            with self.subTest(name=name):
                self.propose(name, **{"fields": RAW, **options})
                self.assertEqual(self.sources(name), {})
                self.save(
                    name,
                    reuse="service/reports",
                    source_revision=revision,
                    status=(400, 409),
                )
        self.approve("summary", "service/reports")
        self.restart(self.service)
        self.assertEqual(self.invoke("summary")["status"], 200)
        headers = self.request.call_args.kwargs["headers"]
        for key, header in HEADERS.items():
            self.assertEqual(headers[header.lower()], self.keys[key])
        self.private(Vault(self.home).get("http_tool/summary"))
        self.restart(lambda app: self.service(app, allow=False))
        self.assertTrue(self.invoke("summary")["connection_required"])
        self.request.assert_called_once()

    def test_service_rotation_and_revocation_invalidate_old_choices(self):
        self.service(self.client.app)
        self.propose("summary", fields=RAW)
        self.save("service/reports", fields=self.keys)
        stale = self.sources("summary")["service/reports"]["revision"]
        self.approve("summary", "service/reports")
        self.save("service/reports", fields={**self.keys, "secret": self.rotated})
        self.assertTrue(self.invoke("summary")["connection_required"])
        self.save("summary", reuse="service/reports", source_revision=stale, status=409)
        self.approve("summary", "service/reports")
        self.save("service/reports", clear=True)
        self.assertTrue(self.invoke("summary")["connection_required"])
        self.assertEqual(self.sources("summary"), {})
        self.restart(self.service)
        self.assertTrue(self.invoke("summary")["connection_required"])
        self.transport.assert_not_called()

    def test_host_supplied_service_cannot_authorize_from_an_old_vault_entry(self):
        self.service(self.client.app)
        self.save("service/reports", fields=self.keys)
        self.propose("summary", fields=RAW)
        self.approve("summary", "service/reports")
        self.restart(lambda app: self.service(app, host_connected=True))
        service = self.client.get("/api/connections").json()["services"][0]
        self.assertTrue(service["active"])
        self.assertTrue(self.invoke("summary")["connection_required"])
        self.propose("detail", fields=RAW)
        self.assertEqual(self.sources("detail"), {})
        self.transport.assert_not_called()
