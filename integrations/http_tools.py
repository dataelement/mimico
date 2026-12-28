"""Agent-defined HTTPS operations. Only the owner can supply credentials."""

import json
import re
from contextlib import closing
from copy import copy, deepcopy
from urllib.parse import quote, urlencode, urlsplit
from uuid import uuid4

from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool

from mimico import egress, protocol
from mimico.assets import valid
from mimico.store import dump

from .connections import _valid_key

_CREATE = "create_http_tool"
_HELP = (
    "When an external API needs a key or access token, use this first. "
    "Define one fixed HTTPS operation and describe its purpose in the owner's language. "
    "Specify only credential header names: Authorization/bearer or API key headers/raw. "
    "The owner gets a secure Connect card in chat. Never ask for credentials in chat, "
    "files, source or environment variables. Wait for connection before using the tool. "
    "This handles existing tokens, not OAuth grants, refresh or signing."
)
_FIELD = {
    "type": "object",
    "properties": {
        "header": {"type": "string", "minLength": 1, "maxLength": 64},
        "scheme": {"enum": ["bearer", "raw"], "type": "string"},
    },
    "required": ["header", "scheme"],
    "additionalProperties": False,
}
_SPEC = {
    "type": "object",
    "properties": {
        "name": {"type": "string", "pattern": "^[a-z][a-z0-9_-]{0,47}$"},
        "title": {"type": "string", "minLength": 1, "maxLength": 80},
        "description": {"type": "string", "minLength": 1, "maxLength": 400},
        "url": {
            "type": "string",
            "maxLength": 512,
            "description": "HTTPS URL without query or credentials",
        },
        "method": {"type": "string", "enum": ["GET", "POST", "PUT", "PATCH", "DELETE"]},
        "fields": {"type": "array", "items": _FIELD, "minItems": 1, "maxItems": 4},
    },
    "required": ["name", "title", "description", "url", "method", "fields"],
    "additionalProperties": False,
}
_RAW = re.compile(
    r"(?:[a-z][a-z0-9]*-)*(?:api-?key|key|token|secret|key-id|client-id|access-key-id)"
)
_RESPONSE_LIMIT = 1 << 20


def _validate(spec):
    protocol.validate(_SPEC, spec)
    if valid(spec["name"]) in (_CREATE, "web_search") or spec["name"].startswith(
        "runtime-"
    ):
        raise ValueError("Choose another tool name")
    if any(
        not spec[k].strip() or not spec[k].isprintable()
        for k in ("title", "description")
    ):
        raise ValueError("Use a short plain text title and description")
    url = urlsplit(spec["url"])
    if (
        not url.hostname
        or not egress.public_hostname(url.hostname)
        or spec["url"] != f"https://{url.hostname}{url.path}"
        or not re.fullmatch(r"[A-Za-z0-9_./~-]*", url.path)
        or "//" in url.path
        or set(url.path.split("/")) & {".", ".."}
    ):
        raise ValueError("Use a fixed public HTTPS URL without credentials or query")
    seen = set()
    for field in spec["fields"]:
        key = field["header"].lower()
        if (
            key in seen
            or not field["header"].isascii()
            or (field["scheme"] == "bearer" and key != "authorization")
            or (
                field["scheme"] == "raw"
                and (
                    not _RAW.fullmatch(key)
                    or key.startswith(("proxy-", "x-forwarded-", "content-", "sec-"))
                )
            )
        ):
            raise ValueError("Use Authorization/bearer or distinct API key headers/raw")
        seen.add(key)


def _parameters(method):
    props = {
        "query": {
            "type": "object",
            "additionalProperties": {"type": ["string", "number", "boolean"]},
        }
    }
    if method in ("POST", "PUT", "PATCH"):
        props["body"] = {"type": "object", "description": "JSON request body"}
    return {"type": "object", "properties": props, "additionalProperties": False}


def _request(spec, fields, payload):
    """One request, no redirect or automatic retry. Never forward raw provider errors."""
    url = urlsplit(spec["url"])
    path = url.path or "/"
    if payload.get("query"):
        path += "?" + urlencode(payload["query"])
    headers = {"Accept": "application/json"}
    body = None
    if "body" in payload:
        headers["Content-Type"] = "application/json"
        body = dump(payload["body"]).encode()
    for field in spec["fields"]:
        key = field["header"]
        prefix = "Bearer " if field["scheme"] == "bearer" else ""
        headers[key] = prefix + fields[key]
    with closing(egress.PublicHTTPSConnection(url.hostname, timeout=15)) as client:
        client.request(spec["method"], path, body=body, headers=headers)
        response = client.getresponse()
        status = response.status
        if not 200 <= status < 300:
            return {"status": status}
        raw = response.read(_RESPONSE_LIMIT + 1)
    if len(raw) > _RESPONSE_LIMIT:
        return {"status": status, "error": "Response exceeds 1 MiB"}
    text = raw.decode()
    data = json.loads(text) if text else None
    normalized = dump(data)
    for secret in fields.values():
        if any(
            value in text or value in normalized
            for value in (secret, quote(secret, safe=""), dump(secret)[1:-1])
        ):
            return {"status": status, "error": "Response withheld: credential echo"}
    return {"status": status, "data": data}


