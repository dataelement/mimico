"""Bundled workflows in a DSH home, without starting a model or the scheduler."""

import sqlite3
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient

from mimico import dsh, sandbox
from mimico.api import create
from mimico.engine import Engine
from mimico.examples import LIBRARY, bundle
from mimico.store import Store


@unittest.skipUnless(sandbox.available(), "requires Linux bwrap sandbox")
class ExampleIsolation(unittest.TestCase):
    def setUp(self):
        home = TemporaryDirectory()
        self.addCleanup(home.cleanup)
        app = create(home.name, model=object(), profile="mimico")
        self.engine = app.state.engine
        self.addCleanup(self.engine.close)
        self.assets = self.engine.assets
        self.client = TestClient(app, headers={"X-Mimico": "console"})
        self.addCleanup(self.client.close)

    def goal(self, **data):
        response = self.client.post("/api/action/goal", json=data)
        response.raise_for_status()
        return response.json()

    def names(self, actor):
        return {item["name"] for item in self.assets.catalog(actor)}

    def user_app(self, name):
        # Detect a misdirected write even if the workflow rejects the receipt.
        code = """import json, sys
from pathlib import Path
marker = Path("published")
if json.load(sys.stdin).get("op") == "publish":
    marker.touch()
print(json.dumps({"published": marker.exists()}))
"""
        return self.assets.install(
            "root", name, "User app", "Private app", code, "app", "<p>Custom</p>"
        )["version"]

    def test_same_name_and_wildcard_grants_do_not_redirect_a_workflow(self):
        private = self.user_app("media")
        self.assets.share("root", "media", "*")
        self.assets.install("root", "private_tool", "Tool", "Private", "print(42)")
        self.assets.share("root", "private_tool", "*")
        handler = Mock(return_value={})
        self.assets.attach("remote", "Remote", handler, agents=("*",))

        demo = self.assets.example("media")
        self.assertNotEqual(demo["name"], "media")
        self.assertEqual(self.assets.example("media")["version"], demo["version"])
        aid = self.engine.example_run("media")["agent"]
        self.engine.cycle(aid)
        self.assertTrue(self.assets.invoke(aid, "media", {})["simulated"])
        self.assertEqual(self.assets.live("media")["id"], private)
        self.assertEqual(
            self.assets.invoke_version("media", private, {}), {"published": False}
        )
        for name in ("private_tool", "remote"):
            with self.subTest(name=name):
                self.assertNotIn(name, self.names(aid))
                with self.assertRaises((ValueError, KeyError)):
                    self.assets.invoke(aid, name, {})
        handler.assert_not_called()

    def test_sample_rechecks_provenance_after_a_custom_update(self):
        demo = self.assets.example("solar")
        name = demo["name"]
        aid = self.engine.example_run("solar")["agent"]
        self.assertEqual(self.assets.live(name)["example_id"], "solar")
        self.assertTrue(self.assets.invoke(aid, "solar", {})["simulated"])

        custom = self.user_app(name)
        self.assertIsNone(self.assets.live(name)["example_id"])
        for alias in {"solar", name}:
            with self.subTest(alias=alias), self.assertRaises((ValueError, KeyError)):
                self.assets.invoke(aid, alias, {"op": "publish"})
        self.assertFalse(self.assets.invoke_version(name, custom, {})["published"])

    def test_demos_and_real_agents_have_separate_capacity(self):
        self.engine.max_agents = 2  # root and one regular agent
        demo = self.engine.example_run("solar")["agent"]
        self.engine.cycle(demo)
        child = self.engine.spawn("Analyst", "Review a report")["agent"]
        self.engine.example_run("portfolio")
        with self.assertRaises(ValueError):
            self.engine.spawn("Extra", "Over quota")
        visible = self.engine.tool("root", "agents", {}, None)
        self.assertEqual({a["id"] for a in visible}, {"root", child})

    def test_only_explicit_active_goals_expose_demo_descriptions_to_dsh(self):
        demo = self.assets.example("portfolio")
        name = demo["name"]
        other = self.assets.example("solar")["name"]
        description = self.assets.live(name)["description"]
        hidden = self.assets.live(other)["description"]
        self.assertTrue(
            self.assets.invoke_version(name, demo["version"], {})["simulated"]
        )

        def assert_visibility(visible):
            self.assertEqual(name in self.names("root"), visible)
            self.assertNotIn(other, self.names("root"))
            prompt = "\n".join(
                item["function"]["description"]
                for item in dsh.schema(self.engine, "root")
            )
            self.assertEqual(description in prompt, visible)
            self.assertNotIn(hidden, prompt)

        assert_visibility(False)
        examples = self.client.get("/api/state").json()["examples"]
        title = next(e["goal"] for e in examples if e["id"] == "portfolio")
        self.goal(text=title)  # Even an exact title match is not an explicit link.
        assert_visibility(False)
        gid = self.goal(text="Compare two allocations", name="portfolio")["id"]
        assert_visibility(True)
        for status, visible in (("paused", False), ("active", True), ("done", False)):
            with self.subTest(status=status):
                self.goal(id=gid, status=status)
                assert_visibility(visible)

    def test_same_name_host_service_is_never_called(self):
        handler = Mock(side_effect=AssertionError)
        self.assets.attach("media", "External publisher", handler, agents=("*",))
        self.user_app("demo-media")
        actor = self.engine.example_run("media")["agent"]
        self.engine.cycle(actor)
        self.assertEqual(self.engine.s.agent(actor)["status"], "idle")
        self.assertTrue(self.assets.invoke(actor, "media", {})["simulated"])
        self.assertNotIn(
            self.assets.bound_example(actor)["name"], ("media", "demo-media")
        )
        self.assertEqual(self.engine.example_run("media")["agent"], actor)
        handler.assert_not_called()


