"""Offline library. Only bundled workflows can run here, with one pinned app."""

import hashlib
import json
import tempfile
import time
import uuid
from pathlib import Path

from .store import ROOT, dump

LIBRARY = ROOT / "examples"


def bundle(path):
    meta = json.loads((path / "meta.json").read_text())
    return meta, (path / "backend.py").read_text(), (path / "index.html").read_text()


def identify_legacy(db):
    """Older versions lack provenance. Never infer it from a name alone."""
    for path in LIBRARY.glob("*/meta.json"):
        key = path.parent.name
        if not db.execute("SELECT 1 FROM versions WHERE name=?", (key,)).fetchone():
            continue
        meta, code, html = bundle(path.parent)
        legacy = path.with_name("legacy-html.sha256")
        known = legacy.read_text().splitlines() if legacy.is_file() else []
        for row in db.execute(
            """SELECT id,html FROM versions WHERE name=? AND owner='root'
            AND kind='app' AND title=? AND description=? AND code=?""",
            (key, meta["title"], meta["api"], code),
        ).fetchall():
            page = row["html"] or ""
            if page == html or hashlib.sha256(page.encode()).hexdigest() in known:
                db.execute(
                    "UPDATE versions SET example_id=? WHERE id=?", (key, row["id"])
                )
    # Unrecognized or edited legacy demos have no binding and fail closed.
    db.execute("""
        UPDATE agents SET example_version=(
          SELECT v.id FROM versions v JOIN grants g ON g.name=v.name
          WHERE v.active AND v.example_id IS NOT NULL AND g.agent=agents.id
          AND v.title || ' · 示例'=agents.name
        ) WHERE notify=-1
    """)


def install(assets, key):
    path = LIBRARY / key
    if not (path / "meta.json").is_file():
        raise KeyError(key)
    meta, code, html = bundle(path)
    with assets.locks["library:" + key]:
        rows = assets.s.all(
            """SELECT id AS version,name FROM versions WHERE active AND example_id=?
            AND title=? AND description=? AND code=? ORDER BY id DESC LIMIT 1""",
            key,
            meta["title"],
            meta["api"],
            code,
        )
        if rows:
            return rows[0]
        # Never reuse a program, a directory or an external service by name.
        name = "demo-" + key[:43]
        while True:
            with assets.locks[name]:
                if (
                    name not in assets.external
                    and not (assets.base / name).exists()
                    and not assets.s.all("SELECT 1 FROM versions WHERE name=?", name)
                ):
                    result = assets._install(
                        "root",
                        name,
                        meta["title"],
                        meta["api"],
                        code,
                        "app",
                        html,
                        None,
                        example_id=key,
                    )
                    return {"name": name, **result}
            name = "demo-" + key[:30] + "-" + uuid.uuid4().hex[:12]


def launch(engine, key):
    path = LIBRARY / key
    if not (path / "workflow.py").is_file():
        raise KeyError(key)
    meta = json.loads((path / "meta.json").read_text())
    version = engine.assets.example(key)["version"]
    with engine.s.db(True) as db:
        row = db.execute(
            """SELECT id,status FROM agents WHERE example_version=? AND notify=-1
            AND status!='stopped' LIMIT 1""",
            (version,),
        ).fetchone()
        if row:
            aid = row["id"]
            if row["status"] in ("running", "queued", "paused"):
                return {"agent": aid}
        else:
            aid = uuid.uuid4().hex[:12]
            db.execute(
                """INSERT INTO agents(id,name,parent,runtime,task,status,ts,notify,example_version)
                VALUES(?,?,'root','example',?,'idle',?,-1,?)""",
                (aid, meta["title"] + " · 示例", meta["goal"], time.time(), version),
            )
        engine._queue(db, aid, meta["goal"], "human")
    engine.signal.set()
    return {"agent": aid}


def run(engine, agent, events):
    """No model, shell tool, other agent, or external service is reachable."""
    aid = agent["id"]
    app = engine.assets.bound_example(aid)
    source = (LIBRARY / app["example_id"] / "workflow.py").read_text()
    engine.s.execute(
        "DELETE FROM inbox WHERE agent=? AND id<=?",
        aid,
        max(e.get("id", 0) for e in events),
    )
    packet = dict(phase="wake", state={}, messages=[])
    with tempfile.TemporaryDirectory() as work:
        for _ in range(2 * engine.limit + 1):
            if engine.exiting or engine.s.agent(aid)["status"] != "running":
                return
            decision = engine.assets._run(Path(work), source, packet)
            if decision.get("action") == "rest":
                return str(decision.get("text", ""))
            args = decision.get("args", {})
            if (
                decision.get("action") != "tool"
                or decision.get("name") != "invoke"
                or args.get("name") != app["example_id"]
            ):
                raise ValueError("示例只能调用绑定的模拟看板")
            if engine.exiting or engine.s.agent(aid)["status"] != "running":
                return
            engine.s.log(aid, "call", "invoke", args)
            result = engine.assets.invoke(aid, args["name"], args.get("payload", {}))
            receipt = dump(result)
            engine.s.log(aid, "tool", "invoke", receipt)
            packet = dict(
                phase="receipt",
                state=decision.get("state", {}),
                messages=[{"role": "tool", "content": receipt}],
            )
    raise RuntimeError("示例已达到轮次上限")
