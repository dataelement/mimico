"""Versioned agent programs and full-stack applications. Never import user code."""

import json
import re
import tempfile
import threading
import time
from collections import defaultdict
from pathlib import Path

from . import sandbox
from .store import ROOT, dump

SLUG = re.compile(r"^[a-z][a-z0-9_-]{0,47}$")


def valid(name):
    if not SLUG.fullmatch(name):
        raise ValueError("名称必须是以小写字母开头的 1–48 位标识符")
    return name


class Assets:
    def __init__(self, store):
        self.s = store
        self.locks = defaultdict(threading.RLock)
        self.base = self.s.home / "assets"
        self.base.mkdir(exist_ok=True)
        self.external = {}
        self.bearer_tokens = {}  # Host-only overrides, scoped to each configured tool.
        config = self.s.home / "environment.json"
        if config.exists():
            for spec in json.loads(config.read_text()):
                name = valid(spec["name"])
                if name.startswith("runtime-") or self.s.all(
                    "SELECT 1 FROM versions WHERE name=?", name
                ):
                    raise ValueError("环境工具与本地程序名称冲突")
                self.external[name] = spec

    def attach(self, name, description, handler, *, agents=(), parameters=None):
        """Register a trusted host function before the scheduler starts."""
        valid(name)
        if (
            name in self.external
            or name.startswith("runtime-")
            or self.s.all("SELECT 1 FROM versions WHERE name=?", name)
        ):
            raise ValueError("环境工具与本地程序名称冲突")
        if (
            not callable(handler)
            or not isinstance(description, str)
            or not description.strip()
        ):
            raise ValueError("Invalid tool")
        self.external[name] = dict(
            name=name,
            description=description,
            handler=handler,
            agents=list(agents),
            parameters=parameters,
        )

    def live(self, name):
        return self.s.one("SELECT * FROM versions WHERE name=? AND active=1", name)

    def allow(self, actor, rec):
        if actor in ("root", rec["owner"]):
            return
        if rec["kind"] == "runtime" or not self.s.all(
            "SELECT 1 FROM grants WHERE name=? AND agent IN (?,?)",
            rec["name"],
            actor,
            "*",
        ):
            raise ValueError("此能力尚未分配给该智能体")

    def catalog(self, actor):
        rows = self.s.all(
            """SELECT name,kind,owner,description FROM versions
        WHERE active=1 AND kind!='runtime' AND (?='root' OR owner=? OR name IN
        (SELECT name FROM grants WHERE agent IN ('*',?)))""",
            actor,
            actor,
            actor,
        )
        return rows + [
            dict(
                name=k,
                kind="environment",
                description=v["description"],
                parameters=v.get("parameters"),
            )
            for k, v in self.external.items()
            if actor == "root"
            or actor in v.get("agents", [])
            or "*" in v.get("agents", [])
        ]

    def share(self, actor, name, target, grant=True):
        rec = self.live(name)
        if actor not in (rec["owner"], "root") or rec["kind"] == "runtime":
            raise ValueError("无权分配")
        if target != "*":
            self.s.agent(target)
        self.s.execute(
            "INSERT OR IGNORE INTO grants VALUES(?,?)"
            if grant
            else "DELETE FROM grants WHERE name=? AND agent=?",
            name,
            target,
        )
        self.s.log(actor, "share", f"{name} → {target}", {"grant": grant})
        return {"shared": grant}

    def _run(self, work, code, payload):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "program.py").write_text(code)
            res = sandbox.run(
                work,
                "python3 -I /ro/0/program.py",
                stdin=dump(payload),
                readonly=(Path(d),),
                timeout=8,
            )
        if res["code"]:
            raise ValueError("执行失败 " + res["stderr"][-1200:])
        try:
            out = json.loads(res["stdout"])
            dump(out)
            return out
        except (ValueError, TypeError):
            raise ValueError("程序必须输出单个有效的 JSON 值") from None

    def invoke_version(self, name, version, payload):
        valid(name)
        with self.locks[name]:
            asset = self.live(name)
            if asset["kind"] == "runtime" or asset["id"] != version:
                raise ValueError("请刷新版本后再操作")
            output = self.invoke("root", name, payload)
            self.s.log(
                "root", "app", asset["title"], {"version": version, "payload": payload}
            )
            return output

    def invoke(self, actor, name, payload):
        valid(name)
        with self.locks[name]:
            work = self.base / name
            work.mkdir(exist_ok=True)
            if name in self.external:
                spec = self.external[name]
                if name not in [r["name"] for r in self.catalog(actor)]:
                    raise ValueError("无权调用外部工具")
                if callable(spec.get("handler")):
                    return spec["handler"](payload)
                # Configured only by the host. URLs and credentials never enter the sandbox.
                import os

                import httpx

                url = spec["url"]
                if not url.startswith("https://"):
                    raise ValueError("环境 API 需要 HTTPS")
                headers = {}
                if spec.get("token_env"):
                    token = self.bearer_tokens.get(name) or os.getenv(spec["token_env"])
                    if not token:
                        raise ValueError("Missing credential for " + name)
                    headers["Authorization"] = "Bearer " + token
                with httpx.Client(trust_env=False, timeout=20) as c:
                    response = c.post(url, headers=headers, json=payload)
                    response.raise_for_status()
                    if spec.get("token_env") and token in response.text:
                        raise ValueError("External service echoed a credential")
                    return response.json()
            rec = self.live(name)
            self.allow(actor, rec)
            return self._run(work, rec["code"], payload)

    def install(
        self, actor, name, title, description, code, kind="tool", html="", probe=None
    ):
        valid(name)
        if (
            kind == "runtime"
            and name != "runtime-" + actor
            or kind != "runtime"
            and name.startswith("runtime-")
        ):
            raise ValueError("每个智能体只可修改自己的运行程序")
        if (
            not code.strip()
            or (kind == "app" and not html.strip())
            or len(code) + len(html) > 200000
        ):
            raise ValueError("请检查源代码、页面和长度")
        with self.locks[name]:
            if name in self.external or kind not in ("runtime", "tool", "app"):
                raise ValueError("名称被环境占用或类型无效")
            prev = self.s.all(
                "SELECT * FROM versions WHERE name=? ORDER BY id DESC LIMIT 1", name
            )
            if prev and (
                actor not in ("root", prev[0]["owner"]) or prev[0]["kind"] != kind
            ):
                raise ValueError("不能覆盖其他智能体的程序或改变类型")
            owner = prev[0]["owner"] if prev else actor
            if kind == "runtime":
                probe = {
                    "phase": "wake",
                    "messages": [],
                    "events": [],
                    "goals": [],
                    "tools": [],
                    "state": {},
                    "reply": None,
                    "agent": actor,
                }
            with tempfile.TemporaryDirectory() as d:
                test = self._run(Path(d), code, probe or {})
                if kind == "runtime" and (
                    not isinstance(test, dict)
                    or test.get("action") not in ("model", "tool", "rest")
                ):
                    raise ValueError("运行程序未通过唤醒测试")
            with self.s.db(True) as db:
                db.execute("UPDATE versions SET active=0 WHERE name=?", (name,))
                vid = db.execute(
                    "INSERT INTO versions(ts,name,kind,owner,title,description,code,html,active) VALUES(?,?,?,?,?,?,?,?,1)",
                    (time.time(), name, kind, owner, title, description, code, html),
                ).lastrowid
                self.s.log(
                    actor,
                    "release",
                    f"{title} · v{vid}",
                    {"name": name, "kind": kind},
                    db,
                )
            return {"version": vid, "probe": test}

    def activate(self, actor, version):
        v = self.s.one("SELECT * FROM versions WHERE id=?", version)
        if actor not in ("root", v["owner"]):
            raise ValueError("无权切换版本")
        with self.locks[v["name"]], self.s.db(True) as db:
            db.execute("UPDATE versions SET active=0 WHERE name=?", (v["name"],))
            db.execute("UPDATE versions SET active=1 WHERE id=?", (version,))
            self.s.log(actor, "restore", f"{v['title']} · v{version}", db=db)
        return {"version": version}

    def example(self, key):
        path = ROOT / "examples" / valid(key)
        if not (path / "meta.json").is_file():
            raise KeyError(key)
        meta = json.loads((path / "meta.json").read_text())
        return self.install(
            "root",
            key,
            meta["title"],
            meta["api"],
            (path / "backend.py").read_text(),
            "app",
            (path / "index.html").read_text(),
        )
