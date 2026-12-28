"""DSH's SDK and loopback endpoints run only inside the isolated worker."""

import json
import os
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from deepseek_harness import DeepSeekHarness

ROOT = Path("/opt/mimico")
sys.path.insert(0, str(ROOT))
from plugins.revisions.activate import NetworkIsolationError, open_harness  # noqa: E402
from profiles.mimico.tunnel import worker_proxy  # noqa: E402


def exchange(packet):
    print(json.dumps(packet), flush=True)
    return json.loads(sys.stdin.readline())


def stream(message, usage):
    """Adapt the console's completed Chat Completions message to pi-ai's SSE."""
    delta = dict(message)
    calls = delta.get("tool_calls", [])
    if calls:
        delta["tool_calls"] = [dict(call, index=i) for i, call in enumerate(calls)]
    stop = "tool_calls" if calls else "stop"
    for part, reason in [(delta, None), ({}, stop)]:
        data = {
            "id": "chatcmpl-mimico",
            "object": "chat.completion.chunk",
            "model": "chat-mimico",
            "choices": [{"index": 0, "delta": part, "finish_reason": reason}],
        }
        if reason and usage:
            data["usage"] = usage
        yield "data: " + json.dumps(data) + "\n\n"
    yield "data: [DONE]\n\n"


class Gateway(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if not getattr(self.server, "ready", False):
            return self.send_error(503)
        limit = 256 * 1024 if self.path == "/program" else 2_000_000
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= limit:
                return self.send_error(413)
            raw = self.rfile.read(size)
            if len(raw) != size:
                return self.send_error(400)
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                return self.send_error(400)
        except (ValueError, RecursionError):
            return self.send_error(400)
        mime = "application/json"
        if self.path == "/v1/chat/completions":
            reply = exchange({"request": data})
            if "status" in reply:
                body = json.dumps({"error": {"message": f"HTTP {reply['status']}"}})
            else:
                mime = "text/event-stream"
                body = "".join(stream(reply["message"], reply["usage"]))
        elif self.path == "/tools":
            reply = exchange({"tool": data})
            body = reply["result"]
        elif self.path == "/program":
            reply = exchange({"program": data})
            body = json.dumps(
                reply, ensure_ascii=False, allow_nan=False, separators=(",", ":")
            )
        else:
            return self.send_error(404)
        encoded = body.encode("utf-8")
        self.send_response(reply.get("status", 200))
        self.send_header("Content-Type", mime)
        if "retry_after" in reply:
            self.send_header("Retry-After", str(reply["retry_after"]))
        self.send_header("Content-Length", str(len(encoded)))
        self.end_headers()
        self.wfile.write(encoded)


def main():
    # Bound the lifetime even when the invoking process disappears.
    watchdog = threading.Timer(900, lambda: os._exit(124))
    watchdog.daemon = True
    watchdog.start()
    packet = json.loads(sys.stdin.readline())
    os.environ.update(
        DSH_HOME="/tmp/dsh",
        MIMICO_PLACEHOLDER="local-only",
        MIMICO_TOOL_FILE="/tmp/console.json",
    )
    Path(os.environ["MIMICO_TOOL_FILE"]).write_text(json.dumps(packet["tools"]))
    patches = (
        str(ROOT / "profiles/mimico/cordis.patch.yml"),
        str(ROOT / "plugins/live-context/patch.yml"),
    )

    def sdk(extra):
        return DeepSeekHarness(
            cwd="/work",
            dsh_home="/tmp/dsh",
            provider="mimico",
            model="chat-mimico",
            profile="sdk-minimal",
            patches=(*patches, *extra),
            initialize_timeout_seconds=30,
        )

    # One request at a time on this channel. No real credentials or database
    # mounts. Releasing the SDK flushes session persistence before reporting.
    with (
        HTTPServer(("127.0.0.1", 0), Gateway) as server,
        worker_proxy(packet.get("public_web", False)),
    ):
        os.environ["MIMICO_GATEWAY"] = f"http://127.0.0.1:{server.server_port}/v1"
        threading.Thread(target=server.serve_forever, daemon=True).start()
        with open_harness(sdk, home=Path("/state")) as harness:
            session = (
                harness.resume_session(packet["session"])
                if packet["resume"]
                else harness.start_session(packet["session"])
            )
            server.ready = True
            try:
                result = session.run(packet["text"])
            finally:
                server.ready = False
    print(
        json.dumps({"finish": result.finish_reason, "text": result.final_response}),
        flush=True,
    )


if __name__ == "__main__":
    try:
        main()
    except NetworkIsolationError:
        print(json.dumps({"startup_error": "network_isolation"}), flush=True)
        sys.exit(1)
