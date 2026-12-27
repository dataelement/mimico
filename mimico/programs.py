"""Host-side dispatch for the Python SDK. Identity never comes from a request."""

import copy
import json
import time
from types import SimpleNamespace

from . import protocol

MAX_REQUESTS = 4096
MAX_DEPTH = 8


class Rejected(Exception):
    """Fixed messages safe to show before a tool has executed."""


class Program:
    """One agent invocation. Nested tools share its budget and narrow its authority."""

    def __init__(self, engine, aid, base, schema):
        self.engine = engine
        self.aid = aid
        self.context = SimpleNamespace(path=base)
        self.core = {
            "core." + fn["name"]: fn
            for item in schema
            if (fn := item["function"])["name"] not in ("bash", "invoke")
            and not fn["name"].startswith("ext_")
        }
        self.chain = ()
        self.budget = iter(range(MAX_REQUESTS))
        self.deadline = time.monotonic() + 900

    def within(self, seconds):
        child = copy.copy(self)
        child.deadline = min(self.deadline, time.monotonic() + seconds)
        return child

    def enter(self, asset):
        if len(self.chain) >= MAX_DEPTH or any(
            item["name"] == asset["name"] for item in self.chain
        ):
            raise ValueError("Circular or too deeply nested tool call")
        child = self.within(8)
        child.chain = self.chain + (asset,)
        return child

    def check(self):
        s = self.engine.s
        if (
            self.engine.exiting
            or time.monotonic() >= self.deadline
            or s.agent(self.aid)["status"] != "running"
            or s.all("SELECT 1 FROM inbox WHERE agent=? AND sender='human'", self.aid)
        ):
            raise Rejected("Agent interrupted or time limit reached")
        # Recheck every hop. Revoking a middle grant must stop the whole chain.
        actors = {self.aid}
        for rec in self.chain:
            for actor in actors:
                self.engine.assets.allow(actor, rec)
            actors.add(rec["owner"])

    def _catalog(self):
        assets = self.engine.assets
        others = {rec["owner"] for rec in self.chain} - {self.aid}
        # A shared program cannot borrow either its owner's or its caller's powers.
        names = {r["name"]: r for r in assets.catalog(self.aid)}
        for actor in others:
            allowed = {r["name"] for r in assets.catalog(actor)}
            names = {k: v for k, v in names.items() if k in allowed}
        result = {
            name: {
                "name": name,
                "description": item["description"],
                "parameters": item.get("parameters") or {"type": "object"},
            }
            for name, item in names.items()
        }
        if not others:
            for key, fn in self.core.items():
                # Do not replace running code while holding a program's asset lock.
                if self.chain and key in ("core.install", "core.restore"):
                    continue
                result[key] = dict(fn, name=key)
        return result

    def _dispatch(self, request):
        self.check()
        catalog = self._catalog()
        op = request.get("op")
        if op == "list" and set(request) == {"id", "op"}:
            return sorted(catalog)
        name = request.get("name")
        if not isinstance(name, str) or name not in catalog:
            raise Rejected("Tool unavailable. Check tools.list().")
        if op == "describe" and set(request) == {"id", "op", "name"}:
            return catalog[name]
        args = request.get("args")
        if (
            op != "call"
            or not isinstance(args, dict)
            or set(request) != {"id", "op", "name", "args"}
        ):
            raise Rejected("Expected a tool name and a JSON object")
        spec = catalog[name]
        try:
            protocol.validate(spec["parameters"], args)
        except ValueError:
            raise Rejected("Invalid arguments. Check tools.describe(name).") from None
        # Persist the action before dispatch. Do not copy arbitrary service data
        # into the log, a session transcript, or a model response.
        store = self.engine.s
        store.log(self.aid, "call", name, {"program": [r["name"] for r in self.chain]})
        try:
            if name in self.core:
                result = self.engine.tool(
                    self.aid, self.core[name]["name"], args, self.context
                )
            else:
                result = self.engine.assets.invoke(self.aid, name, args, program=self)
        except Exception:
            store.log(self.aid, "warning", name, {"program": "unconfirmed"})
            raise
        store.log(self.aid, "tool", name, {"program": "returned"})
        return result

    def __call__(self, request):
        ident = request.get("id") if isinstance(request, dict) else None
        if not isinstance(ident, str) or not ident.isascii() or len(ident) != 24:
            return {"ok": False, "error": "Invalid program request"}
        if next(self.budget, None) is None:
            return {"id": ident, "ok": False, "error": "Program request limit reached"}
        try:
            if _size(request) > 256 * 1024:
                raise Rejected("Request exceeds 256 KiB")
            result = self._dispatch(request)
            response = {"id": ident, "ok": True, "result": result}
            if _size(response) >= 8 * 1024 * 1024:
                return {
                    "id": ident,
                    "ok": False,
                    "error": "Tool ran. Result exceeds 8 MiB.",
                }
            return response
        except Rejected as exc:
            return {"id": ident, "ok": False, "error": str(exc)}
        except Exception:  # noqa: BLE001 - adapters can include secrets in errors
            return {
                "id": ident,
                "ok": False,
                "error": "No confirmed result. Check before retrying.",
            }


def _size(value):
    return len(
        json.dumps(
            value, allow_nan=False, ensure_ascii=False, separators=(",", ":")
        ).encode()
    )
