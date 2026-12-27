"""Versioned agent programs and full-stack applications. Never import user code."""

import json
import re
import tempfile
import threading
import time
from collections import defaultdict
from contextlib import contextmanager
from pathlib import Path

from . import examples, sandbox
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

    def bound_example(self, actor):
        return self.s.one(
            """SELECT v.* FROM versions v JOIN agents a ON v.id=a.example_version
            WHERE a.id=? AND a.notify=-1 AND v.active AND v.example_id IS NOT NULL""",
            actor,
        )

    def is_sample(self, actor):
        return actor != "root" and bool(
            self.s.all("SELECT 1 FROM agents WHERE id=? AND notify=-1", actor)
        )

    def allow(self, actor, rec):
        if self.is_sample(actor):
            if rec["id"] != self.bound_example(actor)["id"]:
                raise ValueError("示例只能调用绑定的模拟看板")
            return
        if rec["example_id"] is not None:
            if actor != "root" or not self.s.all(
                "SELECT 1 FROM goals WHERE status='active' AND example_version=?",
                rec["id"],
            ):
                raise ValueError("请先在示例库中将此看板设为目标")
            return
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
        if self.is_sample(actor):
            return self.s.all(
                """SELECT v.example_id AS name,kind,owner,description FROM versions v
                JOIN agents a ON v.id=a.example_version
                WHERE a.id=? AND v.active AND v.example_id IS NOT NULL""",
                actor,
            )
        rows = self.s.all(
            """SELECT name,kind,owner,description FROM versions
        WHERE active=1 AND kind!='runtime' AND (example_id IS NULL OR
        (?='root' AND id IN (SELECT example_version FROM goals WHERE status='active')))
        AND (?='root' OR owner=? OR name IN
        (SELECT name FROM grants WHERE agent IN ('*',?)))""",
            actor,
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
        if rec["example_id"] or self.is_sample(target):
            raise ValueError("示例看板与示例流程不能重新分配")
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

    def _run(self, work, code, payload, *, program=None):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "program.py").write_text(code)
            # Allow imports during probes without granting any live authority.
            sdk = "/opt/mimico-sdk"
            if program is None:
                (Path(d) / "mimico.py").write_bytes(
                    (ROOT / "sdk/mimico.py").read_bytes()
                )
                sdk = "/ro/0"
            res = sandbox.run(
                work,
                f"""python3 -I -c 'import runpy,sys; sys.path.insert(0,"{sdk}"); """
                """runpy.run_path("/ro/0/program.py",run_name="__main__")'""",
                stdin=dump(payload),
                readonly=(Path(d),),
                timeout=8,
                program=program,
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
            # Explicit console access is pinned to the displayed version.
            output = self._local(asset, payload)
            self.s.log(
                "root", "app", asset["title"], {"version": version, "payload": payload}
            )
            return output

    def _local(self, rec, payload, program=None):
        work = self.base / rec["name"]
        work.mkdir(exist_ok=True)
        return self._run(work, rec["code"], payload, program=program)

    @contextmanager
    def _invocation(self, name, program):
        # Two composing programs may request each other's locks in reverse
        # order. A nested call must not wait while it owns another asset.
        lock = self.locks[name]
        if not lock.acquire(blocking=program is None):
            raise ValueError("Tool busy")
        try:
            if program:
                program.check()
            yield
        finally:
            lock.release()

    def invoke(self, actor, name, payload, *, program=None):
        valid(name)
        if self.is_sample(actor):
            app = self.bound_example(actor)
            if name != app["example_id"]:
                raise ValueError("示例只能调用绑定的模拟看板")
            with self.locks[app["name"]]:
                return self._local(self.bound_example(actor), payload)
        with self._invocation(name, program):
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
                    result = response.json()
                    if spec.get("token_env") and token in dump(result):
                        raise ValueError("External service echoed a credential")
                    return result
            rec = self.live(name)
            self.allow(actor, rec)
            child = None
            if program and rec["kind"] in ("tool", "app") and rec["example_id"] is None:
                child = program.enter(rec)
            return self._local(rec, payload, child)

    def install(
        self, actor, name, title, description, code, kind="tool", html="", probe=None
    ):
        return self._install(actor, name, title, description, code, kind, html, probe)

    def _install(
        self,
        actor,
        name,
        title,
        description,
        code,
        kind,
        html,
        probe,
        *,
        example_id=None,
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
                    "INSERT INTO versions(ts,name,kind,owner,title,description,code,html,example_id,active) VALUES(?,?,?,?,?,?,?,?,?,1)",
                    (
                        time.time(),
                        name,
                        kind,
                        owner,
                        title,
                        description,
                        code,
                        html,
                        example_id,
                    ),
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
        return examples.install(self, valid(key))
