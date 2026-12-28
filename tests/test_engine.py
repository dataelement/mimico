"""End-to-end host tests. Script the model responses, run the real programs."""

import json
import os
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from mimico import protocol, sandbox
from mimico.api import create


def tool(operation, **kwargs):
    return {
        "role": "assistant",
        "content": "",
        "tool_calls": [
            {
                "type": "function",
                "id": "call_" + operation,
                "function": {"name": operation, "arguments": json.dumps(kwargs)},
            }
        ],
    }


def install(name, code, kind="tool", **extra):
    return tool(
        "install",
        name=name,
        code=code,
        kind=kind,
        title=name,
        description="created in the running agent",
        **extra,
    )


class Playback:
    model = "offline-playback"
    last_usage = {"total_tokens": 7, "prompt_tokens": 5, "completion_tokens": 2}

    def __init__(self):
        self.script = []
        self.inputs = []

    def __call__(self, messages, tools):
        self.inputs.append(messages)
        item = self.script.pop(0)
        return {"role": "assistant", "content": item} if isinstance(item, str) else item


class ConsoleToolTest(unittest.TestCase):
    def test_root_only_and_payload_bounds(self):
        tools = protocol.schema("root", False, [])
        child = protocol.schema("child", True, [])
        for name, length in (("contact_human", 16000), ("express", 80)):
            protocol.check(tools, name, {"text": "字" * length})
            with self.assertRaises(ValueError):
                protocol.check(child, name, {"text": "Hi"})
            for args in (
                {},
                {"text": " \t\n"},
                {"text": "x" * (length + 1)},
                {"text": "Hi", "category": "note"},
            ):
                with self.subTest(name=name), self.assertRaises(ValueError):
                    protocol.check(tools, name, args)
        frame = "fA9" * 12
        for n in (2, 8):
            protocol.check(tools, "express", {"text": "Hi", "frames": [frame] * n})
        for invalid in (
            None,
            frame,
            [],
            [frame],
            [frame] * 9,
            [frame, 17],
            [frame, frame[:-1]],
            [frame, frame + "\n"],
            [frame, "g" * 36],
        ):
            with self.subTest(frames=invalid), self.assertRaises(ValueError):
                protocol.check(tools, "express", {"text": "Hi", "frames": invalid})


