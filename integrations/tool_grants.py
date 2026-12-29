"""Host-side grants for fixed operations. Agents see metadata, never the grant."""

import threading
from collections import defaultdict
from contextlib import ExitStack
from uuid import uuid4

from fastapi import HTTPException, Request
from starlette.concurrency import run_in_threadpool

from . import oauth2, oauth_browser
from .connections import _valid_key
from .credential_reuse import match


def source(spec):
    return spec.get("oauth2", {}).get("connection", spec["name"])


class ToolGrants:
    def __init__(self, app, vault, lock):
        self.engine = app.state.engine
        self.vault = vault
        self.lock = lock
        self.records = self.engine.s.setting("http_tools", {})
        self.revisions = {}
        self.active = {}
        self.services = {}
        # Serialize use, rotation and revocation across all operations sharing
        # an account. Network I/O must not block unrelated console settings.
        self.connections = defaultdict(threading.Lock)
        app.state.tool_grants = self
        app.state.tool_connections = self.public
        oauth_browser.register(app, self)

        @app.post("/api/tool-connections/{name}")
        async def save(name: str, request: Request):
            body = await oauth_browser.owner_data(request)
            return await run_in_threadpool(self.update, name, body)

    def invalidate(self, name):
        self.revisions[name] = uuid4().hex
        return self.revisions[name]

    def _invalidate_group(self, owner):
        for name, row in self.records.items():
            if (
                source(row["spec"]) == owner
                or self.active.get(name, {}).get("reuse") == "tool/" + owner
            ):
                self.invalidate(name)

    def set_service(self, public, policy, connected, record):
        provider = public["id"]
        if record:
            self.services[provider] = (public, policy, connected, record)
        else:
            self.services.pop(provider, None)
        self.invalidate(provider)
        for name, grant in self.active.items():
            if grant.get("reuse") == provider:
                self.invalidate(name)

    def dependents(self, identifier):
        return [
            name
            for name, grant in self.active.items()
            if grant.get("reuse") == identifier and self.connected(name)
        ]

    def _resolve(self, name):
        """Return the grant and any borrowed credential while holding the lock."""
        spec = self.records[name]["spec"]
        owner = source(spec)
        grant = self.active.get(owner)
        if not grant or (owner != name and grant.get("links", {}).get(name) != spec):
            return None, None
        if "reuse" not in grant:
            return grant, None
        key = match(spec, grant["reuse"], self.active, self.services)
        if not key or key.binding != grant["binding"]:
            return None, None
        return grant, key

    def connected(self, name):
        return self._resolve(name)[0] is not None

    def review(self, name, body):
        if name not in self.records:
            raise HTTPException(404, "Unknown tool")
        if body.get("revision") != self.revisions[name]:
            raise HTTPException(409, "Review the current connection request")
        return self.records[name]["spec"]

    def public(self):
        with self.lock:
            items = []
            candidates = [
                *self.services,
                *("tool/" + k for k, v in self.active.items() if "fields" in v),
            ]
            for name, row in self.records.items():
                spec = row["spec"]
                grant, borrowed = self._resolve(name)
                item = dict(
                    **spec,
                    connected=grant is not None,
                    requested=row["requested"],
                    rejected=bool(row.get("rejected")),
                    revision=self.revisions[name],
                    persistent=self.vault.persistent,
                )
                if "oauth2" in spec:
                    owner = source(spec)
                    if name == owner:
                        item["redirect_path"] = oauth_browser.redirect_path(
                            spec["oauth2"]
                        )
                        item["dependents"] = list(
                            self.active.get(name, {}).get("links", {})
                        )
                    else:
                        item["source_connected"] = self.connected(owner)
                        item["scopes"] = self.records[owner]["spec"]["oauth2"]["scopes"]
                else:
                    item["credential_sources"] = [
                        {
                            "id": key,
                            "label": credential.label,
                            "revision": self.revisions[key.removeprefix("tool/")],
                        }
                        for key in candidates
                        if (credential := match(spec, key, self.active, self.services))
                    ]
                    item["dependents"] = self.dependents("tool/" + name)
                    if borrowed:
                        item["credential_source"] = {
                            "id": grant["reuse"],
                            "label": borrowed.label,
                        }
                items.append(item)
            return items

    def restore(self, name):
        self.invalidate(name)
        row = self.records[name]
        if source(row["spec"]) != name or not row["requested"] or row.get("rejected"):
            return
        saved = self.vault.get("http_tool/" + name)
        if not saved or saved["spec"] != row["spec"]:
            return
        # An owner approved each linked operation independently. A changed or
        # declined binding can never acquire a saved token from a sibling.
        if "oauth2" in row["spec"]:
            saved = {
                **saved,
                "links": {
                    k: v
                    for k, v in saved["links"].items()
                    if self.records.get(k) == {"spec": v, "requested": True}
                },
            }
        self.active[name] = saved

    def _persist(self, owner, grant):
        try:
            self.vault.save("http_tool/" + owner, grant)
        except OSError:
            raise HTTPException(503, "Could not save connection") from None
        if grant is None:
            self.active.pop(owner, None)
        else:
            self.active[owner] = grant

    def _change(self, name, grant, *, rejected=False):
        spec = self.records[name]["spec"]
        owner = source(spec)
        enabled = grant is not None and (name == owner or name in grant["links"])
        row = {"spec": spec, "requested": rejected or enabled}
        if rejected:
            row["rejected"] = True
        # Commit public state before activating a new credential. A storage
        # error must not authorize an operation that the UI reports as failed.
        if row != self.records[name]:
            self.engine.s.set("http_tools", {**self.records, name: row})
        try:
            if rejected:
                # Suspend, retaining the encrypted record until owner action.
                self.active.pop(owner, None)
            elif owner == name or grant is not None:
                self._persist(owner, grant)
        except HTTPException:
            if row != self.records[name]:
                self.engine.s.set("http_tools", self.records)
            raise
        self.records[name] = row
        self._invalidate_group(owner)
        if enabled:
            self.engine.send(
                "root",
                f"Tool {name} is connected. Use ext_{name} within the existing goal and approvals.",
                sender="connection",
            )

    def update(self, name, body):
        with self.lock:
            spec = self.review(name, body)
        owner = source(spec)
        clear = body.get("clear") is True and set(body) == {"revision", "clear"}
        with self.connections[owner], self.lock:
            self.review(name, body)
            if owner != name:
                if not clear and not (
                    body.get("approve") is True
                    and set(body) == {"revision", "approve"}
                    and owner in self.active
                ):
                    raise HTTPException(400, "Connect the original operation first")
                grant = self.active.get(owner)
                if grant:
                    links = grant["links"].copy()
                    if clear:
                        links.pop(name, None)
                    else:
                        links[name] = spec
                    grant = {**grant, "links": links}
            elif clear:
                grant = None
            elif "reuse" in body:
                key = body["reuse"]
                credential = match(spec, key, self.active, self.services)
                if not credential or set(body) != {
                    "revision",
                    "reuse",
                    "source_revision",
                }:
                    raise HTTPException(400, "Incompatible credential source")
                if body["source_revision"] != self.revisions[key.removeprefix("tool/")]:
                    raise HTTPException(409, "Review the current credential source")
                grant = {"spec": spec, "reuse": key, "binding": credential.binding}
            else:
                fields = body.get("fields")
                if (
                    "fields" not in spec
                    or set(body) != {"revision", "fields"}
                    or not isinstance(fields, dict)
                    or fields.keys() != {f["header"] for f in spec["fields"]}
                    or not all(v and _valid_key(v) for v in fields.values())
                ):
                    raise HTTPException(400, "Invalid credentials")
                grant = {"spec": spec, "fields": fields, "generation": uuid4().hex}
            self._change(name, grant)
        return {"ok": True}

    def complete(self, name, flow, code):
        tokens = oauth2.exchange(
            flow["config"],
            flow["client_id"],
            flow["client_secret"],
            flow["redirect_uri"],
            code,
            flow["verifier"],
        )
        with self.connections[name], self.lock:
            # Recheck after exchange. A late callback cannot undo a revoke.
            spec = self.review(name, flow)
            self._change(
                name,
                {
                    "spec": spec,
                    "client_id": flow["client_id"],
                    "client_secret": flow["client_secret"],
                    "tokens": tokens,
                    "links": {},
                },
            )

    def _renew(self, owner, grant):
        try:
            if not grant["tokens"]["refresh_token"]:
                raise oauth2.OAuthError
            tokens = oauth2.refresh(
                grant["spec"]["oauth2"],
                grant["client_id"],
                grant["client_secret"],
                grant["tokens"],
            )
        except oauth2.OAuthError as exc:
            if exc.temporary:
                return {
                    "error": "Authorization service unavailable. Operation not sent."
                }
            with self.lock:
                self._change(owner, None, rejected=True)
            return {
                "connection_required": True,
                "message": "Wait for the owner to reconnect. Operation not sent.",
            }
        with self.lock:
            try:
                self._persist(owner, {**grant, "tokens": tokens})
            except HTTPException:
                # A rotating refresh token may already be invalid at the provider.
                self._change(owner, None, rejected=True)
                return {
                    "connection_required": True,
                    "error": "Could not save renewal. Operation not sent.",
                }
        return None

    def invoke(self, spec, payload, request):
        owner = source(spec)
        with self.lock:
            link = self.active.get(owner, {}).get("reuse")
        with ExitStack() as stack:
            # Serialize against rotation at either end without holding the
            # console lock across network I/O. Always lock in a stable order.
            names = {owner}
            if link:
                names.add(link.removeprefix("tool/"))
            for name in sorted(names):
                stack.enter_context(self.connections[name])
            with self.lock:
                grant, borrowed = self._resolve(spec["name"])
                if not grant or link != grant.get("reuse"):
                    return {
                        "connection_required": True,
                        "requested": self.records[spec["name"]]["requested"],
                        "message": "Wait for the owner to connect this tool in the console.",
                    }
                if borrowed:
                    grant = {"fields": borrowed.for_request(spec)}
            oauth = "oauth2" in spec
            renewed = False
            if oauth and oauth2.needs_refresh(grant["tokens"]):
                error = self._renew(owner, grant)
                if error:
                    return error
                grant = self.active[owner]
                renewed = True
            try:
                result = request(spec, grant, payload)
            except Exception:  # noqa: BLE001 - Never reflect external service exceptions.
                return {
                    "error": "No usable response. Check the outcome before retrying."
                }
            if result["status"] == 401:
                # An early expiry can happen without expires_in. Renew once for
                # the next call, never blindly replay the resource operation.
                if oauth and not renewed and grant["tokens"]["refresh_token"]:
                    error = self._renew(owner, grant)
                    if error:
                        return {
                            "status": 401,
                            "message": "Authorization failed. Check the operation before retrying.",
                        }
                    result["message"] = (
                        "Credential renewed. Operation not replayed. Check the outcome before retrying."
                    )
                else:
                    with self.lock:
                        self._change(owner, None, rejected=True)
                    result["message"] = (
                        "Credential rejected. Wait for the owner to reconnect using the card in chat."
                    )
            return result
