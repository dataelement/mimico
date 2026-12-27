import base64
import io
import json
import os
import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx

from harness.runner import Bridge
from mimico import harness


class HarnessTests(unittest.TestCase):
    def test_disabled_by_default(self):
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(harness.available())
            with self.assertRaises(RuntimeError):
                harness.run_harness("work", Path("."), "test")

    def test_job_arguments(self):
        with (
            tempfile.TemporaryDirectory() as path,
            patch.dict(os.environ, {}, clear=True),
        ):
            args = harness._options(Path(path), "test")
            self.assertIn("--network=none", args)
            self.assertIn("--read-only", args)
            self.assertIn("--pull=never", args)
            self.assertIn("--cap-drop=ALL", args)
            self.assertNotIn("DEEPSEEK_API_KEY", " ".join(args))
            with self.assertRaises(ValueError):
                harness._options(Path.cwd(), "unsafe")

    def test_exchange_rejects_excess_requests(self):
        proc = SimpleNamespace(
            stdin=io.BytesIO(),
            stdout=io.BytesIO(b'{"request":{}}\n' * (harness._MAX_CALLS + 1)),
        )
        with patch.object(harness, "_forward", return_value={}) as request:
            with self.assertRaisesRegex(RuntimeError, "limit"):
                harness._exchange(proc, {"model": "test"})
            self.assertEqual(request.call_count, harness._MAX_CALLS)

    def test_only_authorized_model_and_endpoint(self):
        with (
            patch.dict(os.environ, DEEPSEEK_API_KEY="test"),
            patch.object(harness.httpx, "stream") as api,
        ):
            api.return_value.__enter__.return_value = httpx.Response(
                200,
                request=httpx.Request("POST", "https://example.test"),
                content=b"{}",
            )
            out = harness._forward(
                {
                    "messages": [],
                    "model": "other",
                    "max_tokens": 1000000,
                    "url": "https://invalid",
                    "headers": {"bogus": True},
                },
                "fixed",
            )
            self.assertEqual(base64.b64decode(out["body"]), b"{}")
            self.assertEqual(
                api.call_args.args,
                ("POST", "https://api.deepseek.com/anthropic/v1/messages"),
            )
            self.assertEqual(
                api.call_args.kwargs["json"],
                {"model": "fixed", "messages": [], "max_tokens": 4096},
            )

    def test_http_errors_strip_provider_content_and_unsafe_headers(self):
        with (
            patch.dict(os.environ, DEEPSEEK_API_KEY="host-only"),
            patch.object(harness.httpx, "stream") as api,
        ):
            for status, retry, expected in (
                (503, "2", 2),
                (503, "0", 0),
                (429, "60", 60),
                (400, "0.5", None),
                (401, "host-only", None),
                (502, "-2", None),
                (503, "61", None),
                (503, "1, 2", None),
                (503, "2\r\nX-Secret: host-only", None),
            ):
                with self.subTest(status=status, retry=retry):
                    upstream = httpx.Response(
                        status,
                        headers={"Retry-After": retry, "X-Secret": "host-only"},
                        content=b"private provider response",
                    )
                    api.return_value.__enter__.return_value = upstream
                    packet = harness._forward({"messages": [], "stream": True}, "fixed")
                    safe = {"status": status}
                    if expected is not None:
                        safe["retry_after"] = expected
                    self.assertEqual(packet, safe)

    def test_old_image_never_receives_a_fake_success(self):
        proc = SimpleNamespace(
            stdin=io.BytesIO(),
            stdout=io.BytesIO(b'{"request":{"messages":[]}}\n{"response":"ok"}\n'),
        )
        with (
            patch.object(harness, "_forward", return_value={"status": 503}),
            self.assertRaisesRegex(RuntimeError, "HTTP 503.*Rebuild"),
        ):
            harness._exchange(proc, {"model": "test"})
        self.assertEqual(proc.stdin.getvalue().splitlines(), [b'{"model": "test"}'])

    def test_loopback_status_and_retry_header(self):
        bridge = Mock(
            path="/v1/messages",
            headers={"Content-Length": "2"},
            rfile=io.BytesIO(b"{}"),
            wfile=io.BytesIO(),
        )
        bridge.exchange.return_value = {
            "status": 503,
            "retry_after": 3,
            "body": "ignored",
            "type": "text/event-stream",
        }
        Bridge.do_POST(bridge)
        bridge.send_response.assert_called_once_with(503)
        bridge.send_header.assert_any_call("Retry-After", "3")
        bridge.send_header.assert_any_call("Content-Type", "application/json")
        self.assertEqual(json.loads(bridge.wfile.getvalue())["type"], "error")
        self.assertNotIn(b"ignored", bridge.wfile.getvalue())


