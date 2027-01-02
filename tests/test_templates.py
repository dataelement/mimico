"""Template contracts, old checkpoints, and manually launched offline examples."""

import os
import sqlite3
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from console_client import admin_client

from mimico import protocol, sandbox
from mimico.api import create
from mimico.engine import Engine, templates


class TemplateContract(unittest.TestCase):
    def test_spawn_schema_and_legacy_arguments(self):
        self.assertTrue({"default", "minimal", "team", "clm"} <= templates().keys())
        team = protocol.schema("root", True, [])
        fields = next(
            row["function"]["parameters"]["properties"]
            for row in team
            if row["function"]["name"] == "spawn"
        )
        self.assertIn("template", fields)
        self.assertNotIn("seed", fields)
        args = {"name": "Worker", "task": "test", "runtime": "native"}
        protocol.check(team, "spawn", dict(args, template="team"))
        protocol.check(team, "spawn", dict(args, seed="team"))
        with self.assertRaises(ValueError):
            protocol.check(team, "spawn", dict(args, seed="clm", template="team"))
        with self.assertRaises(ValueError):
            protocol.check(team, "spawn", dict(args, sample="media"))
        with self.assertRaises(ValueError):
            protocol.check(protocol.schema("root", False, []), "spawn", args)


@unittest.skipUnless(sandbox.available(), "requires Linux bwrap sandbox")
class TemplateCompatibility(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        env = patch.dict(
            os.environ,
            MIMICO_TEMPLATE="default",
            MIMICO_SEED="minimal",
            MIMICO_HARNESS="0",
            MIMICO_MAX_AGENTS="10",
            MIMICO_TURNS="12",
        )
        env.start()
        self.addCleanup(env.stop)

    def client(self):
        app = create(self.home, model=object())
        self.engine = app.state.engine
        self.addCleanup(self.engine.close)
        client = admin_client(app, headers={"X-Mimico": "console"})
        self.addCleanup(client.close)
        return client

    def test_feedback_returns_the_persisted_event(self):
        client = self.client()
        receipt = client.post(
            "/api/action/feedback", json={"text": "Review this chart"}
        ).json()
        self.assertTrue(receipt["queued"])
        event = client.get(f"/api/events/{receipt['event_id']}").json()
        self.assertEqual(
            (event["kind"], event["text"]), ("feedback", "Review this chart")
        )

    def test_spawns_and_existing_agent_survive_restart(self):
        client = self.client()
        state = client.get("/api/state").json()
        self.assertEqual(state["agents"][0]["template"], "default")
        self.assertIn("minimal", state["templates"])
        child = {"name": "Reviewer", "text": "Review a note"}
        for key in ("seed", "template"):
            got = client.post("/api/action/spawn", json=dict(child, **{key: "team"}))
            got.raise_for_status()
        py_child = self.engine.spawn("Analyst", "test", seed="clm")["agent"]
        self.engine.close()
        with sqlite3.connect(self.home / "mimico.sqlite") as db:
            db.execute("UPDATE agents SET seed='minimal' WHERE id=?", (py_child,))
        client = self.client()
        state = client.get("/api/state").json()
        self.assertEqual(
            [a["template"] for a in state["agents"]],
            ["default", "team", "team", "minimal"],
        )

    def test_legacy_loop_spawn_argument_accepted_by_engine(self):
        engine = Engine(self.home, seed="default")
        self.addCleanup(engine.close)
        legacy = {
            "action": "tool",
            "name": "spawn",
            "args": {
                "name": "Legacy",
                "runtime": "native",
                "task": "test",
                "seed": "team",
            },
        }
        code = (
            "import json,sys\np=json.load(sys.stdin)\n"
            f"print(json.dumps({legacy!r} if p['phase']=='wake' else "
            "{'action':'rest','text':'done'}))"
        )
        engine.assets.install("root", "runtime-root", "Legacy", "test", code, "runtime")
        engine.send("root", "run")
        engine.cycle("root")
        children = engine.s.all("SELECT id FROM agents WHERE parent='root'")
        self.assertEqual(len(children), 1)
        self.assertEqual(engine.s.agent(children[0]["id"])["template"], "team")

    def test_legacy_config_and_minimal_manual_workflow(self):
        del os.environ["MIMICO_TEMPLATE"]
        client = self.client()
        self.assertEqual(
            client.get("/api/state").json()["agents"][0]["template"], "minimal"
        )
        denied = client.post("/api/action/spawn", json={"name": "Test", "text": "Test"})
        self.assertEqual(denied.status_code, 400)
        result = client.post("/api/action/workflow", json={"name": "solar"})
        result.raise_for_status()
        aid = result.json()["agent"]
        self.engine.cycle(aid)
        child = self.engine.s.agent(aid)
        self.assertEqual(child["status"], "idle")
        self.assertIn("推荐", child["result"])
        self.assertEqual(child["turns"], 0)
        self.assertEqual(self.engine.s.agent("root")["status"], "idle")
