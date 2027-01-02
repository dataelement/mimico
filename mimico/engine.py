"""Durable event-driven host. All editable Python runs through the isolation boundary."""

import copy
import fcntl
import json
import os
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import httpx

from . import chat_images, container_runtime, dsh, examples, harness, protocol, sandbox
from .assets import Assets, valid
from .clm import CLM
from .content import read_local
from .llm import ChatModel
from .programs import Program
from .providers import LocalModel
from .relay import Relay
from .store import ROOT, Store, dump


def templates():
    return {
        p.stem: json.loads(p.read_text())
        for p in sorted((ROOT / "templates").glob("*.json"))
    }


# Legacy integration scripts may still import this name.
seeds = templates


def _template_name(template, seed):
    if template is not None and seed is not None and template != seed:
        raise ValueError("模板参数不一致")
    return (
        template if template is not None else (seed if seed is not None else "default")
    )


def concise(e):
    if isinstance(e, httpx.HTTPStatusError):
        return f"模型或环境服务返回 HTTP {e.response.status_code}"
    if isinstance(e, httpx.HTTPError):
        return "模型或环境服务无法连接，请检查地址和网络"
    return (
        str(e)[:500]
        if isinstance(e, (ValueError, KeyError, RuntimeError, TimeoutError))
        else type(e).__name__
    )