@unittest.skipUnless(os.getenv("MIMICO_TEST_DSH") == "1", "opt-in Docker SDK test")
class IsolatedTests(unittest.TestCase):
    def test_real_sdk_synthetic_model(self):
        requests = []
        original_options = harness._options

        def options(workspace, name):
            args = original_options(workspace, name)
            if os.getenv("MIMICO_TEST_DSH_LOCAL_RUNNER") == "1":
                runner = Path(__file__).resolve().parents[1] / "harness" / "runner.py"
                args[-1:-1] = [
                    "--mount",
                    f"type=bind,src={runner},dst=/opt/mimico/runner.py,readonly",
                ]
            return args

        @contextmanager
        def scripted(method, url, **options):
            data = options["json"]
            model = data["model"]
            requests.append(data)
            if len(requests) == 2:
                # Fail after the tool has written its marker, then recover on
                # the SDK's retry of the model request containing that receipt.
                yield httpx.Response(
                    503,
                    headers={"Retry-After": "1"},
                    content=b"private provider response",
                )
                return

            def emit(event, **delta):
                return (
                    f"event: {event}\ndata: {json.dumps(dict(type=event, **delta))}\n\n"
                )

            start = {
                "id": "test",
                "model": model,
                "type": "message",
                "role": "assistant",
                "content": [],
                "usage": {"input_tokens": 20, "output_tokens": 1},
                "stop_reason": None,
            }
            stream = emit("message_start", message=start)
            if len(requests) == 1:
                script = "printf offline >> marker && cat marker"
                block = {"type": "tool_use", "id": "t1", "name": "bash", "input": {}}
                delta = {
                    "type": "input_json_delta",
                    "partial_json": json.dumps({"command": script}),
                }
                reason = "tool_use"
            else:
                block = {"type": "text", "text": ""}
                delta = {"type": "text_delta", "text": "ok"}
                reason = "end_turn"
            stream += emit("content_block_start", index=0, content_block=block)
            stream += emit("content_block_delta", index=0, delta=delta)
            stream += emit("content_block_stop", index=0)
            stream += emit(
                "message_delta",
                delta={"stop_reason": reason, "stop_sequence": None},
                usage={"output_tokens": 6},
            )
            stream += emit("message_stop")
            yield httpx.Response(
                200, request=httpx.Request(method, url), content=stream.encode()
            )

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(harness, "_options", options),
            patch.object(harness.httpx, "stream", scripted),
            patch.dict(
                os.environ,
                MIMICO_HARNESS="1",
                MIMICO_DSH_NO_COMPACT="1",
                DEEPSEEK_API_KEY="host-dummy",
            ),
        ):
            self.assertEqual(
                harness.run_harness("offline test", Path(tmp), "smoke"), "ok"
            )
            self.assertEqual(len(requests), 3)
            self.assertIn("offline", str(requests[1]["messages"][-1]))
            self.assertEqual(requests[1]["messages"], requests[2]["messages"])
            self.assertEqual((Path(tmp) / "marker").read_text(), "offline")
