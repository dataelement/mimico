"""Authenticated console fixture. Only used with disposable test homes."""

import secrets

from fastapi.testclient import TestClient

from mimico.accounts import Accounts

# Some integration tests recreate the app on the same temporary data directory.
_PASSWORD = secrets.token_urlsafe(32)


def admin_client(app, **kwargs):
    client = TestClient(app, **kwargs)
    data = {"username": "fixture", "password": _PASSWORD}
    headers = {"X-Mimico": "console"}
    if client.get("/api/auth/session", headers=headers).json()["setup_required"]:
        data["code"] = Accounts(app.state.engine.s.home).setup_code()
    endpoint = "setup" if "code" in data else "login"
    response = client.post("/api/auth/" + endpoint, headers=headers, json=data)
    response.raise_for_status()
    return client
