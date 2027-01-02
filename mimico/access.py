"""HTTP boundary for the shared console, including installed extensions."""

import json
import re

from fastapi import HTTPException, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse, RedirectResponse

from .accounts import DAY, AccountError, Accounts

_PUBLIC = {
    "/auth.html",
    "/auth.css",
    "/auth.js",
    "/auth-copy.js",
    "/welcome.css",
    "/i18n.js",
    "/locales.js",
    "/extra-locales.js",
    "/art/avatar.svg",
    "/art/wordmark.svg",
    "/art/valley.svg",
    "/healthz",
    "/api/auth/session",
}
_SIGN_IN = {"/api/auth/setup", "/api/auth/login", "/api/auth/logout"}
_WORKER = {"/api/relay/" + op for op in ("claim", "heartbeat", "lost", "finish")}
_MEMBER_POST = {
    "/api/auth/password",
    "/api/chat",
    "/api/action/feedback",
    "/api/action/goal",
    "/api/action/invoke",
}
_MEMBER_GET = re.compile(
    r"/api/(?:state|events(?:/[0-9]+)?|images/[a-zA-Z0-9_-]+|version/[0-9]+)"
)


def cookie_name(request):
    return ("__Host-" if request.url.scheme == "https" else "") + "mimico-session"


def actor(request):
    return (request.state.account or {}).get("username")


def worker(request):
    return request.method == "POST" and request.scope["path"] in _WORKER


def member(request):
    return (request.state.account or {}).get("role") == "member"


def error(detail, status):
    return JSONResponse(
        {"detail": detail}, status_code=status, headers={"Cache-Control": "no-store"}
    )


async def authorize(request, accounts):
    """Authenticated unless explicitly public. Workers have their own bearer check."""
    path = request.scope["path"]
    request.state.account = None
    if worker(request):
        return
    get = request.method in ("GET", "HEAD")
    if (get and path in _PUBLIC and path != "/api/auth/session") or (
        request.method == "POST" and path in _SIGN_IN
    ):
        return
    token = request.cookies.get(cookie_name(request), "")
    if token:
        request.state.account = await run_in_threadpool(accounts.session, token)
    if get and path == "/api/auth/session":
        return
    if not request.state.account:
        if get and path in ("/", "/index.html", "/welcome.html"):
            dest = "/auth.html" + ("#welcome" if path == "/welcome.html" else "")
            return RedirectResponse(dest, 303, headers={"Cache-Control": "no-store"})
        return error("unauthorized", 401)
    if not member(request):
        return
    if get and path == "/welcome.html":
        return RedirectResponse("/#home", 303)
    if (get and _MEMBER_GET.fullmatch(path)) or (
        request.method == "POST" and path in _MEMBER_POST
    ):
        return
    if get and (
        path in ("/", "/index.html")
        or re.fullmatch(r"/(?:art/|vendor/)?[a-zA-Z0-9_.-]+\.(?:css|js|svg)", path)
        or path.startswith("/examples/ui/")
    ):
        return
    return error("forbidden", 403)


async def fields(request, *names, optional=()):
    """Bound the stream and never include submitted passwords in validation errors."""
    if (
        request.headers.get("content-type", "").split(";")[0].strip()
        != "application/json"
    ):
        raise AccountError("invalid_request")
    raw = bytearray()
    async for data in request.stream():
        if len(raw) + len(data) > 8192:
            raise AccountError("invalid_request", 413)
        raw.extend(data)
    try:
        body = json.loads(raw)
        if (
            not isinstance(body, dict)
            or set(names) - body.keys()
            or body.keys() - set(names) - set(optional)
        ):
            raise ValueError
        for key, value in body.items():
            if key in ("enabled", "remember", "revoke"):
                if type(value) is not bool:
                    raise ValueError
            elif (
                not isinstance(value, str)
                or len(value) > 128
                or not value.isprintable()
            ):
                raise ValueError
    except (ValueError, RecursionError):
        raise AccountError("invalid_request") from None
    return body


def register(app, home):
    accounts = Accounts(home)

    @app.get("/healthz")
    def health():
        return {"ok": True}

    @app.get("/api/auth/session")
    def session(request: Request):
        user = request.state.account
        return {
            "enabled": True,
            "user": user,
            "setup_required": not user and accounts.unclaimed(),
        }

    @app.exception_handler(AccountError)
    async def failure(request, exc):
        return error(exc.detail, exc.status)

    async def login(request: Request):
        setup = request.scope["path"] == "/api/auth/setup"
        keys = ["username", "password"]
        if setup:
            keys.insert(0, "code")
        b = await fields(request, *keys, optional=("remember",))
        with accounts.attempts.check(
            request.client.host if request.client else "", b["username"]
        ):
            remember = b.get("remember", False)
            user, token = await run_in_threadpool(
                accounts.setup if setup else accounts.login,
                *(b[k] for k in keys),
                remember,
            )
        # Rotate any previous session presented in this browser.
        previous = request.cookies.get(cookie_name(request))
        if previous:
            await run_in_threadpool(accounts.logout, previous)
        res = JSONResponse({"enabled": True, "setup_required": False, "user": user})
        res.set_cookie(
            cookie_name(request),
            token,
            httponly=True,
            secure=request.url.scheme == "https",
            samesite="lax",
            max_age=30 * DAY if remember else None,
        )
        return res

    for op in ("login", "setup"):
        app.post("/api/auth/" + op)(login)

    def signed_out(request):
        res = JSONResponse({"ok": True})
        res.delete_cookie(
            cookie_name(request),
            httponly=True,
            secure=request.url.scheme == "https",
            samesite="lax",
        )
        return res

    @app.post("/api/auth/logout")
    def logout(request: Request):
        accounts.logout(request.cookies.get(cookie_name(request), ""))
        return signed_out(request)

    @app.post("/api/auth/password")
    async def password(request: Request):
        b = await fields(request, "current_password", "password")
        with accounts.attempts.check(
            request.client.host if request.client else "",
            request.state.account["username"],
        ):
            await run_in_threadpool(
                accounts.change,
                request.cookies[cookie_name(request)],
                b["current_password"],
                b["password"],
            )
        return signed_out(request)

    @app.get("/api/auth/users")
    def users(request: Request):
        return accounts.manage(request.cookies[cookie_name(request)])

    @app.post("/api/auth/users")
    async def add_user(request: Request):
        b = await fields(request, "username", "role", "password")
        return await run_in_threadpool(
            accounts.manage, request.cookies[cookie_name(request)], b
        )

    @app.post("/api/auth/users/{uid}")
    async def update_user(uid: int, request: Request):
        b = await fields(request, optional=("enabled", "role", "password", "revoke"))
        if len(b) != 1 or b.get("revoke") is False:
            raise HTTPException(400, "invalid_request")
        return await run_in_threadpool(
            accounts.manage, request.cookies[cookie_name(request)], b, uid
        )

    return accounts
