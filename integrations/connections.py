"""Owner-configured destinations only. Credentials never enter agent state."""

import os
import re
from contextlib import nullcontext
from threading import Lock
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool

from mimico.assets import valid
from mimico.llm import ChatModel, model_limits
from mimico.providers import configured_limits

from .credential_reuse import service_policy
from .vault import Vault


def add_service(
    app, name, *, label, host, fields, configure, connected, notice=None, reuse=None
):
    """A trusted extension owns its secrets. Expose only labels and status."""
    if not hasattr(app.state, "services"):
        app.state.services = {}
    if not fields or valid(name) in app.state.services:
        raise ValueError("Duplicate or invalid connection")
    for key in fields:
        valid(key)
    if reuse is not None:
        if not hasattr(app.state, "service_reuse"):
            app.state.service_reuse = {}
        app.state.service_reuse[name] = service_policy(reuse, fields)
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
    # Some trusted hosts attach a service between create() and server startup.
    restore = getattr(app.state, "restore_service", None)
    if restore:
        restore(name)


def _valid_key(key):
    return (
        isinstance(key, str)
        and len(key) <= 8192
        and key.isascii()
        and key.isprintable()
        and " " not in key
    )


def _model_target(base, model, *, allow_http=False):
    # Both fields are displayed in the owner console. Only the key is secret.
    if not isinstance(base, str) or not isinstance(model, str):
        raise ValueError
    base, model = base.strip().rstrip("/"), model.strip()
    if (
        len(base) > 2048
        or len(model) > 256
        or not model.isprintable()
        or not base.isprintable()
        or re.search(r"[\s\\?#]", base)
        or re.search(
            r"\b(?:sk-|gh[pousr]_|github_pat_|tvly-)[\w-]{14,}", base + " " + model
        )
    ):
        raise ValueError
    if base:
        url = urlsplit(base)
        # Check both parsers before accepting a new destination. ChatModel
        # appends /chat/completions and does not follow redirects.
        if (
            not url.hostname
            or url.username is not None
            or url.port == 0
            or url.netloc.endswith(":")
            or "%" in url.netloc
            or url.path.lower().endswith("/chat/completions")
            or (
                url.scheme != "https"
                and not (
                    allow_http
                    and url.scheme == "http"
                    and url.hostname in ("localhost", "127.0.0.1", "::1")
                )
            )
            or httpx.URL(base).host != url.hostname
        ):
            raise ValueError
    return {"id": model, "base": base}


