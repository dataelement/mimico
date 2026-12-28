"""Exercise the DSH shell's program channel without an upstream model."""

import io
import json
import os
import socket
import ssl
import subprocess
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import httpx

from mimico import dsh
from mimico.engine import Engine
from mimico.llm import ChatModel


class ProgramChannel(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.engine = Engine(tmp.name, profile="mimico")
        self.addCleanup(self.engine.close)
        self.engine.s.execute("UPDATE agents SET status='running'")
        self.engine.program = Mock()

    def exchange(self, *events, ready=None):
        proc = SimpleNamespace(
            stdin=io.BytesIO(),
            stdout=io.BytesIO(b"".join(json.dumps(e).encode() + b"\n" for e in events)),
        )
        return dsh._exchange(
            self.engine,
            self.engine.s.agent("root"),
            self.engine.s.all("SELECT * FROM inbox WHERE agent='root'"),
            self.engine.s.home / "agents/root",
            proc,
            ready,
        )

    def test_isolation_diagnostic_precedes_model_and_preserves_input(self):
        self.engine.s.execute(
            "INSERT INTO inbox(agent,sender,text) VALUES('root','human','goal')"
        )
        with self.assertRaisesRegex(RuntimeError, "network isolation check failed"):
            self.exchange({"startup_error": "network_isolation"})
        self.assertTrue(self.engine.s.all("SELECT 1 FROM inbox WHERE sender='human'"))

    def test_proxy_requires_a_successful_model_response(self):
        ready = threading.Event()
        observed = []

        def request(*args):
            observed.append(ready.is_set())
            return {"usage": {}} if len(observed) == 1 else {"status": 503}

        def action(*args):
            observed.append(ready.is_set())
            return {}

        self.engine.program.return_value.side_effect = action
        with patch.object(dsh, "_request", request):
            self.exchange(
                {"request": {}},
                {"program": {}},
                {"request": {}},
                {"finish": "failed"},
                ready=ready,
            )
        self.assertEqual(observed, [False, True, False])
        self.assertFalse(ready.is_set())

    def test_no_program_before_model_acceptance_or_during_outage(self):
        action = {"program": {"op": "list"}}
        with self.assertRaisesRegex(RuntimeError, "Expected DSH model request"):
            self.exchange(action)
        with (
            patch.object(dsh, "_request", return_value={"status": 503}),
            self.assertRaisesRegex(RuntimeError, "Unexpected DSH event"),
        ):
            self.exchange({"request": {}}, action)
        self.engine.program.assert_not_called()

    def test_interrupt_between_actions_does_not_replay_or_continue(self):
        def act(payload):
            self.engine.send("root", "Stop the batch")
            return {"ok": True, "result": 1}

        program = self.engine.program.return_value
        program.side_effect = act
        action = {"program": {"op": "call"}}
        with patch.object(dsh, "_request", return_value={"usage": {}}):
            self.assertIsNone(self.exchange({"request": {}}, action, action))
        program.assert_called_once_with(action["program"])
        self.assertTrue(self.engine.s.all("SELECT 1 FROM inbox WHERE sender='human'"))

    def test_pause_blocks_the_remaining_batch(self):
        program = self.engine.program.return_value
        program.side_effect = lambda _: self.engine.control("root", "pause")
        action = {"program": {"op": "call"}}
        with patch.object(dsh, "_request", return_value={"usage": {}}):
            self.assertIsNone(self.exchange({"request": {}}, action, action))
        program.assert_called_once_with(action["program"])
        self.assertEqual(self.engine.s.agent("root")["status"], "paused")


@unittest.skipUnless(os.getenv("MIMICO_TEST_DSH") == "1", "requires local SDK image")
class ShellIntegration(unittest.TestCase):
    def test_public_https_from_shell_with_a_local_tls_peer(self):
        # Only the final IP dial is substituted. No internet, DNS or model key.
        tmp = self.enterContext(tempfile.TemporaryDirectory())
        cert, key = Path(tmp) / "cert.pem", Path(tmp) / "key.pem"
        subprocess.run(
            [
                "openssl",
                "req",
                "-x509",
                "-newkey",
                "ec",
                "-pkeyopt",
                "ec_paramgen_curve:prime256v1",
                "-nodes",
                "-days",
                "1",
                "-subj",
                "/CN=fixture",
                "-addext",
                "subjectAltName=IP:93.184.216.34",
                "-keyout",
                str(key),
                "-out",
                str(cert),
            ],
            check=True,
            capture_output=True,
        )
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert, key)
        command = """python3 - <<'PY'
import ssl, urllib.request
with urllib.request.urlopen('https://93.184.216.34/', timeout=5,
        context=ssl.create_default_context(cafile='/work/fixture.pem')) as r:
    print(r.read().decode())
PY"""
        calls = []

        def model(messages, tools):
            calls.append(messages)
            if len(calls) > 1:
                return {"role": "assistant", "content": "done"}
            return {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {
                        "id": "get",
                        "type": "function",
                        "function": {
                            "name": "bash",
                            "arguments": json.dumps({"command": command}),
                        },
                    }
                ],
            }

        self.enterContext(patch.dict(os.environ, MIMICO_NETWORK="public"))
        engine = Engine(tmp, model, profile="mimico")
        self.addCleanup(engine.close)
        engine.goal(title="Read the page")
        files = engine.s.home / "agents/root/files"
        files.mkdir(parents=True, exist_ok=True)
        (files / "fixture.pem").write_bytes(cert.read_bytes())
        upstream, peer = socket.socketpair()
        self.addCleanup(upstream.close)
        self.addCleanup(peer.close)

        def serve():
            peer.settimeout(10)
            with context.wrap_socket(peer, server_side=True) as conn:
                with conn.makefile("rb") as stream:
                    while stream.readline() not in (b"\r\n", b""):
                        pass
                conn.sendall(b"HTTP/1.1 200 OK\r\nContent-Length: 7\r\n\r\nweb-ok!")

        def connect(_):
            threading.Thread(target=serve, daemon=True).start()
            return upstream

        with patch("mimico.egress._connect", side_effect=connect) as dial:
            engine.cycle("root")
            self.assertEqual(engine.s.agent("root")["result"], "done")
            self.assertIn("web-ok!", calls[-1][-1]["content"])
            dial.assert_called_once()

    def test_single_bash_decision_drives_multiple_sdk_calls(self):
        command = """python3 - <<'PY'
import os
from http.client import HTTPConnection
from urllib.parse import urlsplit
from mimico import tools

assert os.statvfs('/opt/mimico-sdk').f_flag & os.ST_RDONLY
gateway = urlsplit(os.environ['MIMICO_GATEWAY'])
assert gateway.hostname == '127.0.0.1'
for data, size, status in [(b'[]', 2, 400), (b'{', 1, 400), (b'', 262145, 413)]:
    client = HTTPConnection(gateway.hostname, gateway.port, timeout=5)
    client.request('POST', '/program', data, {'Content-Length': str(size)})
    assert client.getresponse().status == status
    client.close()
names = tools.list()
assert isinstance(names, list) and all(isinstance(n, str) for n in names)
assert 'sensor' in names
assert tools.describe('sensor')['parameters']['properties']['x']['type'] == 'integer'
readings = [tools.call('sensor', {'x': x})['reading'] for x in range(1, 13)]
print('batch:', sum(readings))
PY"""
        requests, actions = [], []

        def model(request):
            requests.append(json.loads(request.content))
            if len(requests) == 1:
                call = {
                    "id": "call_batch",
                    "type": "function",
                    "function": {
                        "name": "bash",
                        "arguments": json.dumps({"command": command}),
                    },
                }
                msg = {"role": "assistant", "content": None, "tool_calls": [call]}
                reason = "tool_calls"
            else:
                msg = {"role": "assistant", "content": "done"}
                reason = "stop"
            return httpx.Response(
                200, json={"choices": [{"message": msg, "finish_reason": reason}]}
            )

        client = ChatModel(
            "offline",
            api_key="mock",
            base_url="https://example.invalid/v1",
            transport=httpx.MockTransport(model),
        )
        with tempfile.TemporaryDirectory() as tmp:
            engine = Engine(tmp, client, profile="mimico")
            try:
                engine.limit = 2  # Fewer than 12 calls even at 4 console tools/turn.
                engine.assets.attach(
                    "sensor",
                    "Read a sensor",
                    lambda p: actions.append(p["x"]) or {"reading": 3 * p["x"]},
                    parameters={
                        "type": "object",
                        "properties": {"x": {"type": "integer"}},
                        "required": ["x"],
                    },
                )
                engine.goal(title="Measure the sensors")
                with patch.object(engine, "program", wraps=engine.program) as factory:
                    engine.cycle("root")
                row = engine.s.agent("root")
                self.assertEqual(row["result"], "done")
                self.assertEqual(len(requests), 2)
                self.assertIn("batch: 234", requests[-1]["messages"][-1]["content"])
                self.assertEqual(actions, list(range(1, 13)))
                factory.assert_called_once_with("root", engine.s.home / "agents/root")
            finally:
                engine.close()

    def test_child_adapts_to_feedback_and_composes_new_tool_in_same_wake(self):
        work = """import json, sys
from mimico import tools
data = json.load(sys.stdin)
print(json.dumps(tools.call("step", data) if data else {}))"""
        code = f"""python3 - <<'PY'
from mimico import tools
names = tools.list()
assert "step" in names and "private" not in names
assert "core.goal" not in names and "core.contact_human" not in names
tools.call("core.install", {{
    "kind":"tool", "name":"start", "title":"Start", "description":"First sample",
    "code": {work!r}
}})
assert "start" in tools.list()
feedback = tools.call("start", {{"value": 0}})
while not feedback["done"]:
    feedback = tools.call("step", {{"value": feedback["next"]}})
print("finished", feedback["count"])
PY"""
        observations, messages = [], []

        def step(data):
            assert data["value"] == (observations[-1] if observations else 0)
            value = (data["value"] * 3 + 1) % 991
            observations.append(value)
            n = len(observations)
            return {"next": value, "count": n, "done": n == 256}

        def model(request):
            messages.append(json.loads(request.content)["messages"])
            msg = {"role": "assistant", "content": "done"}
            reason = "stop"
            if len(messages) == 1:
                reason = "tool_calls"
                msg.update(
                    content=None,
                    tool_calls=[
                        {
                            "id": "run",
                            "type": "function",
                            "function": {
                                "name": "bash",
                                "arguments": json.dumps({"command": code}),
                            },
                        }
                    ],
                )
            return httpx.Response(
                200, json={"choices": [{"message": msg, "finish_reason": reason}]}
            )

        with tempfile.TemporaryDirectory() as tmp:
            client = ChatModel(
                "offline",
                api_key="mock",
                base_url="https://example.invalid/v1",
                transport=httpx.MockTransport(model),
            )
            engine = Engine(tmp, client, profile="mimico")
            try:
                child = engine.spawn("Reader", "Collect observations")["agent"]
                engine.assets.attach(
                    "private", "Only root", lambda _: self.fail("Not authorized")
                )
                engine.assets.attach("step", "Step", step, agents=[child])
                engine.cycle(child)
                self.assertEqual(engine.s.agent(child)["status"], "idle")
                self.assertEqual(len(messages), 2)
                self.assertIn("finished 256", messages[1][-1]["content"])
                self.assertEqual(len(observations), 256)
                self.assertEqual(engine.assets.live("start")["owner"], child)
                self.assertEqual(
                    len(
                        engine.s.all(
                            "SELECT id FROM events WHERE agent=? AND kind='call' AND text='step'",
                            child,
                        )
                    ),
                    256,
                )
            finally:
                engine.close()
