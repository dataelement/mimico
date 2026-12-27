"""Owner-configured destinations only. Session credentials never enter agent state."""

import os
from threading import Lock
from urllib.parse import urlsplit

from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool

from mimico.llm import ChatModel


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
        if not isinstance(data, dict) or data.keys() - {"provider", "key", "clear"}:
            raise invalid
        provider = data.get("provider")
        key = data.get("key", "")
        clear = data.get("clear", False)
        if (
            not isinstance(provider, str)
            or type(clear) is not bool
            or not isinstance(key, str)
            or len(key) > 8192
            or (clear and key)
            or (key and (not key.isascii() or not key.isprintable() or " " in key))
        ):
            raise invalid
        return await run_in_threadpool(apply, provider, key, clear, invalid)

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
