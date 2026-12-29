"""Agent-defined HTTPS operations. Only the owner can supply credentials."""

import json
import re
from contextlib import closing
from copy import copy, deepcopy
from urllib.parse import quote, urlencode, urlsplit

from mimico import egress, protocol
from mimico.assets import valid
from mimico.store import dump

from . import oauth2
from .http_endpoint import endpoint
from .tool_grants import ToolGrants, source

_CREATE = "create_http_tool"
_HELP = (
    "When an external API needs a key or access token, use this first. "
    "Define one fixed HTTPS operation and describe its purpose in the owner's language. "
    "Choose fields for existing keys (Authorization/bearer or API key headers/raw), "
    "or oauth2 for browser authorization with PKCE, provider endpoints, client authentication "
    "and the minimum scopes. For another operation on the same API host, use oauth2 "
    "with only connection set to the original OAuth tool name. Each requires owner approval. "
    "For keys and bearer tokens, declare the exact authentication headers. The owner can "
    "reuse a compatible connection on the same host without retyping credentials. "
    "The owner gets a secure Connect card in chat with the callback URL if needed. "
    "Never request secrets in chat, files, code or environment variables. Never pass secret "
    "values to this tool. Wait for owner authorization before use."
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
        "oauth2": {
            "description": "Use instead of fields. Declare a new OAuth grant or reference an existing one.",
            "anyOf": [
                oauth2.SCHEMA,
                {
                    "type": "object",
                    "properties": {
                        "connection": {
                            "type": "string",
                            "pattern": "^[a-z][a-z0-9_-]{0,47}$",
                        }
                    },
                    "required": ["connection"],
                    "additionalProperties": False,
                },
            ],
        },
    },
    "required": ["name", "title", "description", "url", "method"],
    "additionalProperties": False,
}
_RAW = re.compile(
    r"(?:[a-z][a-z0-9]*-)*(?:api-?key|key|token|secret|key-id|client-id|access-key-id)"
)
_RESPONSE_LIMIT = 1 << 20


def _validate(spec, records):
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
    url = endpoint(spec["url"])
    if ("fields" in spec) == ("oauth2" in spec):
        raise ValueError("Choose either fields or oauth2")
    if "oauth2" in spec:
        config = spec["oauth2"]
        if "connection" in config:
            owner = source(spec)
            primary = records.get(owner, {}).get("spec")
            if not primary or "oauth2" not in primary or source(primary) != owner:
                raise ValueError("Reference an original OAuth tool by name")
            if endpoint(primary["url"]).hostname != url.hostname:
                raise ValueError(
                    "An OAuth connection can only be reused on the same API host"
                )
            config = primary["oauth2"]
        oauth2.validate(config)
        if spec["url"].rstrip("/") in (
            config["authorization_url"].rstrip("/"),
            config["token_url"].rstrip("/"),
        ):
            raise ValueError("Use a resource endpoint, not an OAuth endpoint")
        return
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


def _public_result(obj):
    # A resource can unexpectedly issue a *new* token. Checking only for
    # echoes of the current grant would let that token enter model history.
    for key in obj.keys() & {
        "client_secret",
        "access_token",
        "refresh_token",
        "id_token",
    }:
        obj[key] = "[withheld]"
    return obj


def _request(spec, grant, payload):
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
    if "oauth2" in spec:
        tokens = grant["tokens"]
        headers["Authorization"] = "Bearer " + tokens["access_token"]
        sensitive = (
            tokens["access_token"],
            tokens["refresh_token"],
            grant["client_secret"],
        )
    else:
        fields = grant["fields"]
        for field in spec["fields"]:
            key = field["header"]
            prefix = "Bearer " if field["scheme"] == "bearer" else ""
            headers[key] = prefix + fields[key]
        sensitive = fields.values()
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
    data = json.loads(text, object_hook=_public_result) if text else None
    normalized = dump(data)
    for secret in sensitive:
        if secret and any(
            value in text or value in normalized
            for value in (secret, quote(secret, safe=""), dump(secret)[1:-1])
        ):
            return {"status": status, "error": "Response withheld: credential echo"}
    return {"status": status, "data": data}


def register(app, vault, lock):
    engine = app.state.engine
    assets = engine.assets
    grants = ToolGrants(app, vault, lock)
    records = grants.records

    def invoke(spec, params, payload):
        protocol.validate(params, payload)
        return grants.invoke(spec, payload, _request)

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
        _validate(spec, records)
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
                    grants.invalidate(name)
                    assets.external = registry
                if grants.connected(name):
                    message = "Already connected. Use the existing tool within the owner's permissions."
                elif records[name]["requested"]:
                    message = "A connection card is visible in chat. Wait for confirmation. Do not request environment variables."
                else:
                    message = "The owner declined or revoked access. Respect that decision. Only the owner can reconnect in Tools."
                return {
                    "name": name,
                    "connected": grants.connected(name),
                    "requested": records[name]["requested"],
                    "message": message,
                }
        finally:
            guard.release()

    def restore():
        for name, row in records.items():
            spec = row["spec"]
            _validate(spec, records)
            if name != spec["name"]:
                raise ValueError("Mismatched HTTPS tool name")
            assets.external = registry_for(spec)
            grants.restore(name)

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
