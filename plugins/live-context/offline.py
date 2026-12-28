"""Offline integration test for the pinned SDK image (see README.md)."""

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread

from deepseek_harness import DeepSeekHarness


def answer(requests):
    """Respond to the real tool's visible IDs. Never assume fixed event numbers."""

    def first(index, kind):
        result = requests[index]["messages"][-1]["content"][-1]
        listing = result["content"][0]["text"]
        return next(
            int(line.split()[0])
            for line in listing.splitlines()
            if line.endswith(" " + kind)
        )

    match len(requests):
        case 1 | 5:
            return {}
        case 2:
            return {"start": first(1, "system/message"), "text": "blocked"}
        case 3:
            return {"start": first(1, "assistant/message"), "text": "incomplete"}
        case 4:
            return {"start": first(1, "user"), "text": "working-summary"}
        case 6:
            return {
                "start": first(5, "assistant/message"),
                "end": first(5, "tool/result"),
                "text": "dropped first complete exchange",
            }
        case _:
            return "done"


def stream(model, index, reply):
    """Synthetic Messages endpoint. The SDK still performs the actual tool dispatch."""

    def emit(event, **data):
        return f"event: {event}\ndata: {json.dumps(dict(type=event, **data))}\n\n"

    msg = {
        "id": f"m{index}",
        "type": "message",
        "model": model,
        "role": "assistant",
        "content": [],
        "usage": {"input_tokens": 20, "output_tokens": 1},
    }
    if isinstance(reply, dict):
        block = {
            "type": "tool_use",
            "id": f"t{index}",
            "name": "live_context",
            "input": {},
        }
        delta = {"type": "input_json_delta", "partial_json": json.dumps(reply)}
        reason = "tool_use"
    else:
        block = {"type": "text", "text": ""}
        delta = {"type": "text_delta", "text": reply}
        reason = "end_turn"
    return (
        emit("message_start", message=msg)
        + emit("content_block_start", index=0, content_block=block)
        + emit("content_block_delta", index=0, delta=delta)
        + emit("content_block_stop", index=0)
        + emit(
            "message_delta",
            delta={"stop_reason": reason, "stop_sequence": None},
            usage={"output_tokens": 6},
        )
        + emit("message_stop")
    ).encode()


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        request = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        calls = self.server.calls
        calls.append(request)
        try:
            reply = answer(calls)
        except (KeyError, IndexError, StopIteration, ValueError):
            reply = "missing context listing"
        body = stream(request["model"], len(calls), reply)
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


def test_live_context():
    assert version("deepseek-harness-sdk") == "0.3.0rc2"
    with TemporaryDirectory() as home, HTTPServer(("127.0.0.1", 0), Handler) as server:
        calls = server.calls = []
        Thread(target=server.serve_forever, daemon=True).start()
        options = dict(
            cwd="/work",
            dsh_home=home,
            model="deepseek-v4-flash",
            provider="deepseek-official",
            profile="sdk-minimal",
            api_key="offline",
            base_url=f"http://127.0.0.1:{server.server_port}",
            patches=("/opt/mimico/plugins/live-context/patch.yml",),
        )
        try:
            with DeepSeekHarness(**options) as sdk:
                result = sdk.run("source-text", session_id="demo")
                assert result.final_response == "done" and len(calls) == 7
                assert "live_context" in {tool["name"] for tool in calls[0]["tools"]}
                for i in (2, 3):
                    assert calls[i]["messages"][-1]["content"][0]["is_error"]
                assert "source-text" in str(calls[3]["messages"])
                assert "source-text" not in str(calls[4]["messages"])
                edited = calls[4]["messages"][-1]["content"][-1]["content"][0]["text"]
                assert "DSH estimate before this receipt" in edited
                assert "Replaced with note" in edited
                assert (
                    "working-summary" in calls[4]["messages"][0]["content"][0]["text"]
                )
                assert (
                    "dropped first complete exchange"
                    in calls[6]["messages"][0]["content"][-1]["text"]
                )
            log = next(Path(home).rglob("session.v4.jsonl")).read_text()
            assert "source-text" in log and "working-summary" in log
            edits = [e for e in result.events if isinstance(e.get("surfaceOp"), dict)]
            assert len(edits) == 2 and [len(e["sourceEventSeqs"]) for e in edits] == [
                1,
                2,
            ]
            with DeepSeekHarness(**options) as sdk:
                assert sdk.resume_session("demo").run("resume").final_response == "done"
            assert len(calls) == 8
            assert (
                calls[-1]["messages"][: len(calls[6]["messages"])]
                == calls[6]["messages"]
            )
            for i, request in enumerate(calls):
                assert request["system"] == calls[0]["system"]
                blocks = [b for msg in request["messages"] for b in msg["content"]]
                uses = [b["id"] for b in blocks if b["type"] == "tool_use"]
                results = [
                    b["tool_use_id"] for b in blocks if b["type"] == "tool_result"
                ]
                assert uses == results
                assert ("t1" in uses) == (1 <= i < 6)
        finally:
            server.shutdown()


if __name__ == "__main__":
    test_live_context()
    print(
        "PASS: sdk-minimal, 8 model requests, two edits, two refusals, restart and replay"
    )
