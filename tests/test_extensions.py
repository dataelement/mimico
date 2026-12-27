"""The host alone can opt into tools. No scenario automatically enters the prompt."""

import json
from tempfile import TemporaryDirectory
from unittest import TestCase

from fastapi.testclient import TestClient

from mimico.api import create
from mimico.engine import templates
from mimico.protocol import check, schema


class HostExtensionTest(TestCase):
    def test_extensions_are_opt_in(self):
        with TemporaryDirectory() as home:
            app = create(home)
            engine = app.state.engine
            try:
                self.assertEqual(engine.assets.catalog("root"), [])
                for key in (
                    "guess",
                    "news",
                    "welcome",
                    "ANNA",
                    "quant trading",
                    "社交媒体",
                ):
                    self.assertNotIn(key, json.dumps(templates(), ensure_ascii=False))
                    self.assertNotIn(key, json.dumps(schema("root", True, [])))
                self.assertFalse(hasattr(app.state, "start_page"))
                self.assertNotIn(
                    "goal", [s["function"]["name"] for s in schema("worker", True, [])]
                )
            finally:
                engine.close()

    def test_typed_tool_never_gets_an_untyped_alias_and_keeps_access_checks(self):
        with TemporaryDirectory() as home:
            app = create(home)
            engine = app.state.engine
            self.addCleanup(engine.close)
            tools = engine.assets
            tools.attach(
                "meter",
                "Read",
                lambda data: data,
                parameters={
                    "type": "object",
                    "properties": {"channel": {"type": "integer"}},
                    "required": ["channel"],
                    "additionalProperties": False,
                },
            )
            catalog = tools.catalog("root")
            specs = schema("root", False, catalog)
            with self.assertRaises(ValueError):
                check(specs, "invoke", {"name": "meter", "payload": {"channel": 1}})
            with self.assertRaises(ValueError):
                check(specs, "ext_meter", {"channel": "wrong"})
            with self.assertRaises(ValueError):
                engine.tool("other", "ext_meter", {"channel": 2}, None)
            check(specs, "ext_meter", {"channel": 2})
            self.assertEqual(
                engine.tool("root", "ext_meter", {"channel": 2}, None), {"channel": 2}
            )
            tools.attach("generic", "Flexible payload", lambda data: data)
            mixed = schema("root", False, tools.catalog("root"))
            check(mixed, "invoke", {"name": "generic", "payload": {}})
            with self.assertRaises(ValueError):
                check(mixed, "invoke", {"name": "meter", "payload": {}})

    def test_callable_uses_existing_catalog_and_access_checks(self):
        calls = []

        def register(app):
            def sensor(data):
                calls.append(data)
                return {"value": 42}

            app.state.engine.assets.attach(
                "reading", "Read an instrument", sensor, agents=["lab"]
            )

        with TemporaryDirectory() as home:
            app = create(home, extensions=[register])
            tools = app.state.engine.assets
            with TestClient(app, headers={"X-Mimico": "console"}) as client:
                state = client.get("/api/state").json()
                self.assertEqual(
                    state["environment"],
                    [{"name": "reading", "description": "Read an instrument"}],
                )
                self.assertEqual(tools.invoke("root", "reading", {}), {"value": 42})
                self.assertEqual(tools.invoke("lab", "reading", {}), {"value": 42})
                self.assertEqual(tools.catalog("other"), [])
                with self.assertRaises(ValueError):
                    tools.invoke("other", "reading", {})
                self.assertEqual(calls, [{}, {}])
                for name in ("reading", "runtime-root", "../other"):
                    with self.assertRaises(ValueError):
                        tools.attach(name, "Invalid", lambda data: {})
                with self.assertRaises(ValueError):
                    tools.install("root", "reading", "New", "Copy", "print(42)")
