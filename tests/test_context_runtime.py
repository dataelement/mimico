"""Offline checks for per-wake DSH context limits, transport and recovery."""

import io
import json
import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import httpx

from mimico import dsh
from mimico.engine import Engine


class RuntimeLimits(unittest.TestCase):
    def test_context_budget_stays_usable_at_both_extremes(self):
        self.assertEqual(dsh._limits(None)["context_window"], 128_000)
        for window, output, headroom, threshold in (
            (8192, 4096, 1024, 3072),
            (65_536, 4096, 8192, 52_428),
            (128_000, 4096, 8192, 102_400),
            (128_000, 40_000, 8192, 79_808),
            (2_000_000, 4096, 8192, 1_600_000),
        ):
            with self.subTest(window=window, output=output):
                limits = dsh._limits(
                    SimpleNamespace(context_window=window, max_tokens=output)
                )
                self.assertEqual(limits["threshold"], threshold)
                self.assertEqual(limits["headroom"], headroom)
                self.assertTrue(4 << 20 <= limits["frame_bytes"] <= 32 << 20)
                self.assertLessEqual(threshold + headroom + output, window)

    def exchange(self, model, *events):
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        engine = Engine(tmp, model, profile="mimico")
        self.addCleanup(engine.close)
        engine.s.execute("UPDATE agents SET status='running'")
        proc = SimpleNamespace(
            stdin=io.BytesIO(),
            stdout=io.BytesIO(
                b"".join(
                    json.dumps(e, ensure_ascii=False).encode() + b"\n" for e in events
                )
            ),
        )
        result = dsh._exchange(
            engine, engine.s.agent("root"), [], engine.s.home / "agents/root", proc
        )
        return result, proc.stdin.getvalue()

    def test_large_utf8_request_and_response(self):
        text = "漢字" * 360_000

        def model(messages, tools):
            self.assertEqual(messages[0]["content"], text)
            return {"role": "assistant", "content": text}

        model.context_window = 512_000
        model.max_tokens = 32_000
        result, raw = self.exchange(
            model,
            {"request": {"messages": [{"role": "user", "content": text}]}},
            {"finish": "completed", "text": text},
        )
        self.assertEqual(result, text)
        first, last = raw.splitlines()
        self.assertEqual(json.loads(first)["model_limits"], dsh._limits(model))
        self.assertIn(text.encode(), last)

    def test_overflow_is_not_replayed_and_provider_text_is_private(self):
        calls = []

        def model(messages, tools):
            calls.append(1)
            res = httpx.Response(
                400,
                json={
                    "error": {
                        "code": "context_length_exceeded",
                        "message": "private detail",
                    }
                },
                request=httpx.Request("POST", "https://local.invalid/"),
            )
            res.raise_for_status()

        with self.assertRaisesRegex(
            RuntimeError, "CONTEXT_WINDOW_EXCEEDED.*128000"
        ) as error:
            self.exchange(
                model,
                {"request": {"messages": []}},
                {
                    "finish": "error",
                    "error_code": "CONTEXT_WINDOW_EXCEEDED",
                    "text": "private detail",
                },
            )
        self.assertNotIn("private", str(error.exception))
        self.assertEqual(len(calls), 1)

    def test_oversize_model_or_tool_events_fail_before_dispatch(self):
        for event, label in (
            ({"request": {"messages": ["x" * (4 << 20)]}}, "4194304 bytes"),
            ({"transport_error": "model_too_large"}, "4194304 bytes"),
            ({"tool": {"args": {"x": "x" * 2_000_000}}}, "tool request"),
        ):
            with self.subTest(label=label), self.assertRaisesRegex(RuntimeError, label):
                self.exchange(None, event)


@unittest.skipUnless(os.getenv("MIMICO_TEST_DSH") == "1", "requires local SDK image")
class ContextIntegration(unittest.TestCase):
    def test_failed_compaction_surfaces_the_window_and_stops(self):
        requests = []

        def model(messages, tools):
            requests.append("CONTEXT CHECKPOINT COMPACTION" in str(messages))
            model.last_usage = {
                "prompt_tokens": 70_000,
                "completion_tokens": 5,
                "total_tokens": 70_005,
                "prompt_tokens_details": {"cached_tokens": 69_930},
            }
            return {"role": "assistant", "content": "synthetic stop"}

        model.context_window = 65_536
        self.enterContext(patch.dict(os.environ, MIMICO_NETWORK="offline"))
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        engine = Engine(tmp, model, profile="mimico")
        self.addCleanup(engine.close)
        engine.goal(title="Offline overrun")
        engine.cycle("root")
        row = engine.s.agent("root")
        self.assertEqual(row["status"], "error")
        self.assertIn("CONTEXT_WINDOW_EXCEEDED", row["result"])
        self.assertIn("65536", row["result"])
        self.assertEqual(requests, [False, True])

    def test_compaction_precedes_overflow_and_survives_next_wake(self):
        requests = []

        def model(messages, tools):
            raw = json.dumps(messages, ensure_ascii=False)
            summary = "CONTEXT CHECKPOINT COMPACTION" in raw
            n = 900 + raw.count(" sample")
            requests.append((summary, n, "offline summary" in raw))
            model.last_usage = {
                "prompt_tokens": n,
                "completion_tokens": 5,
                "total_tokens": n + 5,
                "prompt_tokens_details": {"cached_tokens": n - 90},
            }
            if summary:
                return {"role": "assistant", "content": "offline summary"}
            if len(requests) == 1:
                return {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": "check",
                            "type": "function",
                            "function": {"name": "live_context", "arguments": "{}"},
                        }
                    ],
                }
            if len(requests) == 2:
                self.assertIn("window 32768", raw)
                self.assertIn("input budget 28672", raw)
                self.assertIn("auto-compact at 24576", raw)
                self.assertIn("prompt incl. cache 14900", raw)
            return {"role": "assistant", "content": "ok"}

        model.context_window = 32_768
        model.max_tokens = 4096
        self.enterContext(patch.dict(os.environ, MIMICO_NETWORK="offline"))
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        engine = Engine(tmp, model, profile="mimico")
        self.addCleanup(engine.close)
        for count in [7, 7, 1, 0]:
            for _ in range(count):
                engine.send("root", " sample" * 2000)
            engine.cycle("root")
            row = engine.s.agent("root")
            self.assertEqual(row["result"], "ok", (row["result"], requests))
        self.assertTrue(any(r[0] for r in requests), requests)
        self.assertTrue(requests[-1][2], requests)
        self.assertLess(max(n for _, n, _ in requests), model.context_window)