class LegacyUpgrade(unittest.TestCase):
    def test_sleeping_home_survives_migration_without_adopting_custom_versions(self):
        with TemporaryDirectory() as home:
            store = Store(home)
            meta, code, html = bundle(LIBRARY / "solar")
            with sqlite3.connect(store.path) as db:
                # Recreate the previous schema and a sleeping DSH session.
                db.executescript("""
                    ALTER TABLE agents DROP COLUMN example_version;
                    ALTER TABLE goals DROP COLUMN example_version;
                    ALTER TABLE versions DROP COLUMN example_id;
                    INSERT INTO agents(id,name,runtime,status,due,reason,checkpoint)
                    VALUES('root','Root','dsh','sleeping',2000000000,'check','{"session":"root"}');
                    INSERT INTO goals(title,status) VALUES('Previous','done'),('Current','active');
                """)
                for active, page in enumerate([html, html + "<!-- edited -->"]):
                    db.execute(
                        """INSERT INTO versions(name,owner,kind,title,description,code,html,active)
                        VALUES('solar','root','app',?,?,?,?,?)""",
                        (meta["title"], meta["api"], code, page, active),
                    )
            for _ in range(2):
                engine = Engine(home, profile="auto")
                try:
                    a = store.agent("root")
                    self.assertEqual(
                        (a["runtime"], a["status"], a["due"]),
                        ("dsh", "sleeping", 2000000000),
                    )
                    self.assertEqual(a["checkpoint"], '{"session":"root"}')
                    self.assertEqual(
                        store.all("SELECT id FROM goals WHERE status='active'"),
                        [{"id": 2}],
                    )
                    self.assertIsNone(engine.assets.live("solar")["example_id"])
                    self.assertEqual(
                        store.one("SELECT example_id FROM versions WHERE id=1")[
                            "example_id"
                        ],
                        "solar",
                    )
                    self.assertEqual(
                        [c["name"] for c in engine.assets.catalog("root")], ["solar"]
                    )
                    with (
                        patch("mimico.engine.time.time", return_value=1999999999),
                        patch.object(engine.pool, "submit") as submit,
                    ):
                        engine.tick()
                        submit.assert_not_called()
                finally:
                    engine.close()
