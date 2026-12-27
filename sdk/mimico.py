"""Python client mounted inside Mimico's isolated programs. No host credentials."""

import json
import os
from pathlib import Path

_SDK = Path("/opt/mimico-sdk")
_MAX_RESPONSE = 8 * 1024 * 1024


class ToolError(RuntimeError):
    """A tool was denied, failed, or its result could not be confirmed."""


def _pipes(data):
    import fcntl

    # One exchange at a time, even when several descendants use the same pipes.
    with (_SDK / "mimico.py").open("rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with (_SDK / "request").open("wb") as writer:
            writer.write(data)
        with (_SDK / "response").open("rb") as reader:
            return reader.readline(_MAX_RESPONSE + 1)


def _gateway(data):
    from http.client import HTTPConnection
    from urllib.parse import urlsplit

    gateway = urlsplit(os.environ.get("MIMICO_GATEWAY", ""))
    if gateway.scheme != "http" or gateway.hostname != "127.0.0.1" or not gateway.port:
        raise ToolError("No active Mimico session")
    # DSH's existing in-container endpoint. Do not use proxies or follow redirects.
    client = HTTPConnection("127.0.0.1", gateway.port, timeout=60)
    try:
        client.request("POST", "/program", data, {"Content-Type": "application/json"})
        response = client.getresponse()
        if response.status != 200:
            raise ToolError("No confirmed tool result. Check before retrying.")
        return response.read(_MAX_RESPONSE + 1)
    finally:
        client.close()


def _request(op, **fields):
    ident = os.urandom(12).hex()
    data = (
        json.dumps(
            dict(id=ident, op=op, **fields),
            ensure_ascii=False,
            allow_nan=False,
            separators=(",", ":"),
        )
        + "\n"
    ).encode()
    if len(data) > 256 * 1024:
        raise ToolError("Request exceeds 256 KiB")
    try:
        reply = _pipes(data) if (_SDK / "request").exists() else _gateway(data)
        if len(reply) > _MAX_RESPONSE:
            raise ToolError("Result exceeds 8 MiB. Check before retrying.")
        result = json.loads(reply)
        if result.get("id") != ident:
            raise ToolError("Unconfirmed response. Check before retrying.")
    except ToolError:
        raise
    except Exception:  # noqa: BLE001 - report transport failures without request data
        raise ToolError("Tool delivery interrupted. Check before retrying.") from None
    if not result.get("ok"):
        raise ToolError(result.get("error", "Tool unavailable"))
    return result["result"]


class _Tools:
    @staticmethod
    def list():
        """Return currently accessible tool names."""
        return _request("list")

    @staticmethod
    def describe(name):
        """Return the tool description and JSON Schema for its parameters."""
        return _request("describe", name=name)

    @staticmethod
    def call(name, args=None):
        """Make one synchronous call. The return value is the raw JSON result."""
        return _request("call", name=name, args={} if args is None else args)


tools = _Tools()
