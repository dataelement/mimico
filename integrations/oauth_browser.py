"""Short-lived, owner-initiated browser grants. No secrets in callback results."""

import asyncio
import hashlib
import secrets
import time
from urllib.parse import urlsplit

from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse, RedirectResponse

from . import oauth2
from .connections import _valid_key

_TTL = 600


def redirect_path(config):
    # Give each authorization server a distinct redirect URI (mix-up defense).
    endpoints = config["authorization_url"] + "\n" + config["token_url"]
    return "/oauth/callback/" + hashlib.sha256(endpoints.encode()).hexdigest()[:24]


def _origin(request):
    # Use the actual console origin. A tool may not choose a callback address.
    host = request.headers.get("host", "")
    origin = request.url.scheme + "://" + host
    url = urlsplit(origin)
    if (
        url.scheme not in ("https", "http")
        or not url.hostname
        or url.username is not None
        or url.netloc != host
        or url.port == 0
        or not host.isascii()
        or any(c in host for c in "\\% \t\r\n")
        or (
            url.scheme == "http"
            and url.hostname not in ("127.0.0.1", "localhost", "::1")
        )
    ):
        raise ValueError
    return origin


async def owner_data(request):
    error = HTTPException(400, "Invalid connection request")
    if (
        request.headers.get("content-type", "").split(";")[0].strip()
        != "application/json"
    ):
        raise error
    try:
        body = await request.json()
    except (ValueError, RecursionError):
        raise error from None
    if not isinstance(body, dict):
        raise error
    return body


def register(app, grants):
    # Pending app secrets and PKCE verifiers stay in the host process for up
    # to ten minutes. A restart or a second attempt invalidates the old flow.
    pending = {}

    def drop(name, state):
        with grants.lock:
            if pending.get(name, {}).get("state") == state:
                del pending[name]

    @app.post("/api/tool-connections/{name}/oauth/start")
    async def start(name: str, request: Request):
        body = await owner_data(request)
        try:
            origin = _origin(request)
        except ValueError:
            raise HTTPException(400, "Use HTTPS or a loopback console") from None
        # Referrer-Policy: no-referrer can produce Origin: null on same-origin
        # POSTs. In that case require the browser's same-origin Fetch Metadata.
        if request.headers.get("origin") != origin and not (
            request.headers.get("origin") in (None, "null")
            and request.headers.get("sec-fetch-site") == "same-origin"
        ):
            raise HTTPException(403, "Open this connection in the console")
        client_id = body.get("client_id")
        secret = body.get("client_secret", "")
        with grants.lock:
            spec = grants.review(name, body)
            config = spec.get("oauth2")
            if (
                not config
                or "connection" in config
                or body.keys() - {"revision", "client_id", "client_secret"}
                or not client_id
                or not _valid_key(client_id)
                or not _valid_key(secret)
                or bool(secret) != (config["client_auth"] != "none")
            ):
                raise HTTPException(400, "Check client settings")
            state = secrets.token_urlsafe(32)
            browser = secrets.token_urlsafe(32)
            uri = origin + redirect_path(config)
            url, verifier = oauth2.begin(config, client_id, uri, state)
            revision = grants.invalidate(name)
            pending[name] = {
                "state": state,
                "browser": browser,
                "expires": time.monotonic() + _TTL,
                "client_id": client_id,
                "client_secret": secret,
                "redirect_uri": uri,
                "verifier": verifier,
                "revision": revision,
                "config": config,
            }
        asyncio.get_running_loop().call_later(_TTL, drop, name, state)
        result = JSONResponse({"authorization_url": url})
        result.set_cookie(
            _cookie(state, origin),
            browser,
            max_age=_TTL,
            httponly=True,
            secure=origin.startswith("https:"),
            samesite="lax",
        )
        return result

    @app.get("/oauth/callback/{provider}")
    async def finish(request: Request):
        error = "/#oauth/error"
        params = request.query_params
        if any(len(params.getlist(k)) > 1 for k in ("state", "code", "error")):
            return RedirectResponse(error, 303)
        state = params.get("state", "")
        try:
            origin = _origin(request)
        except ValueError:
            return RedirectResponse(error, 303)
        with grants.lock:
            name = next((n for n, f in pending.items() if f["state"] == state), None)
            if not name:
                return RedirectResponse(error, 303)
            flow = pending[name]
            cookie = _cookie(state, origin)
            browser = request.cookies.get(cookie, "")
            if (
                not browser.isascii()
                or not secrets.compare_digest(flow["browser"], browser)
                or origin + request.url.path != flow["redirect_uri"]
            ):
                return RedirectResponse(error, 303)
            del pending[name]  # One exchange attempt, even on a transport error.
            valid = (
                time.monotonic() < flow["expires"]
                and grants.revisions[name] == flow["revision"]
            )
        destination = error
        if valid and "error" in params:
            if params["error"] == "access_denied" and "code" not in params:
                destination = "/#oauth/denied"
        elif valid and params.get("code"):
            try:
                await run_in_threadpool(grants.complete, name, flow, params["code"])
                destination = "/#oauth/success"
            except Exception:  # noqa: BLE001 - Do not reflect codes or provider errors.
                destination = error
        result = RedirectResponse(destination, 303)
        result.delete_cookie(
            cookie, secure=origin.startswith("https:"), httponly=True, samesite="lax"
        )
        return result


def _cookie(state, origin):
    prefix = "__Host-" if origin.startswith("https:") else ""
    return prefix + "mimico-oauth-" + state
