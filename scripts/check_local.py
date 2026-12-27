"""Run four short goals on a real local model in a disposable instance."""

import argparse
import sys
import tempfile
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from mimico.engine import Engine
from mimico.providers import LocalModel


def check(engine):
    engine.limit = 4
    for text, expect in (
        ("调用 bash 工具执行 pwd。", ("/work",)),
        ("用英文翻译「早上好」，只回复译文。", ("good morning",)),
        ("列出三种可再生能源。只用中文输出三个词。", ("太阳能", "风能", "水能")),
        ("圆周率保留两位小数是多少？只回复数字。", ("3.14",)),
    ):
        start = time.time()
        gid = engine.goal(title=text)["id"]
        engine.cycle("root")
        agent = engine.s.agent("root")
        result = agent["result"]
        print(f"{text}  {result}  ({time.time() - start:.1f}s)", flush=True)
        assert agent["status"] == "idle", agent["status"]
        assert all(s in result.lower() for s in expect), result
        assert (
            engine.s.one("SELECT result FROM goals WHERE id=?", gid)["result"] == result
        )
        if "/work" in expect:
            receipt = engine.s.one(
                "SELECT detail FROM events WHERE kind='tool' AND text='bash' AND ts>=?",
                start,
            )
            assert "/work" in receipt["detail"], receipt
        engine.goal(id=gid)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("gguf", type=Path)
    p.add_argument("--examples", action="store_true")
    args = p.parse_args()
    with tempfile.TemporaryDirectory() as d:
        e = Engine(d, LocalModel(args.gguf.resolve()))
        try:
            if args.examples:
                for name in ("media", "portfolio", "solar"):
                    e.assets.example(name)
            check(e)
        finally:
            e.close()
