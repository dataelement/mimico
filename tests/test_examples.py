"""Exercise examples via the same isolated stdin/stdout boundary as applications."""

import json
import tempfile
import unittest
from pathlib import Path

from mimico import sandbox

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class ExampleContract(unittest.TestCase):
    def test_templates(self):
        for name in ("media", "portfolio", "solar"):
            folder = EXAMPLES / name
            for key in ("title", "goal", "description", "api"):
                self.assertTrue(json.loads((folder / "meta.json").read_text())[key])
            self.assertIn("window.mimico.call(", (folder / "index.html").read_text())


@unittest.skipUnless(sandbox.available(), "requires sandbox")
class Applications(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)

    def invoke(self, name, **data):
        result = sandbox.run(
            self.work,
            "python3 -I /ro/0/backend.py",
            readonly=(EXAMPLES / name,),
            stdin=json.dumps(data),
        )
        self.assertEqual(result["code"], 0, result["stderr"])
        payload = json.loads(result["stdout"])
        self.assertTrue(payload.get("simulated") or payload.get("error"))
        return payload

    def test_media_publish_wait_read(self):
        before = self.invoke("media")
        post = dict(
            op="publish", title="太阳能发电", body="阅读曲线的三种方法", key="m1"
        )
        new = self.invoke("media", **post)
        self.assertEqual(len(new["posts"]), len(before["posts"]) + 1)
        self.assertIsNone(new["posts"][0]["reads"])
        self.assertEqual(new, self.invoke("media", **post))
        self.assertIn("error", self.invoke("media", **dict(post, body="别的稿件")))
        self.assertIn("error", self.invoke("media", op="publish", title=" ", body=" "))
        result = self.invoke("media", op="advance")
        latest = result["posts"][0]
        self.assertEqual(latest["hours"], 6)
        self.assertTrue(latest["note"])
        self.assertGreater(latest["reads"], 0)
        self.assertEqual(
            latest["engagement"],
            round((latest["likes"] + latest["comments"]) * 100 / latest["reads"], 2),
        )
        self.assertEqual(self.invoke("media"), result)

    def test_portfolio_preview_compare_and_persist(self):
        before = self.invoke("portfolio")
        equal = self.invoke("portfolio", op="preview", equity=60)
        self.assertEqual(equal["return_pct"], equal["benchmark_pct"])
        self.assertEqual(len(equal["curve"]), 91)
        self.assertEqual(self.invoke("portfolio"), before)
        bonds = self.invoke("portfolio", op="rebalance", equity=0)
        self.assertLess(bonds["drawdown_pct"], before["drawdown_pct"])
        self.assertEqual(self.invoke("portfolio"), bonds)
        self.assertIn("error", self.invoke("portfolio", op="rebalance", equity=101))

    def test_solar_energy_conservation_and_persist(self):
        base = self.invoke("solar", op="preview", capacity=0)
        default = self.invoke("solar")
        high = self.invoke("solar", op="configure", capacity=8)
        self.assertLess(high["evening_grid"], default["evening_grid"])
        self.assertLess(default["cost"], base["cost"])
        self.assertEqual(high, self.invoke("solar"))
        self.assertEqual(len(high["rows"]), 24)
        self.assertAlmostEqual(
            high["pv"] + high["grid"],
            high["load"] + high["export"] + high["rows"][-1]["stored"],
        )
        self.assertIn("error", self.invoke("solar", op="configure", capacity=-4))