@unittest.skipUnless(sandbox.available(), "requires Linux bwrap sandbox")
class EngineTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        self.token = "offline-replay-worker-token-" * 2
        env = patch.dict(
            os.environ,
            MIMICO_RELAY_TOKEN=self.token,
            MIMICO_RELAY_KEYS="",
            MIMICO_HARNESS="0",
            MIMICO_MAX_AGENTS="6",
            MIMICO_TURNS="12",
            MIMICO_TEMPLATE="default",
        )
        env.start()
        self.addCleanup(env.stop)
        self.model = Playback()
        self.connect()

    def connect(self):
        self.app = create(self.home, self.model)
        self.engine = self.app.state.engine
        self.addCleanup(self.engine.close)
        # Only the scheduler test opts into the ASGI lifespan thread. The other
        # tests drive individual decisions and clock edges deterministically.
        self.client = TestClient(self.app, headers={"X-Mimico": "console"})
        self.addCleanup(self.client.close)

    def state(self):
        r = self.client.get("/api/state")
        r.raise_for_status()
        return r.json()

    def post(self, action, *, expected=200, **body):
        r = self.client.post("/api/action/" + action, json=body)
        self.assertEqual(r.status_code, expected, r.text)
        return r.json()

    def cycle(self, *responses, aid="root", status="idle"):
        self.model.script.extend(responses)
        self.engine.cycle(aid)
        agent = self.engine.s.agent(aid)
        self.assertEqual(agent["status"], status, agent["result"])
        self.assertFalse(self.model.script)
        return agent

    def receipts(self, *args):
        context = self.client.get("/api/context/root").json()
        return [
            json.loads(m["content"])
            for m in context["messages"]
            if m.get("role") == "tool" and m["tool_call_id"] in args
        ]

    def test_long_observation_survives_context_edit_and_keeps_valid_json(self):
        rows = {"rows": [{"id": n, "reading": "測定値"} for n in range(360)]}
        self.engine.assets.attach("sensor", "Read sensor", lambda _: rows)
        self.post("feedback", text="Check the output")
        self.cycle(tool("invoke", name="sensor", payload={}), "Received")
        receipt = self.receipts("call_invoke")[0]
        path = receipt["result_file"]
        self.assertRegex(path, r"^/work/receipt-[0-9a-f]{64}\.json$")
        self.assertLess(len(json.dumps(receipt)), 3000)
        event = self.engine.s.one("SELECT detail FROM events WHERE kind='tool'")
        self.assertEqual(json.loads(json.loads(event["detail"])), rows)
        self.post("feedback", text="Read the last entry")
        self.cycle(
            tool(
                "bash", command="echo '[[CTX_TURN 1 role=summary]]' > LIVE_CTX_MAIN.txt"
            ),
            tool(
                "bash",
                command=f'python3 -c \'import json; print(json.load(open("{path}"))["rows"][-1]["id"])\'',
            ),
            "Done",
        )
        self.assertEqual(self.receipts("call_bash")[-1]["stdout"].strip(), "359")
        self.assertFalse(self.receipts("call_invoke"))

    def test_immediate_receipt_for_custom_runtime_remains_usable(self):
        self.engine.assets.attach(
            "sensor", "Read sensor", lambda _: {"data": "あ" * 4000}
        )
        loop = """import sys, json
p = json.load(sys.stdin)
if p['phase']=='receipt' and json.loads(p['messages'][-1]['content']).get('data'):
    n = len(json.loads(p['messages'][-1]['content'])['data'])
    print(json.dumps({'action': 'rest', 'text':str(n)}))
else:
    print(json.dumps({'action':'tool', 'name':'invoke', 'args':{'name':'sensor','payload':{}}}))
"""
        self.post("feedback", text="Read the sensor")
        self.assertEqual(
            self.cycle(install("runtime-root", loop, "runtime"))["result"], "4000"
        )

    def test_storage_failure_does_not_retry_tool_or_leak_paths(self):
        calls = []

        def collect(payload):
            calls.append(payload)
            return "large" * 16000

        self.engine.assets.attach("sensor", "Read sensor", collect)
        self.post("feedback", text="Read once")
        replace = os.replace

        def fail_receipt(src, dst):
            if Path(dst).name.startswith("receipt-"):
                raise OSError("private")
            return replace(src, dst)

        with patch("mimico.receipts.os.replace", side_effect=fail_receipt):
            self.cycle(tool("invoke", name="sensor", payload={}), "Received")
        self.assertEqual(calls, [{}])
        notice = self.receipts("call_invoke")[0]
        self.assertNotIn("private", str(notice))
        self.assertNotIn("result_file", notice)
        self.assertIn("Tool completed", notice["notice"])
        self.assertEqual(list((self.home / "agents/root/files").iterdir()), [])

    def test_file_receipt_respects_byte_limits_and_reuses_names(self):
        clm = self.engine._new_context(
            self.engine.s.agent("root"), {"prompt": "", "clm": True}
        )
        self.assertEqual(clm.tool_json("0"), "0")
        raw = json.dumps("字" * 3000, ensure_ascii=False)
        first = json.loads(clm.tool_json(raw))
        self.assertEqual(first, json.loads(clm.tool_json(raw)))
        self.assertIn("result_file", first)
        self.assertEqual(first["bytes"], len(raw.encode()))
        with (clm.path / "files" / "receipt-full.json").open("wb") as f:
            f.truncate(64 * 1024 * 1024)
        self.assertNotIn("result_file", json.loads(clm.tool_json(raw)))
        self.assertEqual(
            (clm.path / "files" / Path(first["result_file"]).name).read_text(), raw
        )

    def test_goal_event_author_is_per_action_without_leaking_detail(self):
        goal = self.post("goal", text="Review the draft")
        self.engine.goal(
            actor="root", id=goal["id"], status="done", result="private result"
        )
        self.engine.s.log("root", "answer", "Done", {"author": "human"})
        events = self.state()["events"]
        self.assertNotIn("author", events[0])
        previous = self.client.get("/api/events", params={"before": events[0]["id"]})
        previous.raise_for_status()
        self.assertEqual(previous.json(), events[1:])
        goals = [e for e in events if e["kind"] == "goal"]
        self.assertEqual([e["author"] for e in goals], ["root", "human"])
        self.assertTrue(all("detail" not in e for e in events))
        self.assertNotIn("private result", previous.text)

    def test_console_contact_survives_answers_and_only_feedback_wakes_root(self):
        self.assertIsNone(self.state()["contact"])
        self.post("feedback", text="Review the draft")
        first = self.cycle(
            tool("contact_human", text="Which draft?"), "Waiting for your reply"
        )
        self.assertEqual(first["wakes"], 1)
        self.assertFalse(self.engine.s.all("SELECT * FROM inbox"))
        contact = self.state()["contact"]
        self.assertEqual(set(contact), {"id", "agent", "ts", "text"})
        self.assertEqual(contact["agent"], "root")
        self.assertEqual(contact["text"], "Which draft?")
        self.assertEqual(
            self.receipts("call_contact_human"), [{"event_id": contact["id"]}]
        )
        with self.engine.s.db(True) as db:
            self.engine.s.log("other", "contact", "Unrelated", db=db)
            for _ in range(121):
                self.engine.s.log("root", "answer", "Regular reply", db=db)
        self.engine.close()
        self.connect()
        state = self.state()
        self.assertTrue(all(e["kind"] == "answer" for e in state["events"]))
        self.assertEqual(state["contact"], contact)
        self.post("feedback", text="The April draft")
        self.assertEqual(self.engine.s.agent("root")["status"], "queued")
        second = self.cycle(tool("contact_human", text="Draft is ready"), "Done")
        self.assertEqual(second["wakes"], 2)
        self.assertIn("The April draft", self.model.inputs[-2][-1]["content"])
        self.assertEqual(self.state()["contact"]["text"], "Draft is ready")

    def test_expression_expiration_preserves_animation_in_history(self):
        self.assertIsNone(self.state()["expression"])
        frames = ["800" + "000" * 11, "000" * 11 + "001"]
        self.post("wake")
        self.cycle(
            tool("express", text="Working", frames=frames),
            tool("express", text="Invalid", frames=[frames[0]]),
            "Done",
        )
        self.assertIn("error", self.receipts("call_express")[-1])
        self.engine.s.log("other", "expression", "Other", {"frames": []})
        expression = self.state()["expression"]
        self.assertEqual(set(expression), {"id", "agent", "ts", "text", "frames"})
        self.assertEqual(expression["agent"], "root")
        self.assertEqual(expression["text"], "Working")
        self.assertEqual(expression["frames"], frames)
        with patch("mimico.api.time.time", return_value=expression["ts"] + 39):
            self.assertEqual(self.state()["expression"], expression)
        with patch("mimico.api.time.time", return_value=expression["ts"] + 40):
            self.assertIsNone(self.state()["expression"])
        event = self.client.get(f"/api/events/{expression['id']}").json()
        self.assertEqual(event["kind"], "expression")
        self.assertEqual(json.loads(event["detail"]), {"frames": frames})
        self.post("wake")
        self.cycle(tool("express", text="Thinking"), "Done")
        self.assertEqual(self.state()["expression"]["frames"], [])

    def test_one_reply_is_visible_but_does_not_close_or_overwrite_other_goals(self):
        gid = self.post("goal", text="What is two plus two?")["id"]
        self.cycle("4")
        goal = self.state()["goals"][0]
        self.assertEqual((goal["status"], goal["result"]), ("active", "4"))
        self.post("goal", id=gid, status="done")
        self.post("goal", text="First")
        self.post("goal", text="Second")
        self.cycle("Unassigned batch reply")
        self.assertEqual([g["result"] for g in self.state()["goals"]], ["", "", "4"])

    def test_completed_queued_goal_is_removed_before_resume(self):
        self.post("pause")
        gid = self.post("goal", text="Obsolete request")["id"]
        self.post("goal", id=gid, status="done")
        self.post("resume")
        self.cycle("Waiting")
        self.assertNotIn("Obsolete request", str(self.model.inputs))

    def test_external_stop_preserves_late_completion(self):
        self.post("pause")
        aid = self.post("spawn", name="Coder", text="Read file", runtime="claude")[
            "agent"
        ]
        job = self.cycle(aid=aid, status="queued")["job"]
        headers = {
            "X-Mimico-Device": "testing",
            "Authorization": "Bearer " + self.token,
        }
        claim = {"lease": "b" * 32, "runtimes": ["claude"]}
        self.client.post(
            "/api/relay/claim", json=claim, headers=headers
        ).raise_for_status()
        self.post("stop", agent=aid)
        self.engine.tick()
        self.assertEqual(self.engine.s.agent(aid)["status"], "cancelling")
        self.assertTrue(self.engine.relay.get(job)["cancel_requested"])
        receipt = dict(
            lease=claim["lease"], id=job, result="Already done", status="succeeded"
        )
        self.client.post(
            "/api/relay/finish", json=receipt, headers=headers
        ).raise_for_status()
        self.engine.tick()
        row = self.engine.s.agent(aid)
        self.assertEqual(row["status"], "stopped")
        self.assertIsNone(row["job"])
        self.assertIn("Already done", row["result"])

    def test_goals_advance_independently_and_preserve_paused_human_goal(self):
        a = self.post("goal", text="Compute the mean of 30, 45, 60")["id"]
        b = self.post("goal", text="Collect sensor readings each week")["id"]
        self.post("goal", id=b, status="paused")
        self.cycle(
            tool("bash", command="python3 -c 'print(sum([30,45,60])//3)'"),
            tool("goal", id=a, result="45"),
            tool("goal", id=b, result="override"),
            "Mean is 45",
        )
        self.assertEqual(self.receipts("call_bash")[0]["stdout"].strip(), "45")
        self.assertIn("error", self.receipts("call_goal")[-1])
        goals = {g["id"]: g for g in self.state()["goals"]}
        self.assertEqual(goals[a]["status"], "done")
        self.assertEqual(goals[a]["result"], "45")
        self.assertEqual(goals[b]["status"], "paused")
        self.post("goal", id=b, status="active")
        self.cycle(
            tool("goal", title="Follow up on missing observations"), status="queued"
        )
        self.cycle("Plan complete")
        self.assertEqual(self.state()["goals"][0]["author"], "root")

    def test_immediate_human_wake_preserves_future_alarm_and_pause(self):
        def wait_for(wakes, status):
            deadline = time.monotonic() + 12
            while time.monotonic() < deadline:
                agent = self.engine.s.agent("root")
                if agent["wakes"] == wakes and agent["status"] == status:
                    return agent
                time.sleep(0.03)
            self.fail(str((agent["wakes"], agent["status"], agent["result"])))

        self.model.script.extend(
            [
                tool("set_wakeup", seconds=3600, reason="Review again"),
                "Sleeping",
                "Changed plan",
                "Resumed",
            ]
        )
        with self.client:
            self.post("goal", text="Produce a weekly newsletter")
            planned = wait_for(1, "sleeping")
            self.post("feedback", text="Focus on original sources")
            changed = wait_for(2, "sleeping")
            self.assertEqual(changed["due"], planned["due"])
            self.assertEqual(changed["result"], "Changed plan")
            self.assertIn(
                "Focus on original sources", self.model.inputs[-1][-1]["content"]
            )
            self.post("pause")
            self.post("feedback", text="Add the references")
            self.assertEqual(self.engine.s.agent("root")["status"], "paused")
            self.post("resume")
            resumed = wait_for(3, "sleeping")
            self.assertEqual(resumed["result"], "Resumed")
            self.assertIn("Add the references", self.model.inputs[-1][-1]["content"])
            # Simulate the same deadline elapsing without waiting one hour.
            self.model.script.append("Scheduled review")
            self.engine.s.execute(
                "UPDATE agents SET due=? WHERE id='root'", time.time() - 1
            )
            self.engine.signal.set()
            scheduled = wait_for(4, "idle")
            self.assertIsNone(scheduled["due"])
            self.assertEqual(scheduled["result"], "Scheduled review")
            self.assertIn("Review again", self.model.inputs[-1][-1]["content"])

    def test_live_context_mutation_preserves_prefix_across_restart(self):
        self.post("feedback", text="initial discussion")
        self.cycle(
            tool(
                "bash",
                command="printf 'retained observations' > /work/LIVE_CTX_MAIN.txt",
            ),
            "Context updated",
        )
        snap = self.client.get("/api/context/root").json()
        self.assertEqual(snap["edits"], 1)
        self.assertEqual(snap["messages"][:2], self.model.inputs[0][:2])
        self.assertEqual(snap["messages"][2]["content"], "retained observations")
        self.assertIn("edit", [e["kind"] for e in self.state()["events"]])
        self.engine.close()
        self.connect()
        self.post("feedback", text="resume")
        self.cycle("Remembered")
        self.assertEqual(self.model.inputs[-1][2]["content"], "retained observations")

    def test_agent_creates_tool_and_child_then_grants_and_revokes(self):
        self.post("goal", text="Ask a worker to normalize 120 centimetres")
        code = "import sys,json;print(json.load(sys.stdin)['cm']/100)"
        self.cycle(
            install("metres", code, probe={"cm": 50}),
            tool(
                "spawn",
                name="Assistant",
                task="Convert 120 cm",
                runtime="native",
                template="minimal",
            ),
            "Waiting",
        )
        child = self.receipts("call_spawn")[0]["agent"]
        with self.assertRaises(ValueError):
            self.engine.assets.invoke(child, "metres", {"cm": 120})
        with self.assertRaises(ValueError):
            self.engine.spawn("Too deep", "task", parent=child)
        self.post("share", agent=child, name="metres")
        self.cycle(
            tool("invoke", name="metres", payload={"cm": 120}), "1.2 metres", aid=child
        )
        self.assertEqual(self.model.inputs[-1][-1]["content"], "1.2")
        self.assertEqual(self.engine.s.agent("root")["status"], "queued")
        self.cycle(tool("share", name="metres", agent=child, grant=False), "Done")
        self.assertIn("1.2 metres", self.model.inputs[-2][-1]["content"])
        self.assertNotIn(
            "metres", [e["name"] for e in self.engine.assets.catalog(child)]
        )
        self.post("stop", agent=child)
        self.post("feedback", agent=child, text="hello", expected=400)

    def test_feedback_during_inference_preempts_pending_action(self):
        self.post("goal", text="Prepare a report")
        fired = []

        def model(messages, tools):
            if not fired:
                fired.append(True)
                self.engine.send("root", "Cancel report, wait for me")
                return tool("bash", command="touch should-not-run")
            return {"role": "assistant", "content": "Waiting for input"}

        self.engine.model = model
        self.cycle(status="queued")
        self.assertFalse((self.home / "agents/root/files/should-not-run").exists())
        self.assertEqual(self.cycle()["result"], "Waiting for input")
        self.assertNotIn("call", [e["kind"] for e in self.state()["events"]])

    def test_external_environment_observation_is_restricted_and_secret_stays_on_host(
        self,
    ):
        import httpx

        self.engine.close()
        (self.home / "environment.json").write_text(
            json.dumps(
                [
                    {
                        "name": "sensor",
                        "description": "Temperature",
                        "url": "https://example.invalid/temperature",
                        "token_env": "MIMICO_TEST_TOKEN",
                    }
                ]
            )
        )
        self.connect()
        self.assertIn(
            "sensor", [item["name"] for item in self.engine.assets.catalog("root")]
        )
        with self.assertRaises(ValueError):
            self.engine.assets.invoke("worker", "sensor", {})
        secret = "server-only-sensor-token"
        self.post("goal", text="Record temperature")
        with (
            patch.dict(os.environ, MIMICO_TEST_TOKEN=secret),
            patch.object(httpx, "Client") as api,
        ):
            mock = api.return_value.__enter__.return_value
            mock.post.return_value.json.return_value = {"degC": 26}
            self.cycle(tool("invoke", name="sensor", payload={"id": "ABC"}), "26°C")
            self.assertEqual(
                mock.post.call_args.kwargs["headers"]["Authorization"],
                "Bearer " + secret,
            )
        self.assertEqual(self.receipts("call_invoke"), [{"degC": 26}])
        self.assertNotIn(secret, str(self.state()))
        self.assertNotIn(secret, str(self.model.inputs))

    def test_app_snapshots_workspace_page_without_sharing_files(self):
        self.post("feedback", text="Publish the report")
        code = "import os, json; print(json.dumps(os.path.exists('/work/report.html')))"
        self.cycle(
            tool("bash", command="printf '<h1>観測</h1>' > report.html"),
            install("report", code, "app", html_file="/work/report.html"),
            tool("bash", command="echo changed > report.html"),
            "Ready",
        )
        version = self.receipts("call_install")[0]["version"]
        self.assertEqual(
            self.client.get(f"/api/version/{version}").json()["html"], "<h1>観測</h1>"
        )
        self.assertFalse(self.post("invoke", name="report", id=version)["output"])

    def test_app_page_path_is_confined_to_the_caller(self):
        root = self.engine.s.agent("root")
        clm = self.engine._new_context(root, {"prompt": "test", "clm": True})
        work = clm.path / "files"
        work.mkdir(exist_ok=True)
        (clm.path / "outside.html").write_text("sensitive")
        (work / "link.html").symlink_to("../outside.html")
        (work / "ok.html").write_text("OK")
        args = dict(
            name="example",
            kind="app",
            title="App",
            description="Page",
            code="print('{}')",
        )
        for fields in [
            {"html_file": "/work/../outside.html"},
            {"html_file": str(clm.path / "outside.html")},
            {"html_file": "link.html"},
            {"html_file": "ok.html", "html": "conflict"},
            {"html_file": "ok.html", "kind": "tool"},
        ]:
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                self.engine.tool("root", "install", args | fields, clm)
        with self.assertRaises(ValueError):
            protocol.check(
                protocol.schema("root", False, []),
                "install",
                args | {"name": "Unusable Name"},
            )

    def test_generated_app_persists_data_across_versions_and_rollback(self):
        self.post("goal", text="Build an observation count dashboard")
        page = '<output id="count"></output><script>window.mimico.call({}).then(console.log)</script>'
        program = """import json, sys
from pathlib import Path
file = Path("data")
current = int(file.read_text()) if file.exists() else 0
n = current + json.load(sys.stdin).get('add',0)
file.write_text(str(n))
print(json.dumps({'count': n, 'v': 1}))
"""
        spec = install("counter", program, "app", html=page, probe={"add": 1000})
        self.cycle(spec, "Ready")
        v1 = self.receipts("call_install")[0]["version"]
        self.assertEqual(self.client.get(f"/api/version/{v1}").json()["html"], page)
        out = self.post("invoke", name="counter", id=v1, payload={"add": 4})
        self.assertEqual(out["output"], {"count": 4, "v": 1})
        self.post("feedback", text="upgrade")
        self.cycle(
            install("counter", program.replace("'v': 1", "'v': 2"), "app", html=page),
            "Done",
        )
        v2 = self.receipts("call_install")[-1]["version"]
        self.post("invoke", name="counter", id=v1, expected=400)
        self.assertEqual(
            self.post("invoke", name="counter", id=v2)["output"], {"count": 4, "v": 2}
        )
        self.post("restore", id=v1)
        self.assertEqual(
            self.post("invoke", name="counter", id=v1)["output"], {"count": 4, "v": 1}
        )
        self.assertEqual(
            len(
                [
                    a
                    for a in self.state()["assets"]
                    if a["name"] == "counter" and a["active"]
                ]
            ),
            1,
        )

    def test_two_generations_can_replace_the_loop_then_restore_the_template(self):
        # The first generated program writes a successor. Its replacement
        # handles later wakes without any additional model decisions.
        original = self.engine.assets.live("runtime-root")["id"]
        successor = """import json,sys
packet=json.load(sys.stdin)
print(json.dumps({"action":"rest","text":"ready "+packet["agent"]}))
"""
        next_decision = {
            "action": "tool",
            "name": "install",
            "args": {
                "name": "runtime-root",
                "kind": "runtime",
                "title": "Next loop",
                "description": "A loop with a changed welcome",
                "code": successor,
            },
        }
        first = "import json\nprint(json.dumps(" + repr(next_decision) + "))"
        self.post("goal", text="Exercise a second generation")
        result = self.cycle(install("runtime-root", first, "runtime"))
        self.assertEqual(result["result"], "ready root")
        self.assertEqual(len(self.model.inputs), 1)
        self.assertEqual(self.engine.assets.live("runtime-root")["code"], successor)
        versions = [v for v in self.state()["assets"] if v["name"] == "runtime-root"]
        self.assertEqual(len(versions), 3)
        self.post("restore", id=original)
        self.post("wake")
        self.assertEqual(self.cycle("Original loop")["result"], "Original loop")

    def test_chat_completions_tool_round_trip_and_no_retry_on_failure(self):
        import httpx

        from mimico.llm import ChatModel

        requests = []

        def serve(req):
            self.assertEqual(req.url.path, "/v1/chat/completions")
            self.assertEqual(req.headers["authorization"], "Bearer offline-test")
            payload = json.loads(req.content)
            requests.append(payload)
            if len(requests) > 2:
                return httpx.Response(429)
            if len(requests) == 1:
                self.assertIn("bash", [t["function"]["name"] for t in payload["tools"]])
                message = tool("bash", command="printf verified")
                reason = "tool_calls"
            else:
                receipt = payload["messages"][-1]
                self.assertEqual(receipt["role"], "tool")
                self.assertEqual(json.loads(receipt["content"])["stdout"], "verified")
                message = {"role": "assistant", "content": "confirmed"}
                reason = "stop"
            return httpx.Response(
                200,
                json={
                    "choices": [{"message": message, "finish_reason": reason}],
                    "usage": {"total_tokens": 10},
                },
            )

        self.engine.model = ChatModel(
            "offline",
            api_key="offline-test",
            base_url="https://example.invalid/v1",
            transport=httpx.MockTransport(serve),
        )
        self.post("feedback", text="Test request")
        row = self.cycle()
        self.assertEqual((row["result"], row["cost"]), ("confirmed", 20))
        self.post("feedback", text="Expect a rate limit")
        self.assertIn("429", self.cycle(status="error")["result"])
        self.assertEqual(len(requests), 3)

    def test_self_modification_probe_failure_and_reversal(self):
        original = self.engine.assets.live("runtime-root")["id"]
        self.post("goal", text="Use a custom decision loop")
        bad = install("runtime-root", "print('{}')", "runtime")
        good = install(
            "runtime-root",
            """print('{"action":"rest","text":"custom runtime"}')""",
            "runtime",
        )
        agent = self.cycle(bad, good)
        self.assertIn("error", self.receipts("call_install")[0])
        self.assertEqual(agent["result"], "custom runtime")
        self.post("wake")
        self.assertEqual(self.cycle()["result"], "custom runtime")
        self.post("restore", id=original)
        self.post("wake")
        self.assertEqual(self.cycle("Original")["result"], "Original")

    def test_disconnected_external_result_unknown_then_reconciled_once(self):
        relay = self.engine.relay
        now = time.time()
        relay.clock = lambda: now
        self.post("pause")
        aid = self.post(
            "spawn", name="Developer", text="Review README", runtime="codex"
        )["agent"]
        job = self.cycle(aid=aid, status="queued")["job"]
        headers = {
            "X-Mimico-Device": "offline-test",
            "Authorization": "Bearer " + self.token,
        }
        claim = {"lease": "a" * 32, "runtimes": ["codex"]}
        got = self.client.post("/api/relay/claim", json=claim, headers=headers)
        self.assertEqual(got.json()["job"]["id"], job)
        self.engine.tick()
        self.assertEqual(self.engine.s.agent(aid)["status"], "running")
        now += 86400
        self.engine.tick()
        self.assertEqual(self.engine.s.agent(aid)["status"], "unknown")
        self.post("feedback", agent=aid, text="do it again", expected=400)
        receipt = dict(
            lease=claim["lease"], id=job, result="Reviewed", status="succeeded"
        )
        self.client.post(
            "/api/relay/finish", json=receipt, headers=headers
        ).raise_for_status()
        self.engine.tick()
        self.engine.tick()
        self.assertEqual(self.engine.s.agent(aid)["status"], "succeeded")
        self.assertEqual(len(self.state()["relay"]["jobs"]), 1)
        self.post("resume")
        self.cycle("Thanks")
        self.assertIn("Reviewed", self.model.inputs[-1][-1]["content"])

    def test_failed_harness_request_awaits_operator_instead_of_replaying(self):
        self.post("pause")
        self.engine.dsh = True
        aid = self.post(
            "spawn", name="Offline", text="Review source", runtime="deepseek-harness"
        )["agent"]
        with patch(
            "mimico.engine.harness.run_harness", side_effect=RuntimeError("unavailable")
        ) as sdk:
            self.cycle(aid=aid, status="error")
            self.engine.tick()
            self.assertFalse(self.engine.running)
            sdk.assert_called_once()

    def test_guard_and_recovery_after_uncertain_interruption(self):
        self.assertEqual(
            self.client.post(
                "/api/action/wake", json={}, headers={"sec-fetch-site": "cross-site"}
            ).status_code,
            403,
        )
        self.engine.s.execute(
            "UPDATE agents SET active=1,status='running' WHERE id='root'"
        )
        self.engine.close()
        self.connect()
        with self.client:
            self.assertFalse(self.engine.running)
            self.assertEqual(self.state()["agents"][0]["status"], "paused")
            self.assertIn("interrupted", [e["kind"] for e in self.state()["events"]])
