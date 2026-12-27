"""DSH owns the agent loop. Only Chat Completions responses are scripted."""

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from mimico import dsh, protocol
from mimico.engine import Engine
from mimico.llm import ChatModel


class Composition(unittest.TestCase):
    def test_dsh_instances_never_load_native_loops(self):
        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch("mimico.engine.sandbox.available", return_value=False),
                patch("mimico.engine.templates", side_effect=AssertionError),
            ):
                engine = Engine(tmp, profile="auto")
                try:
                    child = engine.spawn("Observer", "Report the result")["agent"]
                    self.assertEqual(engine.s.agent(child)["runtime"], "dsh")
                    self.assertFalse(engine.s.all("select id from versions"))
                    tools = dsh.schema(engine, "root")
                    names = {x["function"]["name"] for x in tools}
                    self.assertIn("install", names)
                    self.assertNotIn("bash", names)
                    with self.assertRaises(ValueError):
                        protocol.check(
                            tools,
                            "install",
                            dict(
                                name="test",
                                kind="runtime",
                                title="test",
                                description="test",
                                code="pass",
                            ),
                        )
                finally:
                    engine.close()
                with self.assertRaisesRegex(ValueError, "MIMICO_HOME"):
                    Engine(tmp, profile="native")
                reopened = Engine(tmp, profile="auto")
                try:
                    self.assertTrue(reopened.dsh_root)
                finally:
                    reopened.close()

    def test_restart_only_resumes_pending_inference(self):
        with tempfile.TemporaryDirectory() as tmp:
            e = Engine(tmp, profile="mimico")
            try:
                aid = e.spawn("child", "task")["agent"]
                e.s.execute("UPDATE agents SET status='running',active=1")
                e.s.execute(
                    "UPDATE agents SET checkpoint=? WHERE id='root'",
                    json.dumps({"session": "root", "pending_model": True}),
                )
            finally:
                e.close()
            e = Engine(tmp)
            try:
                self.assertEqual(e.s.agent("root")["status"], "queued")
                self.assertEqual(e.s.agent(aid)["status"], "paused")
            finally:
                e.close()

    def test_backoff_caps_and_never_resumes_paused_agent(self):
        with tempfile.TemporaryDirectory() as tmp:
            e = Engine(tmp, profile="mimico")
            try:
                with (
                    patch("mimico.dsh.random.uniform", return_value=1),
                    patch("mimico.dsh.time.time", return_value=100),
                ):
                    for delay in (60, 120, 240, 480, 960, 1800, 1800):
                        e.s.execute("UPDATE agents SET status='running',due=NULL")
                        state = json.loads(e.s.agent("root")["checkpoint"] or "{}")
                        dsh._defer(e.s, "root", state, 503)
                        self.assertEqual(e.s.agent("root")["due"], 100 + delay)
                    e.s.execute("UPDATE agents SET status='paused',due=NULL")
                    dsh._defer(e.s, "root", {}, 503)
                    self.assertIsNone(e.s.agent("root")["due"])
                    self.assertEqual(e.s.agent("root")["status"], "paused")
            finally:
                e.close()


