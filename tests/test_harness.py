import base64
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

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
            api.return_value.__enter__.return_value.iter_bytes.return_value = [b"{}"]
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


@unittest.skipUnless(os.getenv("MIMICO_TEST_DSH") == "1", "opt-in Docker SDK test")
class IsolatedTests(unittest.TestCase):
    def test_real_sdk_synthetic_model(self):
        requests = []

        def scripted(data, model):
            requests.append(data)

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
                script = "printf offline > marker && cat marker"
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
            body = stream.encode()
            return {
                "type": "text/event-stream",
                "body": base64.b64encode(body).decode(),
            }

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(harness, "_forward", scripted),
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
            self.assertEqual(len(requests), 2)
            self.assertIn("offline", str(requests[1]["messages"][-1]))
            self.assertEqual((Path(tmp) / "marker").read_text(), "offline")
