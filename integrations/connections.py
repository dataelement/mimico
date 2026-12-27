"""Owner-configured destinations only. Session credentials never enter agent state."""

import os
from threading import Lock
from urllib.parse import urlsplit

from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool

from mimico.assets import valid
from mimico.llm import ChatModel


def add_service(app, name, *, label, host, fields, configure, connected, notice=None):
    """A trusted extension owns its secrets. Expose only labels and status."""
    if not hasattr(app.state, "services"):
        app.state.services = {}
    if not fields or valid(name) in app.state.services:
        raise ValueError("Duplicate or invalid connection")
    for key in fields:
        valid(key)
    app.state.services[name] = (
        {
            "id": "service/" + name,
            "name": label,
            "host": host,
            "fields": dict(fields),
            "notice": notice or {},
        },
        configure,
        connected,
    )


def _valid_key(key):
    return (
        isinstance(key, str)
        and len(key) <= 8192
        and key.isascii()
        and key.isprintable()
        and " " not in key
    )


def register(app):
    engine = app.state.engine
    assets = engine.assets
    lock = Lock()
    model = os.getenv("MIMICO_MODEL")
    base = os.getenv("OPENAI_BASE_URL", "").rstrip("/")
    # A provider already supplied by the host remains under host control.
    target = None
    if engine.model is None and model and base:
        ChatModel(model, base_url=base, api_key="validation")
        target = {"id": model, "base": base}
    tools = {
        name: urlsplit(spec["url"]).hostname
        for name, spec in assets.external.items()
        if spec.get("token_env")
        and spec.get("url", "").startswith("https://")
        and not spec.get("handler")
        and not os.getenv(spec["token_env"])
    }
    app.state.connections = True

    @app.get("/api/connections")
    def status():
        service = getattr(app.state, "web_search", None)
        return {
            "model": target,
            "services": [
                {**public, "active": bool(connected())}
                for public, _, connected in getattr(app.state, "services", {}).values()
            ],
            "connected": engine.model is not None,
            "search": service.status() if service else None,
            "tools": [
                {"id": name, "host": host, "connected": name in assets.bearer_tokens}
                for name, host in tools.items()
            ],
        }

    @app.post("/api/connections")
    async def configure(request: Request):
        # Don't let request validation errors reflect any part of the submitted body.
        invalid = HTTPException(400, "Invalid connection settings")
        if (
            request.headers.get("content-type", "").split(";")[0].strip()
            != "application/json"
        ):
            raise invalid
        try:
            data = await request.json()
        except (ValueError, RecursionError):
            raise invalid from None
        if not isinstance(data, dict):
            raise invalid
        if "fields" in data:
            if set(data) != {"provider", "fields"}:
                raise invalid
            if not data["fields"]:
                raise invalid
            return await run_in_threadpool(
                set_fields, data["provider"], data["fields"], invalid
            )
        if data.keys() - {"provider", "key", "clear"}:
            raise invalid
        provider = data.get("provider")
        key = data.get("key", "")
        clear = data.get("clear", False)
        if (
            not isinstance(provider, str)
            or type(clear) is not bool
            or not _valid_key(key)
            or (clear and key)
        ):
            raise invalid
        if provider.startswith("service/") and clear:
            return await run_in_threadpool(set_fields, provider, {}, invalid)
        return await run_in_threadpool(apply, provider, key, clear, invalid)

    def set_fields(provider, values, invalid):
        if not isinstance(provider, str) or not provider.startswith("service/"):
            raise invalid
        service = getattr(app.state, "services", {}).get(provider[8:])
        if not service or not isinstance(values, dict):
            raise invalid
        public, configure, _ = service
        if values and (
            values.keys() != public["fields"].keys()
            or not all(_valid_key(key) and key for key in values.values())
        ):
            raise invalid
        # Never return an upstream response, exception body or credential.
        try:
            with lock:
                configure(values)
        except Exception:  # noqa: BLE001 - plugin errors may contain a secret
            raise invalid from None
        return {"ok": True}

    def apply(provider, key, clear, invalid):
        service = getattr(app.state, "web_search", None)
        with lock:
            if provider == "model" and target and (key or clear):
                engine.model = (
                    None
                    if clear
                    else ChatModel(
                        model,
                        api_key=key,
                        base_url=base,
                        max_tokens=4096,
                        options={"parallel_tool_calls": False},
                        trust_env=os.getenv("MIMICO_MODEL_TRUST_ENV") == "1",
                    )
                )
            elif (
                provider.startswith("tool/")
                and provider[5:] in tools
                and (key or clear)
            ):
                name = provider[5:]
                if clear:
                    assets.bearer_tokens.pop(name, None)
                else:
                    assets.bearer_tokens[name] = key
            elif service and not clear:
                try:
                    service.configure(provider, key)
                except (ValueError, KeyError):
                    raise invalid from None
            else:
                raise invalid
        return {"ok": True}