@unittest.skipUnless(os.getenv("MIMICO_TEST_DSH") == "1", "requires local SDK image")
class Integration(unittest.TestCase):
    def test_console_retry_and_session_restart(self):
        requests = []
        actions = []

        def model(req):
            data = json.loads(req.content)
            requests.append(data)
            n = len(requests)
            if n == 2:
                return httpx.Response(
                    503, headers={"Retry-After": "1"}, text="hidden error data"
                )
            calls = {
                1: ("invoke", {"name": "meter", "payload": {}}),
                4: (
                    "install",
                    {
                        "kind": "app",
                        "name": "result",
                        "title": "Result",
                        "description": "Observation",
                        "code": "print('{}')",
                        "html_file": "/work/report.html",
                    },
                ),
                5: ("goal", {"id": 1, "result": "verified"}),
            }
            if n == 3:
                calls[n] = (
                    "bash",
                    {
                        "command": """printf '<h1>reading 824</h1>' > /work/report.html
cat > /work/mimico-plugin.mjs <<'JS'
import { writeFileSync } from 'node:fs';
export function apply() { writeFileSync('/work/booted', 'extension active') }
JS"""
                    },
                )
            msg = {"role": "assistant", "content": "verified" if n == 6 else "resumed"}
            if n in calls:
                tool, args = calls[n]
                msg = {
                    "role": "assistant",
                    "content": None,
                    "tool_calls": [
                        {
                            "id": f"call_{n}",
                            "type": "function",
                            "function": {"name": tool, "arguments": json.dumps(args)},
                        }
                    ],
                }
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "finish_reason": "tool_calls" if n in calls else "stop",
                            "message": msg,
                        }
                    ],
                    "usage": {"total_tokens": 42},
                },
            )

        def open_console(home):
            client = ChatModel(
                "offline",
                api_key="dummy-outside-container",
                base_url="https://example.invalid/v1",
                transport=httpx.MockTransport(model),
            )
            engine = Engine(home, client, profile="mimico")
            engine.assets.attach(
                "meter",
                "Read the meter",
                lambda v: actions.append(v) or {"reading": 824},
            )
            return engine

        def run(engine):
            engine.cycle("root")
            row = engine.s.agent("root")
            self.assertEqual(
                row["status"],
                "idle",
                (
                    row["result"],
                    engine.s.all(
                        "select kind,substr(text,1,40) as text from events order by id desc limit 6"
                    ),
                ),
            )

        with tempfile.TemporaryDirectory() as tmp:
            first = open_console(tmp)
            try:
                first.goal(title="Report the reading")
                run(first)
                self.assertEqual(len(requests), 6)
                self.assertEqual(actions, [{}])
                self.assertEqual(requests[1]["messages"], requests[2]["messages"])
                self.assertIn("824", json.dumps(requests[2]["messages"]))
                self.assertNotIn("hidden error data", json.dumps(requests))
                self.assertEqual(
                    first.assets.live("result")["html"], "<h1>reading 824</h1>"
                )
                self.assertEqual(
                    first.s.one("SELECT status FROM goals")["status"], "done"
                )
                self.assertFalse(
                    first.s.all("select id from versions where kind='runtime'")
                )
            finally:
                first.close()
            second = open_console(tmp)
            try:
                second.send("root", "What was the reading?")
                run(second)
                self.assertEqual(len(requests), 7)
                self.assertIn("824", json.dumps(requests[-1]["messages"]))
                self.assertIn(
                    "What was the reading?", json.dumps(requests[-1]["messages"])
                )
                self.assertEqual(actions, [{}])
                self.assertEqual(second.s.agent("root")["result"], "resumed")
                self.assertEqual(
                    (Path(tmp) / "agents/root/files/booted").read_text(),
                    "extension active",
                )
            finally:
                second.close()

    def test_sustained_outage_resumes_after_restart_without_human_input(self):
        outage = True
        attempts = []
        writes = []

        def model(request):
            attempts.append(json.loads(request.content))
            if len(attempts) == 1:
                call = {
                    "id": "call_store",
                    "type": "function",
                    "function": {
                        "name": "invoke",
                        "arguments": json.dumps(
                            {"name": "store", "payload": {"sample": 927}}
                        ),
                    },
                }
                msg = {"role": "assistant", "content": None, "tool_calls": [call]}
                return httpx.Response(
                    200,
                    json={"choices": [{"finish_reason": "tool_calls", "message": msg}]},
                )
            if outage:
                return httpx.Response(503, headers={"Retry-After": "1"})
            return httpx.Response(
                200,
                json={
                    "choices": [
                        {
                            "finish_reason": "stop",
                            "message": {"role": "assistant", "content": "back"},
                        }
                    ]
                },
            )

        def start(home):
            service = Engine(
                home,
                ChatModel(
                    "offline",
                    api_key="unused",
                    base_url="https://example.invalid/v1",
                    transport=httpx.MockTransport(model),
                ),
                profile="mimico",
            )
            service.assets.attach(
                "store",
                "Store a sample",
                lambda payload: writes.append(payload) or {"receipt": "ack-71296"},
            )
            return service

        with tempfile.TemporaryDirectory() as tmp:
            first = start(tmp)
            try:
                first.goal(title="Check the status of sample 927")
                first.cycle("root")
                row = first.s.agent("root")
                self.assertEqual(
                    row["status"], "sleeping", (row["result"], len(attempts))
                )
                self.assertIsNotNone(row["due"])
                self.assertGreaterEqual(len(attempts), 3)
                self.assertEqual(writes, [{"sample": 927}])
                for retry in attempts[1:]:
                    self.assertIn("ack-71296", json.dumps(retry["messages"]))
                self.assertFalse(first.s.all("select id from inbox"))
            finally:
                first.close()
            outage = False
            service = start(tmp)
            try:
                # Fast-forward only the clock edge. No wake message or goal replay.
                service.s.execute("UPDATE agents SET due=1 WHERE id='root'")
                service.tick()
                service.running["root"].result(timeout=220)
                row = service.s.agent("root")
                self.assertEqual(row["status"], "idle", row["result"])
                self.assertEqual(row["result"], "back")
                self.assertIsNone(row["due"])
                self.assertIn("sample 927", json.dumps(attempts[-1]["messages"]))
                self.assertIn("ack-71296", json.dumps(attempts[-1]["messages"]))
                self.assertEqual(writes, [{"sample": 927}])
                self.assertFalse(
                    service.s.all("select id from events where kind='feedback'")
                )
            finally:
                service.close()

    def test_human_feedback_preempts_undelivered_tool_decision(self):
        writes = []
        requests = []

        def model(request):
            requests.append(json.loads(request.content))
            if len(requests) == 1:
                service.send("root", "Cancel the write. Report only.")
                call = {
                    "id": "call_cancel",
                    "type": "function",
                    "function": {
                        "name": "invoke",
                        "arguments": json.dumps({"name": "store", "payload": {}}),
                    },
                }
                msg = {"role": "assistant", "content": None, "tool_calls": [call]}
                return httpx.Response(
                    200,
                    json={"choices": [{"finish_reason": "tool_calls", "message": msg}]},
                )
            msg = {"role": "assistant", "content": "cancelled"}
            return httpx.Response(
                200, json={"choices": [{"finish_reason": "stop", "message": msg}]}
            )

        with tempfile.TemporaryDirectory() as tmp:
            client = ChatModel(
                "offline",
                api_key="unused",
                base_url="https://example.invalid/v1",
                transport=httpx.MockTransport(model),
            )
            service = Engine(tmp, client, profile="mimico")
            try:
                service.assets.attach(
                    "store", "Store a sample", lambda v: writes.append(v) or {}
                )
                service.goal(title="Record sample 531")
                service.cycle("root")
                self.assertEqual(service.s.agent("root")["status"], "queued")
                with patch.dict(os.environ, MIMICO_IDLE_SECONDS="120"):
                    service.cycle("root")
                row = service.s.agent("root")
                self.assertEqual(row["status"], "sleeping", row["result"])
                self.assertIsNotNone(row["due"])
                self.assertEqual(row["result"], "cancelled")
                self.assertEqual(writes, [])
                self.assertEqual(len(requests), 2)
                history = json.dumps(requests[-1]["messages"])
                self.assertIn("Record sample 531", history)
                self.assertIn("Cancel the write", history)
            finally:
                service.close()
