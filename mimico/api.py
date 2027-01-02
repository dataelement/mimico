"""Shared console. Every HTTP route passes through the account boundary."""

import json
import os
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from . import access, chat_images
from .engine import Engine, templates
from .providers import configured
from .store import ROOT


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid")
    agent: str = "root"
    text: str = Field(default="", max_length=16000)
    name: str = ""
    runtime: str = "native"
    template: str | None = None
    seed: str | None = None  # legacy spawn requests
    id: int | None = None
    status: str = ""
    payload: dict = Field(default_factory=dict)
    grant: bool = True


def create(home=None, model=None, *, extensions=(), profile=None):
    base = Path(home or os.getenv("MIMICO_HOME", ROOT / ".var"))
    template = os.getenv("MIMICO_TEMPLATE") or os.getenv("MIMICO_SEED", "default")
    engine = Engine(base, model or configured(), template=template, profile=profile)
    s = engine.s

    @asynccontextmanager
    async def lifespan(app):
        engine.start()
        try:
            yield
        finally:
            engine.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.engine = engine
    app.include_router(engine.relay.router)
    try:
        accounts = access.register(app, s.home)
    except Exception:
        engine.close()
        raise

    @app.middleware("http")
    async def guard(req: Request, call_next):
        path = req.scope["path"]
        if path.startswith("/api/") and not access.worker(req):
            if req.headers.get("X-Mimico") != "console" or req.headers.get(
                "sec-fetch-site", "same-origin"
            ) not in ("same-origin", "none"):
                return JSONResponse({"detail": "请从控制台操作"}, 403)
            upload = path == "/api/chat"
            limit = chat_images.MAX_REQUEST if upload else 600000
            try:
                length = int(req.headers.get("content-length", "0"))
            except ValueError:
                return JSONResponse({"detail": "invalid_request"}, 400)
            if length > limit:
                return JSONResponse(
                    {"detail": "image_limit" if upload else "请求过大"}, 413
                )
        denial = await access.authorize(req, accounts)
        if denial is not None:
            return denial
        res = await call_next(req)
        res.headers["Cache-Control"] = "no-store"
        res.headers["X-Content-Type-Options"] = "nosniff"
        res.headers["Referrer-Policy"] = "no-referrer"
        res.headers["Content-Security-Policy"] = (
            "default-src 'none'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-src 'self' blob:; base-uri 'none'; form-action 'none'; frame-ancestors 'self'"
        )
        if path == "/auth.html":
            # Sign-in needs neither inline scripts nor dashboard frames.
            res.headers["Content-Security-Policy"] = (
                "default-src 'self'; script-src 'self'; object-src 'none'; "
                "frame-src 'none'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
            )
        return res

    @app.exception_handler(ValueError)
    async def bad(req, e):
        return JSONResponse({"detail": str(e)[:500]}, 400)

    @app.exception_handler(KeyError)
    async def missing(req, e):
        return JSONResponse({"detail": "记录不存在"}, 404)

    def latest(kind, now):
        rows = s.all(
            "SELECT id,ts,agent,text,detail FROM events WHERE agent='root' AND kind=? "
            "ORDER BY id DESC LIMIT 1",
            kind,
        )
        if not rows:
            return None
        event = rows[0]
        detail = event.pop("detail")
        if kind == "expression":
            if now - event["ts"] >= 40:
                return None
            event["frames"] = json.loads(detail or "{}").get("frames", [])
        return event

    def event_summaries(before=None):
        # A goal is logged on the lead agent even when a human submitted it.
        # Use the actor for this change, not the goal's original creator.
        rows = s.all(
            """SELECT id,ts,agent,kind,text,
               CASE WHEN kind IN ('goal','feedback') AND json_valid(detail)
                    THEN detail END AS metadata
               FROM events """
            + ("WHERE id < ? " if before is not None else "")
            + "ORDER BY id DESC LIMIT 120",
            *(() if before is None else (before,)),
        )
        for row in rows:
            metadata = json.loads(row.pop("metadata") or "{}")
            if not isinstance(metadata, dict):
                continue
            if row["kind"] == "goal" and metadata.get("author") in ("human", "root"):
                row["author"] = metadata["author"]
            if metadata.get("account"):
                row["account"] = metadata["account"]
            if metadata.get("images") and metadata.get("client_id"):
                row["images"] = metadata["images"]
                row["client_id"] = metadata["client_id"]
        return rows

    @app.get("/api/state")
    def state(request: Request):
        restricted = access.member(request)
        now = time.time()
        return dict(
            time=now,
            user=request.state.account,
            start_page=None if restricted else getattr(app.state, "start_page", None),
            connections=False
            if restricted
            else getattr(app.state, "connections", False),
            tool_connections=[]
            if restricted
            else getattr(app.state, "tool_connections", list)(),
            contact=latest("contact", now),
            expression=latest("expression", now),
            model=getattr(engine.model, "model", None),
            harness=engine.dsh,
            profile="mimico" if engine.dsh_root else None,
            templates={} if restricted or engine.dsh_root else templates(),
            sandbox=engine.ready,
            max_agents=engine.max_agents,
            max_turns=engine.limit,
            agents=s.all("""SELECT id,parent,runtime,name,status,ts,task,reason,job,due,seed AS template,wakes,turns,cost,step,result,(notify=-1) AS sample,example_version,
            coalesce(json_extract(checkpoint,'$.edits'),0) edits FROM agents ORDER BY rowid"""),
            goals=s.all("SELECT * FROM goals ORDER BY id DESC"),
            events=event_summaries(),
            assets=s.all(
                "SELECT id,ts,name,title,description,kind,active,owner,example_id FROM versions "
                + ("WHERE active AND kind='app' " if restricted else "")
                + "ORDER BY id DESC"
            ),
            grants=[]
            if restricted
            else s.all("""SELECT name,agent FROM grants
                WHERE agent NOT IN (SELECT id FROM agents WHERE notify=-1)
                UNION ALL SELECT v.name,a.id FROM versions v JOIN agents a
                ON a.example_version=v.id WHERE v.active AND a.notify=-1"""),
            environment=[]
            if restricted
            else [
                {k: v[k] for k in ("name", "description")}
                for v in engine.assets.external.values()
                if not v.get("internal")
            ],
            relay={} if restricted else engine.relay.snapshot(),
            examples=[]
            if restricted
            else [
                dict(json.loads(p.read_text()), id=p.parent.name)
                for p in sorted((ROOT / "examples").glob("*/meta.json"))
            ],
        )

    @app.get("/api/events/{eid}")
    def event(eid: int, request: Request):
        event = s.one("SELECT * FROM events WHERE id=?", eid)
        if event["kind"] in ("feedback", "goal"):
            metadata = json.loads(event["detail"] or "{}")
            if isinstance(metadata, dict) and metadata.get("account"):
                event["account"] = metadata["account"]
        if access.member(request):
            event.pop("detail", None)
        return event

    @app.get("/api/events")
    def events(before: int):
        return event_summaries(before)

    @app.get("/api/context/{aid}")
    def context(aid: str):
        a = s.agent(aid)
        snap = json.loads(a["checkpoint"] or "{}")
        for m in snap.get("messages", []):
            m.pop("reasoning_content", None)
        return snap

    @app.get("/api/version/{vid}")
    def version(vid: int, request: Request):
        version = s.one("SELECT * FROM versions WHERE id=?", vid)
        if access.member(request):
            if version["kind"] != "app" or not version["active"]:
                raise HTTPException(403, "forbidden")
            version.pop("code", None)
        return version

    @app.post("/api/chat")
    async def upload_chat(request: Request):
        # Enforce the limit on the actual stream, including chunked requests.
        raw = bytearray()
        async for chunk in request.stream():
            if len(raw) + len(chunk) > chat_images.MAX_REQUEST:
                raise HTTPException(413, "image_limit")
            raw.extend(chunk)
        return await run_in_threadpool(
            chat_images.submit, engine, raw, access.actor(request)
        )

    @app.get("/api/images/{image_id}")
    def picture(image_id: str, thumbnail: bool = False):
        if thumbnail:
            row = s.one("SELECT thumb FROM chat_images WHERE id=?", image_id)
            return Response(row["thumb"], media_type="image/webp")
        row = s.one("SELECT mime,body FROM chat_images WHERE id=?", image_id)
        return Response(row["body"], media_type=row["mime"])

    @app.post("/api/action/{act}")
    def action(act: str, b: Action, request: Request):
        if access.member(request):
            if act == "goal" and (
                b.id is not None or b.name or b.status not in ("", "active")
            ):
                raise HTTPException(403, "forbidden")
            if act == "invoke" and not s.all(
                "SELECT 1 FROM versions WHERE id=? AND name=? AND active AND kind='app'",
                b.id,
                b.name,
            ):
                raise HTTPException(403, "forbidden")
        if act == "goal":
            return engine.goal(
                title=b.text,
                id=b.id,
                status=b.status or "active",
                example=b.name or None,
                account=access.actor(request),
            )
        if act == "feedback":
            return engine.send(b.agent, b.text, account=access.actor(request))
        if act in ("pause", "resume", "wake", "stop"):
            return engine.control(b.agent, act)
        if act == "spawn":
            return engine.spawn(
                b.name, b.text, b.runtime, template=b.template, seed=b.seed
            )
        if act == "workflow":
            return engine.example_run(b.name)
        if act == "example":
            return engine.assets.example(b.name)
        if act == "restore":
            return engine.assets.activate("root", b.id)
        if act == "share":
            return engine.assets.share("root", b.name, b.agent, b.grant)
        if act == "invoke":
            return dict(output=engine.assets.invoke_version(b.name, b.id, b.payload))
        if act == "install":
            if not set(b.payload).issubset(
                {"name", "title", "code", "html", "description", "kind", "probe"}
            ):
                raise ValueError("未知字段")
            try:
                actor = "root"
                if b.payload.get("kind") == "runtime":
                    actor = engine.assets.live(b.payload.get("name", ""))["owner"]
                    s.log("root", "control", "人工更新运行程序", {"agent": actor})
                return engine.assets.install(actor, **b.payload)
            except TypeError:
                raise ValueError("请输入完整源代码信息") from None
        raise HTTPException(404)

    # Only the host chooses which code runs outside the agent sandbox.
    app.state.after_extensions = []
    try:
        for register in extensions:
            register(app)
        # Resolve dependencies before any pending wake-up can run.
        for ready in app.state.after_extensions:
            ready()
    except Exception:
        engine.close()
        raise
    app.mount("/examples/ui", StaticFiles(directory=ROOT / "examples" / "ui"))
    app.mount("/", StaticFiles(directory=ROOT / "web", html=True))
    return app
