"""Host-only OAuth 2 authorization code flow with S256 PKCE and token rotation."""

import base64
import hashlib
import json
import re
import secrets
import time
from contextlib import closing
from http.client import HTTPException
from urllib.parse import quote_plus, urlencode

from mimico import egress, protocol

from .http_endpoint import endpoint

SCHEMA = {
    "type": "object",
    "properties": {
        "authorization_url": {"type": "string", "maxLength": 512},
        "token_url": {"type": "string", "maxLength": 512},
        "scopes": {
            "type": "array",
            "items": {"type": "string", "minLength": 1, "maxLength": 128},
            "uniqueItems": True,
            "maxItems": 32,
        },
        "client_auth": {
            "type": "string",
            "enum": ["basic", "post", "none"],
            "description": "Client secret via HTTP Basic or form post, or none for a public client.",
        },
    },
    "required": ["authorization_url", "token_url", "scopes", "client_auth"],
    "additionalProperties": False,
}
_LIMIT = 64 * 1024


class OAuthError(ValueError):
    """Never expose provider text, credentials, codes, or response bodies."""

    def __init__(self, temporary=False):
        self.temporary = temporary
        super().__init__(
            "OAuth service unavailable" if temporary else "OAuth authorization failed"
        )


def validate(config):
    try:
        protocol.validate(SCHEMA, config)
        auth = endpoint(config["authorization_url"])
        token = endpoint(config["token_url"])
    except (TypeError, ValueError, RecursionError):
        raise OAuthError from None
    if (auth.hostname, auth.path or "/") == (token.hostname, token.path or "/"):
        raise OAuthError
    # RFC 6749 section 3.3 excludes whitespace, quote, and backslash.
    if any(not re.fullmatch(r"[\x21\x23-\x5b\x5d-\x7e]+", s) for s in config["scopes"]):
        raise OAuthError


def _value(value):
    if not isinstance(value, str) or not re.fullmatch(r"[!-~]{1,8192}", value):
        raise OAuthError
    return value


def begin(config, client_id, redirect_uri, state):
    validate(config)
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode()).digest()
    params = {
        "response_type": "code",
        "client_id": _value(client_id),
        "redirect_uri": _value(redirect_uri),
        "state": _value(state),
        "code_challenge": base64.urlsafe_b64encode(digest).decode().rstrip("="),
        "code_challenge_method": "S256",
    }
    if config["scopes"]:
        params["scope"] = " ".join(config["scopes"])
    return config["authorization_url"] + "?" + urlencode(params), verifier


def _unique_object(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise OAuthError
    return data


def _parse(raw, scopes, previous, started):
    if len(raw) > _LIMIT:
        raise OAuthError
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except (ValueError, RecursionError):
        raise OAuthError from None
    if (
        not isinstance(data, dict)
        or "error" in data
        or _value(data.get("token_type")).lower() != "bearer"
    ):
        raise OAuthError
    if "scope" in data:
        granted = data["scope"]
        if not isinstance(granted, str) or set(granted.split()) != set(scopes):
            raise OAuthError
    access = _value(data.get("access_token"))
    rotated = _value(data["refresh_token"]) if "refresh_token" in data else previous
    if access in (previous, rotated):
        raise OAuthError
    expiry = refresh_at = None
    if "expires_in" in data:
        ttl = data["expires_in"]
        if type(ttl) not in (int, str) or not re.fullmatch(
            r"[1-9][0-9]{0,9}", str(ttl)
        ):
            raise OAuthError
        expiry = started + int(ttl)
        # Keep a safety margin without immediately refreshing short-lived tokens.
        refresh_at = expiry - min(60, int(ttl) / 10)
    return {
        "access_token": access,
        "refresh_token": rotated,
        "expires_at": expiry,
        "refresh_at": refresh_at,
    }


def _grant(config, client_id, secret, form):
    validate(config)
    target = endpoint(config["token_url"])
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/x-www-form-urlencoded",
    }
    auth = config["client_auth"]
    _value(client_id)
    if auth == "basic":
        # RFC 6749 section 2.3.1 form-encodes each component before Basic.
        pair = quote_plus(client_id) + ":" + quote_plus(_value(secret))
        headers["Authorization"] = "Basic " + base64.b64encode(pair.encode()).decode()
    else:
        form["client_id"] = client_id
        if auth == "post":
            form["client_secret"] = _value(secret)
        elif secret != "":
            raise OAuthError
    started = time.time()
    try:
        with closing(
            egress.PublicHTTPSConnection(target.hostname, timeout=15)
        ) as client:
            client.request(
                "POST",
                target.path or "/",
                body=urlencode(form).encode(),
                headers=headers,
            )
            response = client.getresponse()
            if response.status != 200:
                raise OAuthError(
                    temporary=response.status in (408, 429) or response.status >= 500
                )
            raw = response.read(_LIMIT + 1)
    except OAuthError:
        raise
    except (OSError, HTTPException):
        raise OAuthError(temporary=True) from None
    except Exception:  # noqa: BLE001 - Proxy or TLS errors must not expose request contents.
        raise OAuthError from None
    tokens = _parse(raw, config["scopes"], form.get("refresh_token", ""), started)
    # A provider echo must never turn a client secret or code into a header
    # for a different host.
    if tokens["access_token"] in (secret, form.get("code"), form.get("code_verifier")):
        raise OAuthError
    return tokens


def exchange(config, client_id, client_secret, redirect_uri, code, verifier):
    form = {
        "grant_type": "authorization_code",
        "code": _value(code),
        "redirect_uri": _value(redirect_uri),
        "code_verifier": _value(verifier),
    }
    return _grant(config, client_id, client_secret, form)


def refresh(config, client_id, client_secret, tokens):
    form = {
        "grant_type": "refresh_token",
        "refresh_token": _value(tokens.get("refresh_token")),
    }
    return _grant(config, client_id, client_secret, form)


def needs_refresh(tokens):
    when = tokens.get("expires_at")
    if tokens.get("refresh_token"):
        when = tokens.get("refresh_at", when)
    return when is not None and time.time() >= when