def register(app):
    engine = app.state.engine
    assets = engine.assets
    lock = Lock()
    vault = Vault(engine.s.home)

    def persist(name, value):
        try:
            vault.save(name, value)
        except OSError:
            raise HTTPException(503, "Could not save owner connections") from None

    # A provider already supplied by the host remains under host control.
    defaults = default_limits = None
    if engine.model is None:
        defaults = _model_target(
            os.getenv("OPENAI_BASE_URL", ""),
            os.getenv("MIMICO_MODEL", ""),
            allow_http=True,
        )
        default_limits = configured_limits()
        defaults.update(default_limits)
    target = defaults
    owner_model = None
    tools = {
        name: urlsplit(spec["url"]).hostname
        for name, spec in assets.external.items()
        if spec.get("token_env")
        and spec.get("url", "").startswith("https://")
        and not spec.get("handler")
        and not os.getenv(spec["token_env"])
    }
    app.state.connections = True

    def service_status(public, connected):
        grants = getattr(app.state, "tool_grants", None)
        item = {**public, "active": bool(connected())}
        if grants:
            with lock:
                item["dependents"] = grants.dependents(public["id"])
        return item

    @app.get("/api/connections")
    def status():
        service = getattr(app.state, "web_search", None)
        return {
            "persistent": vault.persistent,
            "model": target,
            "model_defaults": default_limits,
            "services": [
                service_status(public, connected)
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
        fields = data.keys() - {"provider", "key", "clear"}
        if provider == "model":
            if fields and (
                clear
                or not {"base", "model"}
                <= fields
                <= {"base", "model", "context_window", "max_tokens"}
            ):
                raise invalid
            return await run_in_threadpool(set_model, data, key, clear, invalid)
        if fields:
            raise invalid
        if provider.startswith("service/") and clear:
            return await run_in_threadpool(set_fields, provider, {}, invalid)
        return await run_in_threadpool(apply, provider, key, clear, invalid)

    def set_model(data, key, clear, invalid):
        nonlocal target, owner_model
        with lock:
            if target is None:
                raise invalid
            if clear:
                persist("model", None)
                engine.model = owner_model = None
                return {"ok": True}
            # Older clients send only a key for the original host defaults.
            # Never apply that key to a destination chosen in another tab.
            if "base" not in data and (not key or target != defaults):
                raise invalid
            base = data.get("base", defaults["base"])
            try:
                new = _model_target(
                    base,
                    data.get("model", defaults["id"]),
                    allow_http=base == defaults["base"],
                )
                same = new["id"] == target["id"] and new["base"] == target["base"]
                if not key:
                    # A budget-only edit can reuse the currently bound key.
                    # Never transfer it to a different endpoint or model.
                    current = engine.model
                    if (
                        not same
                        or current is None
                        or current is not owner_model
                        or current.base != new["base"]
                        or current.model != new["id"]
                        or not (data.keys() & {"context_window", "max_tokens"})
                    ):
                        raise ValueError
                    key = current.key
                prior = target if same else defaults
                limits = model_limits(
                    data.get("context_window", prior["context_window"]),
                    data.get("max_tokens", prior["max_tokens"]),
                )
                if (
                    not new["id"]
                    or not new["base"]
                    or (len(key) >= 8 and (key in new["base"] or key in new["id"]))
                ):
                    raise ValueError
                model = ChatModel(
                    new["id"],
                    api_key=key,
                    base_url=new["base"],
                    **limits,
                    options={"parallel_tool_calls": False},
                    trust_env=os.getenv("MIMICO_MODEL_TRUST_ENV") == "1",
                )
            except (ValueError, httpx.InvalidURL):
                raise invalid from None
            persist(
                "model", {"base": new["base"], "model": new["id"], "key": key, **limits}
            )
            engine.model = owner_model = model
            target = {**new, **limits}
            return {"ok": True}

    def set_fields(provider, values, invalid):
        if not isinstance(provider, str) or not provider.startswith("service/"):
            raise invalid
        service = getattr(app.state, "services", {}).get(provider[8:])
        if not service or not isinstance(values, dict):
            raise invalid
        public, configure, connected = service
        if values and (
            values.keys() != public["fields"].keys()
            or not all(_valid_key(key) and key for key in values.values())
        ):
            raise invalid
        grants = getattr(app.state, "tool_grants", None)
        policy = getattr(app.state, "service_reuse", {}).get(provider[8:])
        with grants.connections[provider] if grants else nullcontext(), lock:
            try:
                configure(dict(values))
            except Exception:  # noqa: BLE001 - Keep plugin errors and credentials private.
                # Never return a plugin response, exception body or credential.
                raise invalid from None
            record = (
                {"host": public["host"], "fields": values, "generation": uuid4().hex}
                if values
                else None
            )
            try:
                persist(provider, record)
            except HTTPException:
                previous = service_fields(public)
                try:
                    configure(dict(previous))
                except Exception:  # noqa: BLE001 - Keep plugin errors and credentials private.
                    raise HTTPException(503, "Could not restore service") from None
                raise
            if grants and policy:
                grants.set_service(public, policy, connected, record)
        return {"ok": True}

    def tool_binding(name):
        spec = assets.external[name]
        return {"url": spec["url"], "token_env": spec["token_env"]}

    def service_fields(public):
        saved = vault.get(public["id"])
        if (
            saved
            and saved["host"] == public["host"]
            and saved["fields"].keys() == public["fields"].keys()
        ):
            return saved["fields"]
        return {}

    def apply(provider, key, clear, invalid):
        service = getattr(app.state, "web_search", None)
        with lock:
            if (
                provider.startswith("tool/")
                and provider[5:] in tools
                and (key or clear)
            ):
                name = provider[5:]
                persist(provider, None if clear else {**tool_binding(name), "key": key})
                if clear:
                    assets.bearer_tokens.pop(name, None)
                else:
                    assets.bearer_tokens[name] = key
            elif service and not clear:
                try:
                    service.configure(
                        provider,
                        key,
                        before_change=lambda url: persist(
                            "search", {"provider": provider, "url": url, "key": key}
                        ),
                    )
                except (ValueError, KeyError):
                    raise invalid from None
            else:
                raise invalid
        return {"ok": True}

    def restore_service(name):
        public, configure, connected = app.state.services[name]
        grants = getattr(app.state, "tool_grants", None)
        policy = getattr(app.state, "service_reuse", {}).get(name)
        with grants.connections[public["id"]] if grants else nullcontext(), lock:
            values = service_fields(public)
            if not values or connected():
                return
            try:
                configure(dict(values))
            except Exception:  # noqa: BLE001 - Keep plugin errors and credentials private.
                raise RuntimeError("Could not restore owner service") from None
            if grants and policy and connected():
                grants.set_service(public, policy, connected, vault.get(public["id"]))

    def restore():
        # Host-configured connections have priority. Never move a saved credential
        # to a new destination, even if the extension kept its old display name.
        saved = vault.get("model")
        if saved and defaults is not None and engine.model is None:
            base = saved["base"]
            if base.startswith("https://") or base == defaults["base"]:
                invalid = RuntimeError("Invalid saved model")
                set_model(saved, saved["key"], False, invalid)

        for name in tools:
            saved = vault.get("tool/" + name)
            if saved and tool_binding(name).items() <= saved.items():
                assets.bearer_tokens[name] = saved["key"]

        search = getattr(app.state, "web_search", None)
        saved = vault.get("search")
        if saved and search:
            if search.destination(saved["provider"]) == saved["url"]:
                search.configure(saved["provider"], saved["key"])
            else:
                search.configure("off")

        for name in getattr(app.state, "services", {}):
            restore_service(name)
        app.state.restore_service = restore_service

    if vault.persistent:
        app.state.after_extensions.append(restore)

    if engine.dsh_root and engine.public_web:
        from .http_tools import register as register_http_tools

        register_http_tools(app, vault, lock)