def register(app, vault, lock):
    engine = app.state.engine
    assets = engine.assets
    records = engine.s.setting("http_tools", {})
    credentials = {}
    revisions = {}

    def public():
        with lock:
            return [
                dict(
                    **row["spec"],
                    connected=name in credentials,
                    rejected=bool(row.get("rejected")),
                    requested=row["requested"],
                    revision=revisions[name],
                    persistent=vault.persistent,
                )
                for name, row in records.items()
            ]

    def invoke(spec, params, payload):
        protocol.validate(params, payload)
        name = spec["name"]
        # Assets.invoke serializes each operation with replacement and revocation.
        fields = credentials.get(name)
        if not fields:
            return {
                "connection_required": True,
                "requested": records[name]["requested"],
                "message": "Wait for the owner to connect this tool in the console.",
            }
        try:
            result = _request(spec, fields, payload)
        except Exception:  # noqa: BLE001 - Never forward exceptions from the external service.
            return {"error": "No usable response. Check the outcome before retrying."}
        if result["status"] == 401:
            # Suspend this binding and show the card again. Only the owner
            # may replace or remove a stored credential.
            with lock:
                credentials.pop(name, None)
                revisions[name] = uuid4().hex
                records[name]["rejected"] = True
                engine.s.set("http_tools", records)
            result["message"] = (
                "Credential rejected. Wait for the owner to reconnect using the card in chat."
            )
        return result

    def registry_for(spec):
        # Do not mutate an iterator being read by the model or the UI.
        registry = copy(assets)
        registry.external = assets.external.copy()
        params = _parameters(spec["method"])
        registry.attach(
            spec["name"],
            f"{spec['method']} {spec['url']} — {spec['description']}",
            lambda payload: invoke(spec, params, payload),
            parameters=params,
        )
        return registry.external

    def create(spec):
        _validate(spec)
        name = spec["name"]
        # A nested program may already own an asset lock. Never wait on another.
        guard = assets.locks[name]
        if not guard.acquire(blocking=False):
            raise ValueError("Tool busy")
        try:
            with lock:
                if name in records:
                    if records[name]["spec"] != spec:
                        raise ValueError(
                            "A tool's destination and fields cannot be changed. Choose a new name."
                        )
                else:
                    if len(records) >= 64:
                        raise ValueError("Too many HTTPS tools")
                    spec = deepcopy(spec)
                    registry = registry_for(spec)
                    row = {"spec": spec, "requested": True}
                    engine.s.set("http_tools", {**records, name: row})
                    records[name] = row
                    revisions[name] = uuid4().hex
                    assets.external = registry
                if name in credentials:
                    message = "Already connected. Use the existing tool within the owner's permissions."
                elif records[name]["requested"]:
                    message = "A connection card is visible in chat. Wait for confirmation. Do not request environment variables."
                else:
                    message = "The owner declined or revoked access. Respect that decision. Only the owner can reconnect in Tools."
                return {
                    "name": name,
                    "connected": name in credentials,
                    "requested": records[name]["requested"],
                    "message": message,
                }
        finally:
            guard.release()

    def restore():
        for name, row in records.items():
            spec = row["spec"]
            _validate(spec)
            if name != spec["name"]:
                raise ValueError("Mismatched HTTPS tool name")
            assets.external = registry_for(spec)
            revisions[name] = uuid4().hex
            saved = vault.get("http_tool/" + name)
            if (
                saved
                and saved["spec"] == spec
                and row["requested"]
                and not row.get("rejected")
            ):
                credentials[name] = saved["fields"]

    def update(name, body):
        if name not in records:
            raise HTTPException(404, "Unknown tool")
        with assets.locks[name], lock:
            if body.get("revision") != revisions[name]:
                raise HTTPException(409, "Review the current connection request")
            spec = records[name]["spec"]
            clear = body.get("clear") is True
            fields = body.get("fields")
            if not (
                clear
                and set(body) == {"revision", "clear"}
                or (
                    set(body) == {"revision", "fields"}
                    and isinstance(fields, dict)
                    and fields.keys() == {f["header"] for f in spec["fields"]}
                    and all(v and _valid_key(v) for v in fields.values())
                )
            ):
                raise HTTPException(400, "Invalid credentials")
            try:
                vault.save(
                    "http_tool/" + name,
                    None if clear else {"spec": spec, "fields": fields},
                )
            except OSError:
                raise HTTPException(503, "Could not save connection") from None
            row = {"spec": spec, "requested": not clear}
            engine.s.set("http_tools", {**records, name: row})
            records[name] = row
            revisions[name] = uuid4().hex
            if clear:
                credentials.pop(name, None)
            else:
                credentials[name] = fields
                engine.send(
                    "root",
                    f"Tool {name} is connected. Use ext_{name} within the existing goal and approvals.",
                    sender="connection",
                )
        return {"ok": True}

    @app.post("/api/tool-connections/{name}")
    async def save(name: str, request: Request):
        invalid = HTTPException(400, "Invalid connection request")
        if (
            request.headers.get("content-type", "").split(";")[0].strip()
            != "application/json"
        ):
            raise invalid
        try:
            body = await request.json()
        except (ValueError, RecursionError):
            raise invalid from None
        if not isinstance(body, dict):
            raise invalid
        return await run_in_threadpool(update, name, body)

    app.state.tool_connections = public
    # Respect tools already installed under this name on older instances.
    creator = _CREATE
    suffix = 1
    while (
        creator in assets.external
        or creator in records
        or engine.s.all("SELECT 1 FROM versions WHERE name=?", creator)
    ):
        suffix += 1
        creator = f"{_CREATE}_{suffix}"
    assets.attach(creator, _HELP, create, parameters=_SPEC)
    assets.external[creator]["internal"] = True
    app.state.after_extensions.append(restore)
