"""Exercise the editable, offline demonstration loops through the native engine."""

import tempfile
import unittest
from pathlib import Path

from mimico import sandbox
from mimico.engine import Engine


@unittest.skipUnless(sandbox.available(), "requires Bubblewrap and user namespaces")
class ExampleLoops(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.engine = Engine(Path(folder.name), model=None)
        cls.addClassCleanup(cls.engine.close)

    def run_example(self, name):
        agent = self.engine.example_run(name)["agent"]
        self.engine.cycle(agent)
        row = self.engine.s.agent(agent)
        self.assertEqual(row["status"], "idle", row["result"])
        self.assertEqual(row["turns"], 0)
        self.assertNotIn("已停止", row["result"])
        return agent, row["result"]

    def test_media_feedback_and_retry(self):
        agent, report = self.run_example("media")
        self.assertIn("读者留言", report)
        self.assertIn("互动率", report)
        first = self.engine.assets.invoke(agent, "media", {})
        self.assertEqual(len(first["posts"]), 5)
        self.assertEqual(first["posts"][0]["hours"], 6)
        self.engine.send(agent, "再次查看")
        self.engine.cycle(agent)
        self.assertEqual(self.engine.s.agent(agent)["result"], report)
        self.assertEqual(self.engine.assets.invoke(agent, "media", {}), first)

    def test_portfolio(self):
        agent, report = self.run_example("portfolio")
        self.assertIn("股债 40/60", report)
        self.assertIn("股债 75/25", report)
        self.assertIn("最大回撤", report)
        self.assertEqual(self.engine.assets.invoke(agent, "portfolio", {})["saved"], 75)

    def test_solar(self):
        agent, report = self.run_example("solar")
        self.assertIn("推荐 8 kWh", report)
        self.assertIn("0 kWh", report)
        self.assertIn("4 kWh", report)
        self.assertEqual(self.engine.assets.invoke(agent, "solar", {})["saved"], 4)

    def test_missing_receipt_stops_instead_of_retrying(self):
        for name in ("media", "solar", "portfolio"):
            source = (
                Path(__file__).resolve().parents[1] / "examples" / name / "workflow.py"
            ).read_text()
            with tempfile.TemporaryDirectory() as work:
                reply = self.engine.assets._run(
                    Path(work),
                    source,
                    {
                        "phase": "receipt",
                        "state": {},
                        "messages": [{"content": '{"error":"missing"}'}],
                    },
                )
            self.assertEqual(reply["action"], "rest")
            self.assertIn("missing", reply["text"])