class Engine:
    def __init__(self, home, model=None, template=None, *, seed=None, profile=None):
        template = _template_name(template, seed)
        network = os.getenv("MIMICO_NETWORK", "public")
        if network not in ("public", "offline"):
            raise ValueError("MIMICO_NETWORK must be public or offline")
        self.public_web = network == "public"
        self.s = Store(home)
        self.lock = (self.s.home / "lock").open("a")
        fcntl.flock(self.lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        self.model = model
        self.relay = Relay(str(self.s.path))
        self.assets = Assets(self.s)
        self.signal = threading.Event()
        self.exiting = False
        self.pool = ThreadPoolExecutor(max_workers=4)
        self.running = {}
        self.create_lock = threading.RLock()
        self.dispatch = threading.RLock()
        self.limit = int(os.getenv("MIMICO_TURNS", "12"))
        self.max_agents = int(os.getenv("MIMICO_MAX_AGENTS", "16"))
        self.ready = sandbox.available()
        if container_runtime.enabled() and not self.ready:
            self.close()
            raise RuntimeError(
                "Docker worker probe failed. Check the local socket, image, "
                "volume subpaths and resource limits (docs/docker.md)."
            )
        self.dsh = harness.available()
        existing = self.s.all("SELECT runtime FROM agents WHERE id='root'")
        if profile == "auto":
            profile = None if existing or isinstance(model, LocalModel) else "mimico"
        saved = bool(existing and existing[0]["runtime"] == "dsh")
        if profile not in (None, "native", "mimico") or (
            existing and profile and (profile == "mimico") != saved
        ):
            self.lock.close()
            raise ValueError("Select a separate MIMICO_HOME to change the runtime")
        self.dsh_root = saved or profile == "mimico"
        if self.dsh_root and isinstance(model, LocalModel):
            self.lock.close()
            raise ValueError(
                "The Mimico DSH profile requires a Chat Completions provider"
            )
        if not existing:
            self.spawn(
                "Mimico",
                "Follow human goals and feedback. Report outcomes truthfully.",
                template=template,
                parent=None,
            )
        # Never replay an interrupted external action without reconciliation.
        with self.s.db(True) as db:
            for a in db.execute("SELECT * FROM agents WHERE active=1").fetchall():
                if (
                    a["runtime"] == "dsh"
                    and a["status"] == "running"
                    and json.loads(a["checkpoint"] or "{}").get("pending_model")
                ):
                    # DSH flushed its history and no tool decision was delivered.
                    db.execute(
                        "UPDATE agents SET active=0,status='queued' WHERE id=?",
                        (a["id"],),
                    )
                    self.s.log(a["id"], "resume", "DSH · pending model request", db=db)
                    continue
                self.s.log(
                    a["id"],
                    "interrupted",
                    "上次运行被中断，核对结果后请手动唤醒",
                    db=db,
                )
            db.execute("UPDATE agents SET status='paused',active=0 WHERE active=1")

    def warm_local(self):
        """Only cache the shared prompt. No generated tokens or agent activity."""
        if not isinstance(self.model, LocalModel):
            return
        a = self.s.agent("root")
        try:
            profile = templates()[a["template"]]
            # Match the first two native CLM messages without reading past activity.
            prefix = self._new_context(a, profile).messages
            tools = protocol.schema(
                "root", profile["agents"], self.assets.catalog("root")
            )
            self.model(prefix, tools, prefix_only=True)
        except Exception as exc:
            self.s.log("root", "warning", "本地模型预热失败", concise(exc))

    def start(self):
        if isinstance(self.model, LocalModel):
            self.pool.submit(self.warm_local)
        self.thread = threading.Thread(target=self.loop, daemon=True)
        self.thread.start()

    def close(self):
        self.exiting = True
        self.signal.set()
        if hasattr(self, "thread"):
            self.thread.join(timeout=4)
        self.pool.shutdown()
        if hasattr(self.model, "close"):
            self.model.close()
        self.lock.close()

    def spawn(
        self,
        name,
        task,
        runtime="native",
        template=None,
        parent="root",
        *,
        seed=None,
    ):
        if self.dsh_root:
            # "native" is the original console spelling of an in-process
            # choice. New DSH instances do not read or run Native templates.
            if runtime == "native":
                runtime = "dsh"
            if runtime not in ("dsh", "codex", "claude"):
                raise ValueError("Unsupported DSH profile runtime")
            template = None
        else:
            template = _template_name(template, seed)
            profiles = templates()
            if (
                runtime not in ("native", "codex", "claude", "deepseek-harness")
                or template not in profiles
            ):
                raise ValueError("不支持的运行环境或模板")
        if not task.strip() or not name.strip() or len(task) > 6000 or len(name) > 80:
            raise ValueError("请填写名称和任务")
        if runtime == "deepseek-harness" and not self.dsh:
            raise ValueError("DeepSeek Harness 未配置")
        aid = uuid.uuid4().hex[:12] if parent else "root"
        with self.create_lock:
            if (
                parent
                and not self.dsh_root
                and not profiles[self.s.agent(parent)["template"]]["agents"]
            ):
                raise ValueError("此模板未启用多智能体")
            if (
                len(
                    self.s.all(
                        "SELECT id FROM agents WHERE status!='stopped' AND notify!=-1"
                    )
                )
                >= self.max_agents
            ):
                raise ValueError("已达到智能体数量上限")
            if runtime == "native":
                profile = profiles[template]
                script = ROOT / "templates" / profile.get("program", "brain.py")
                source = script.read_text()
                if self.ready:
                    self.assets.install(
                        aid,
                        "runtime-" + aid,
                        name + " · 运行程序",
                        "Agent loop",
                        source,
                        "runtime",
                    )
                else:
                    raise RuntimeError(
                        "需要 Linux bubblewrap 隔离环境，见 docs/sandbox.md"
                    )
            self.s.execute(
                "INSERT INTO agents(id,name,parent,runtime,seed,task,status,ts) VALUES(?,?,?,?,?,?,?,?)",
                aid,
                name,
                parent,
                runtime,
                template,
                task,
                "idle",
                time.time(),
            )
            self.s.log(
                parent or "root",
                "spawn",
                f"{name} · {runtime}",
                {"agent": aid, "task": task},
            )
            if parent:
                self.send(aid, task, parent)
        return {"agent": aid}

    def example_run(self, key):
        return examples.launch(self, valid(key))

    @staticmethod
    def _queue(db, aid, text, sender, goal_id=None, images=None):
        a = db.execute("SELECT * FROM agents WHERE id=?", (aid,)).fetchone()
        if not a or a["status"] == "stopped":
            raise ValueError("智能体不存在或已停止")
        if a["runtime"] in ("codex", "claude") and a["job"]:
            raise ValueError("外部任务尚未确认，不能重复派发")
        if images:
            # A wake consumes the whole inbox together. Never accept more
            # pictures into one pending batch than the model adapter can send.
            pending = db.execute(
                "SELECT coalesce(sum(json_array_length(images)),0) FROM inbox WHERE agent=?",
                (aid,),
            ).fetchone()[0]
            if pending + len(images) > chat_images.MAX_IMAGES:
                raise ValueError("image_pending")
        db.execute(
            "INSERT INTO inbox(agent,sender,text,ts,goal_id,images) VALUES(?,?,?,?,?,?)",
            (aid, sender, text, time.time(), goal_id, dump(images) if images else None),
        )
        db.execute(
            """UPDATE agents SET status='queued' WHERE id=? AND active=0
                        AND status NOT IN ('paused','stopped')""",
            (aid,),
        )

    def send(self, aid, text, sender="human", *, upload=None, account=None):
        if (not text.strip() and not upload) or len(text) > 16000:
            raise ValueError("消息为空或过长")
        with self.s.db(True) as db:
            media = upload.save(db, aid) if upload else {}
            self._queue(db, aid, text, sender, images=media.get("images"))
            if account:
                media["account"] = account
            event_id = self.s.log(
                aid,
                "feedback" if sender == "human" else "message",
                text,
                {"sender": sender, **media},
                db,
            )
        self.signal.set()
        return {"queued": True, "event_id": event_id}

    def goal(
        self,
        actor="human",
        title=None,
        id=None,
        result="",
        status="done",
        *,
        example=None,
        upload=None,
        account=None,
    ):
        if actor != "human" and actor != "root":
            raise ValueError("请将目标建议发送给主脑")
        if id is None and (not title or not title.strip() or len(title) > 3000):
            raise ValueError("请输入 1–3000 字的目标")
        if example and (actor != "human" or id is not None):
            raise ValueError("只有用户新建目标时可以选择示例")
        version = self.assets.example(example)["version"] if example else None
        media = {}
        with self.s.db(True) as db:
            if id is None:
                if (
                    version
                    and not db.execute(
                        "SELECT 1 FROM versions WHERE id=? AND active AND example_id=?",
                        (version, example),
                    ).fetchone()
                ):
                    raise ValueError("请刷新版本后再操作")
                id = db.execute(
                    "INSERT INTO goals(title,status,author,ts,example_version) VALUES(?,?,?,?,?)",
                    (title, "active", actor, time.time(), version),
                ).lastrowid
                text = f"目标 #{id} · {title}"
                if upload:
                    media = upload.save(db, "root", id)
                self._queue(db, "root", text, actor, id, images=media.get("images"))
            else:
                g = db.execute("SELECT * FROM goals WHERE id=?", (id,)).fetchone()
                if not g or status not in ("done", "active", "paused"):
                    raise ValueError("目标或状态无效")
                if actor == "root" and g["status"] == "paused":
                    raise ValueError("目标已由人类暂停")
                db.execute(
                    "UPDATE goals SET status=?,result=? WHERE id=?",
                    (status, result or g["result"], id),
                )
                text = f"目标 #{id} · {status} · {g['title']}"
                db.execute("DELETE FROM inbox WHERE agent='root' AND goal_id=?", (id,))
                if status == "active":
                    images = [
                        row["id"]
                        for row in db.execute(
                            "SELECT id FROM chat_images WHERE goal_id=? ORDER BY rowid",
                            (id,),
                        )
                    ]
                    self._queue(db, "root", text, actor, id, images=images)
                elif status == "paused":
                    self._queue(
                        db, "root", text + "，请暂停该目标的后续行动", actor, id
                    )
                elif actor == "human":
                    # Interrupt an in-flight decision and coalesce unstarted goals.
                    root = db.execute(
                        "SELECT active,status FROM agents WHERE id='root'"
                    ).fetchone()
                    if root["active"]:
                        self._queue(
                            db,
                            "root",
                            text + "，人类已完成该目标，请停止相关行动",
                            actor,
                            id,
                        )
                    elif (
                        root["status"] == "queued"
                        and not db.execute(
                            "SELECT 1 FROM inbox WHERE agent='root'"
                        ).fetchone()
                    ):
                        db.execute(
                            "UPDATE agents SET status=CASE WHEN due IS NULL THEN 'idle' ELSE 'sleeping' END WHERE id='root'"
                        )
            if account:
                media["account"] = account
            self.s.log(
                "root", "goal", text, {"author": actor, "result": result, **media}, db
            )
        self.signal.set()
        return {"id": id}

    def control(self, aid, action, actor="human"):
        with self.dispatch:
            a = self.s.agent(aid)
            if actor not in ("human", "root", a["parent"]):
                raise ValueError("无权控制该智能体")
            if action == "stop" and aid != "root":
                if a["job"]:
                    self.relay.cancel(a["job"])
                status = "cancelling" if a["job"] else "stopped"
            elif action == "pause" and not a["job"] and a["status"] != "stopped":
                status = "paused"
            elif (
                action in ("resume", "wake")
                and not a["job"]
                and a["status"] != "stopped"
            ):
                if a["active"]:
                    self.s.execute("UPDATE agents SET status='running' WHERE id=?", aid)
                    return self.send(aid, "Wake requested.", actor)
                status = "queued"
            else:
                raise ValueError("当前状态不能执行该操作")
            self.s.execute("UPDATE agents SET status=? WHERE id=?", status, aid)
            self.s.log(aid, "control", action)
        self.signal.set()
        return {"status": status}

    def loop(self):
        while not self.exiting:
            try:
                self.tick()
            except Exception as e:
                self.s.log("root", "error", concise(e))
                time.sleep(1)
            self.signal.wait(0.5)
            self.signal.clear()

    def tick(self):
        for aid, job in list(self.running.items()):
            if job.done():
                self.running.pop(aid)
                job.result()
        for a in self.s.all("SELECT id,status,job,due FROM agents"):
            aid = a["id"]
            if aid in self.running or a["status"] in ("paused", "stopped", "error"):
                continue
            if a["job"]:
                with self.dispatch:
                    current = self.s.agent(aid)
                    if current["job"] != a["job"]:
                        continue
                    job = self.relay.get(a["job"])
                    cancelling = (
                        current["status"] == "cancelling" or job["cancel_requested"]
                    )
                    if job["status"] in ("succeeded", "failed", "cancelled"):
                        if cancelling:
                            self.s.log(aid, "relay", job["status"], {"job": a["job"]})
                            self.finish(
                                aid,
                                "[" + job["status"] + "] " + job["result"],
                                "stopped",
                            )
                        else:
                            self.finish(aid, job["result"], job["status"])
                    elif not cancelling and current["status"] != job["status"]:
                        self.s.execute(
                            "UPDATE agents SET status=? WHERE id=? AND job=?",
                            job["status"],
                            aid,
                            a["job"],
                        )
                        self.s.log(aid, "relay", job["status"])
                continue
            if a["status"] == "queued" or a["due"] and a["due"] <= time.time():
                if len(self.running) < 4:
                    self.running[aid] = self.pool.submit(self.cycle, aid)

    def finish(self, aid, result, status="idle", goal_id=None):
        with self.s.db(True) as db:
            a = db.execute("SELECT * FROM agents WHERE id=?", (aid,)).fetchone()
            if a["status"] in ("paused", "stopped"):
                status = a["status"]
            elif (
                status != "error"
                and db.execute("SELECT 1 FROM inbox WHERE agent=?", (aid,)).fetchone()
            ):
                status = "queued"
            elif status == "idle":
                if aid == "root" and not a["due"]:
                    period = int(os.getenv("MIMICO_IDLE_SECONDS", "0"))
                    if (
                        period >= 60
                        and db.execute(
                            "SELECT 1 FROM goals WHERE status='active'"
                        ).fetchone()
                    ):
                        db.execute(
                            "UPDATE agents SET due=?,reason='定时检查目标' WHERE id=?",
                            (time.time() + period, aid),
                        )
                        status = "sleeping"
                if a["due"]:
                    status = "sleeping"
            db.execute(
                "UPDATE agents SET active=0,job=NULL,status=?,ts=?,result=? WHERE id=?",
                (status, time.time(), result[:64000], aid),
            )
            self.s.log(
                aid,
                "error" if status in ("error", "failed") else "answer",
                result,
                db=db,
            )
            # A free-form reply is progress on a single requested goal. Only an
            # explicit goal action may mark it complete or resolve a mixed batch.
            if goal_id and result and status in ("idle", "sleeping"):
                db.execute(
                    "UPDATE goals SET result=? WHERE id=? AND status='active'",
                    (result[:64000], goal_id),
                )
            if (
                a["parent"]
                and a["notify"] != -1
                and status not in ("paused", "stopped")
            ):
                try:
                    self._queue(
                        db, a["parent"], f"{a['name']} [{status}] {result[:5000]}", aid
                    )
                except ValueError:
                    pass
        self.signal.set()

    def _claim(self, aid):
        with self.s.db(True) as db:
            a = dict(
                db.execute(
                    "SELECT *, seed AS template FROM agents WHERE id=?", (aid,)
                ).fetchone()
            )
            if a["active"] or a["status"] in ("paused", "stopped", "error") or a["job"]:
                return None, None
            events = [
                dict(e)
                for e in db.execute(
                    "SELECT * FROM inbox WHERE agent=? ORDER BY id", (aid,)
                )
            ]
            alarm = a["due"] is not None and a["due"] <= time.time()
            if not events and a["runtime"] not in ("native", "dsh"):
                events = [{"text": a["task"]}]
            if alarm and a["reason"]:
                events.append({"text": a["reason"], "sender": "clock"})
            if not events:
                events = [{"text": "Wake requested", "sender": "clock"}]
            db.execute(
                """UPDATE agents SET status='running',active=1,wakes=wakes+1,step=0,
                due=CASE WHEN due<=? THEN NULL ELSE due END,ts=? WHERE id=?""",
                (time.time(), time.time(), aid),
            )
            self.s.log(aid, "wake", " · ".join(e["text"][:120] for e in events), db=db)
            return a, events

    def cycle(self, aid):
        with self.dispatch:
            if self.exiting:
                return
            a, events = self._claim(aid)
            if not a:
                return
        try:
            text = "\n".join(e["text"] for e in events)
            if a["runtime"] in ("codex", "claude"):
                with self.dispatch:
                    if self.s.agent(aid)["status"] != "running":
                        return
                    with self.s.db(True) as db:
                        jid = self.relay.submit(a["runtime"], text, aid, db)
                        db.execute(
                            "UPDATE agents SET status='queued',job=?,active=0 WHERE id=?",
                            (jid, aid),
                        )
                        db.executemany(
                            "DELETE FROM inbox WHERE id=?",
                            [(e["id"],) for e in events if "id" in e],
                        )
                        self.s.log(aid, "relay", "等待设备领取任务", {"job": jid}, db)
                return
            if a["notify"] == -1:
                result = examples.run(self, a, events)
            elif a["runtime"] == "dsh":
                result = dsh.run(self, a, events)
            elif a["runtime"] == "deepseek-harness":
                result = harness.run_harness(text, self.s.home / "workers" / aid, aid)
                self.s.execute(
                    "DELETE FROM inbox WHERE agent=? AND id<=?",
                    aid,
                    max(e.get("id", 0) for e in events),
                )
            else:
                result = self.native(a, events)
            if result is not None:
                self.finish(
                    aid,
                    result,
                    goal_id=events[0].get("goal_id") if len(events) == 1 else None,
                )
        except Exception as e:
            if not (self.exiting and a["runtime"] == "dsh"):
                self.finish(aid, concise(e), "error")
        finally:
            # Stopping the console can close the DSH pipe mid-request. Leave
            # interrupted runs to the same checkpoint recovery as a power loss.
            self.s.execute(
                """UPDATE agents SET active=0,status=CASE WHEN status='running'
                THEN 'queued' ELSE status END WHERE id=?
                AND NOT (? AND runtime='dsh' AND status='running')""",
                aid,
                self.exiting,
            )

    def _new_context(self, a, profile):
        base = self.s.home / "agents" / a["id"]
        return CLM(
            profile["prompt"] + "\n" + a["task"],
            base,
            sandbox=profile["clm"],
            budget=36000,
            reserve=5000,
            urgent=24000,
        )

    def native(self, a, events):
        aid = a["id"]
        profile = templates()[a["template"]]
        clm = self._new_context(a, profile)
        if a["checkpoint"]:
            clm.restore(json.loads(a["checkpoint"]))
        goals = (
            self.s.all("SELECT id,title FROM goals WHERE status='active'")
            if aid == "root"
            else []
        )
        text = "\n".join(
            e.get("sender", "event") + ": " + chat_images.input_text(e) for e in events
        )
        env = SimpleNamespace(current_task=text)
        clm.wake(
            {
                "time": int(time.time()),
                "agent": aid,
                "active_goals": goals,
                "message": text,
            },
            env,
        )
        with self.s.db(True) as db:
            db.execute(
                "UPDATE agents SET checkpoint=? WHERE id=?", (dump(clm.snapshot()), aid)
            )
            db.executemany(
                "DELETE FROM inbox WHERE id=?",
                [(e["id"],) for e in events if "id" in e],
            )
        phase = "wake"
        immediate = None
        reply = None
        state = {}
        for step in range(self.limit * 2 + 1):
            if self.exiting or self.s.agent(aid)["status"] != "running":
                return
            if step and self.s.all("SELECT 1 FROM inbox WHERE agent=?", aid):
                self.s.execute(
                    "UPDATE agents SET status='queued' WHERE id=? AND status='running'",
                    aid,
                )
                return
            items = protocol.schema(aid, profile["agents"], self.assets.catalog(aid))
            packet = dict(
                agent=aid,
                phase=phase,
                reply=reply,
                state=state,
                goals=goals,
                events=events,
                messages=clm.messages,
                tools=items,
            )
            # Programs run in a different /work from bash. Preserve the tool
            # protocol for the immediate receipt without bloating model history.
            if immediate is not None:
                packet["messages"] = [
                    *clm.messages[:-1],
                    {**clm.messages[-1], "content": immediate},
                ]
                immediate = None
            decision = self.assets.invoke(aid, "runtime-" + aid, packet)
            state = decision.get("state", state)
            action = decision["action"]
            if action == "rest":
                final = dict(role="assistant", content=str(decision.get("text", "")))
                clm.finish(final)
                self.checkpoint(aid, clm)
                return final["content"]
            if step >= self.limit * 2:
                break
            if action == "model":
                if self.model is None:
                    raise RuntimeError(
                        "模型尚未配置。请设置 MIMICO_MODEL 与 OpenAI 兼容服务，或加载本地模型。"
                    )
                if decision.get("note"):
                    clm.messages.append(
                        dict(role="user", content=str(decision["note"]))
                    )
                request = decision.get("messages")
                if request is not None:
                    if request[: clm.protected] != clm.messages[: clm.protected]:
                        raise ValueError("不能修改受保护的前缀")
                    clm.messages = request

                def model(messages, tools):
                    client = (
                        copy.copy(self.model)
                        if isinstance(self.model, ChatModel)
                        else self.model
                    )
                    msg = client(
                        chat_images.model_messages(self.s, aid, messages, client), tools
                    )
                    model.last_usage = getattr(client, "last_usage", None)
                    return msg

                model.modalities = getattr(self.model, "modalities", ())
                reply = clm.generate(model, env, items)
                self.checkpoint(aid, clm)
                phase = "response"
                continue
            if action != "tool":
                raise ValueError("运行程序返回了未知动作")
            name, args = decision["name"], decision.get("args", {})
            call = {
                "id": uuid.uuid4().hex,
                "type": "function",
                "function": {"name": name, "arguments": dump(args)},
            }
            if reply and reply.get("tool_calls"):
                call["id"] = reply["tool_calls"][0].get("id") or call["id"]
            msg = {
                "role": "assistant",
                "content": (reply or {}).get("content") or "",
                "tool_calls": [call],
            }
            try:
                protocol.check(items, name, args)
                if self.s.agent(aid)["status"] != "running":
                    return
                self.s.log(aid, "call", name, args)
                result = self.tool(aid, name, args, clm)
                raw = dump(result)
            except Exception as exc:
                recorded = dump({"error": concise(exc)})
                self.s.log(aid, "warning", name, recorded)
            else:
                recorded = clm.tool_json(raw)
                if raw != recorded and len(raw.encode("utf-8")) <= 64000:
                    immediate = raw
                self.s.log(aid, "tool", name, immediate or recorded)
            clm.receipt(msg, call["id"], recorded)
            self.checkpoint(aid, clm)
            phase = "receipt"
            reply = None
        raise RuntimeError("本次活动已达到轮次上限，核对后可再次唤醒")

    def checkpoint(self, aid, clm):
        self.s.execute(
            "UPDATE agents SET checkpoint=?,turns=?,cost=?,step=step+1 WHERE id=?",
            dump(clm.snapshot()),
            clm.calls,
            clm.usage["total_tokens"],
            aid,
        )

    def program(self, aid, base):
        if self.dsh_root:
            schema = dsh.schema(self, aid)
        else:
            team = templates()[self.s.agent(aid)["template"]]["agents"]
            schema = protocol.schema(aid, team, [])
        return Program(self, aid, base, schema)

    def tool(self, aid, name, args, clm):
        if name.startswith("ext_"):
            return self.assets.invoke(aid, name[4:], args)
        if name in ("contact_human", "express"):
            # Outbound console events never enter an agent's inbox.
            kind = "contact" if name == "contact_human" else "expression"
            detail = (
                {"frames": args.get("frames", [])} if kind == "expression" else None
            )
            event_id = self.s.log(aid, kind, args["text"], detail)
            return {"event_id": event_id}
        if name in ("bash", "invoke"):
            # The session owns a single budget across scripts and nested tools.
            if getattr(clm, "program", None) is None:
                clm.program = self.program(aid, clm.path)
            if name == "invoke":
                return self.assets.invoke(aid, **args, program=clm.program)
            base = clm.path / "files"
            base.mkdir(exist_ok=True)
            if clm.sandbox:
                before = clm.begin_command()
            res = sandbox.run(base, args["command"], program=clm.program.within(10))
            if clm.sandbox:
                res["context"] = clm.apply_edit(before)
                if res["context"] != "Context unchanged.":
                    self.s.log(
                        aid,
                        "edit",
                        res["context"],
                        {"before": before, "after": clm.mirror.read_text()},
                    )
            return res
        if name == "set_wakeup":
            due = time.time() + max(1, min(31536000, args["seconds"]))
            self.s.execute(
                "UPDATE agents SET due=?,reason=? WHERE id=?", due, args["reason"], aid
            )
            return {"due": due}
        if name == "source":
            rec = self.assets.live(**args)
            self.assets.allow(aid, rec)
            return rec
        if name == "install" and "html_file" in args:
            args = args.copy()
            path = args.pop("html_file").removeprefix("/work/")
            if args.get("kind") != "app" or "html" in args:
                raise ValueError("html_file 仅用于应用，不能同时指定 html")
            # Take a snapshot from the caller's bash workspace. The application
            # retains its own isolated directory, even when restored later.
            try:
                args["html"] = read_local(clm.path / "files", path, 800_000).decode(
                    "utf-8"
                )
            except (OSError, ValueError):
                raise ValueError("请提供 /work 内可读取的 UTF-8 HTML 文件") from None
        if name == "spawn":
            return self.spawn(parent=aid, **args)
        if name == "agents":
            return self.s.all(
                "SELECT id,parent,status,name,substr(result,1,500) result FROM agents WHERE notify!=-1"
            )
        if name == "message":
            return self.send(args["agent"], args["text"], aid)
        if name == "stop":
            return self.control(args["agent"], "stop", aid)
        if name == "share":
            return self.assets.share(aid, args["name"], args["agent"], args["grant"])
        fn = {
            "goal": self.goal,
            "install": self.assets.install,
            "restore": self.assets.activate,
        }
        return fn[name](aid, **args)
