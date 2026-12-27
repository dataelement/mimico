"""Real sandbox programs, with an in-memory instrument in place of a service."""

import json
import unittest
from tempfile import TemporaryDirectory
from textwrap import dedent
from types import SimpleNamespace
from unittest.mock import patch

from mimico import sandbox
from mimico.engine import Engine

PARAMETERS = {
    "type": "object",
    "properties": {"x": {"type": "integer", "minimum": 0}},
    "required": ["x"],
    "additionalProperties": False,
}


def relay(target, visit=None):
    """Forward stdin unchanged. An empty installation probe stays offline."""
    trace = f'tools.call("meter", {{"x": {visit}}})' if visit is not None else ""
    return f"""import json, sys
data = json.load(sys.stdin)
if not data:
    print('{{}}')
else:
    from mimico import tools
    {trace}
    try:
        result = tools.call({target!r}, data)
    except RuntimeError:
        result = {{"blocked": {target!r}}}
    print(json.dumps(result))
"""


@unittest.skipUnless(sandbox.available(), "requires Linux bwrap sandbox")
class ProgramTools(unittest.TestCase):
    def setUp(self):
        home = TemporaryDirectory()
        self.addCleanup(home.cleanup)
        with patch("os.getenv", side_effect=lambda key, default=None: default):
            self.engine = Engine(home.name, profile="native")
        self.addCleanup(self.engine.close)
        self.assets = self.engine.assets
        self.calls = []

        def meter(data):
            self.calls.append(data)
            return {"value": data["x"] + 1}

        self.assets.attach("meter", "Increment x", meter, parameters=PARAMETERS)
        self.running("root")

    def running(self, aid):
        self.engine.s.execute(
            "UPDATE agents SET status='running',active=1 WHERE id=?", aid
        )
        (self.engine.s.home / "agents" / aid).mkdir(parents=True, exist_ok=True)
        return aid

    def tool(self, aid, op, **args):
        context = SimpleNamespace(
            path=self.engine.s.home / "agents" / aid, sandbox=False
        )
        return self.engine.tool(aid, op, args, context)

    def shell(self, code, aid="root"):
        command = "python3 - <<'PY'\nfrom mimico import tools\nimport json\n"
        command += dedent(code) + "\nPY\n"
        result = self.tool(aid, "bash", command=command)
        self.assertEqual(result["code"], 0, result)
        return json.loads(result["stdout"])

    def publish(self, name, code, **options):
        return self.tool(
            "root",
            "install",
            name=name,
            title=name,
            description="Fixture",
            code=code,
            **options,
        )

    def test_native_bash_discovers_schema_and_uses_feedback_in_a_loop(self):
        result = self.shell("""
            value = 0
            for _ in range(3):
                value = tools.call("meter", {"x": value})["value"]
            alarm = tools.call("core.set_wakeup", {"seconds": 60, "reason": "follow up"})
            print(json.dumps([tools.list(), tools.describe("meter"), value, alarm]))
        """)
        names, spec, value, alarm = result
        self.assertIn("meter", names)
        self.assertIn("core.set_wakeup", names)
        self.assertEqual(spec["name"], "meter")
        self.assertEqual(spec["description"], "Increment x")
        self.assertEqual(spec["parameters"], PARAMETERS)
        self.assertEqual(value, 3)
        self.assertEqual(self.calls, [{"x": 0}, {"x": 1}, {"x": 2}])
        root = self.engine.s.agent("root")
        self.assertEqual(root["reason"], "follow up")
        self.assertEqual(root["due"], alarm["due"])

    def test_bash_and_installed_tools_compose_without_bypassing_typed_schema(self):
        self.assertEqual(self.publish("inner", relay("meter"))["probe"], {})
        self.publish("outer", relay("inner"))
        self.assertEqual(self.calls, [])
        result = self.shell("""
            assert "outer" in tools.list()
            for args in ({}, {"x": "1"}, {"x": -1}, {"x": 1, "extra": 0}):
                try:
                    tools.call("meter", args)
                except RuntimeError:
                    continue
                raise AssertionError("invalid arguments were accepted")
            print(json.dumps(tools.call("outer", {"x": 7})))
        """)
        self.assertEqual(result, {"value": 8})
        self.assertEqual(
            self.tool("root", "invoke", name="outer", payload={"x": "7"}),
            {"blocked": "meter"},
        )
        self.assertEqual(self.calls, [{"x": 7}])

    def test_shared_program_preserves_caller_and_rechecks_grants_mid_command(self):
        child = self.running(self.engine.spawn("Helper", "Read an instrument")["agent"])
        self.publish("reader", relay("meter"))
        self.assets.share("root", "reader", child)
        self.assertEqual(
            self.tool("root", "invoke", name="reader", payload={"x": 2}),
            {"value": 3},
        )

        def withdraw(_):
            return self.assets.share("root", "reader", child, grant=False)

        self.assets.attach("withdraw", "Withdraw the grant", withdraw, agents=[child])
        reply = self.shell(
            """
            names = tools.list()
            assert "reader" in names and "meter" not in names
            first = tools.call("reader", {"x": 3})
            tools.call("withdraw", {})
            for name in ("reader", "meter"):
                try:
                    tools.call(name, {"x": 4})
                except RuntimeError:
                    continue
                raise AssertionError(name + " remained callable")
            tools.call("core.set_wakeup", {"seconds": 60, "reason": "child only"})
            print(json.dumps(first))
        """,
            child,
        )
        self.assertEqual(reply, {"blocked": "meter"})
        self.assertEqual(self.calls, [{"x": 2}])
        self.assertEqual(self.engine.s.agent(child)["reason"], "child only")
        self.assertIsNone(self.engine.s.agent("root")["due"])

    def test_mutual_recursion_is_rejected_before_reentering_the_first_tool(self):
        self.publish("alpha", relay("beta", 1))
        self.publish("beta", relay("alpha", 2))
        result = self.tool("root", "invoke", name="alpha", payload={"start": True})
        self.assertEqual(result, {"blocked": "alpha"})
        self.assertEqual(self.calls, [{"x": 1}, {"x": 2}])

    def test_install_probe_and_console_board_have_no_agent_authority(self):
        self.publish("reader", relay("meter"))
        # Even while root is running, neither entry point is a root decision.
        code = """
import json, sys
data = json.load(sys.stdin)
effects = []
if data.get("try"):
    for name, payload in [
        ("meter", {"x": 11}),
        ("reader", {"x": 12}),
        ("core.set_wakeup", {"seconds": 60, "reason": "unexpected"}),
    ]:
        try:
            from mimico import tools
            tools.call(name, payload)
        except (ImportError, RuntimeError):
            continue
        effects.append(name)
print(json.dumps(effects))
"""
        request = {"try": True}
        board = self.publish(
            "report", code, kind="app", html="<p>Report</p>", probe=request
        )
        self.assertEqual(board["probe"], [])
        self.assertEqual(
            self.assets.invoke_version("report", board["version"], request), []
        )
        self.assertEqual(self.calls, [])
        self.assertIsNone(self.engine.s.agent("root")["due"])

    def test_revoking_a_middle_grant_stops_the_running_chain(self):
        child = self.running(self.engine.spawn("Writer", "Build a tool")["agent"])
        self.tool(
            child,
            "install",
            name="entry",
            title="Entry",
            description="Entry",
            code=relay("middle"),
        )
        self.publish(
            "middle",
            """
import json, sys
from mimico import tools
if json.load(sys.stdin):
    tools.call("withdraw", {})
    try:
        tools.call("act", {})
    except RuntimeError:
        print('{"blocked":true}')
    else:
        raise AssertionError("continued after revocation")
else:
    print('{}')
""",
        )
        self.assets.share("root", "middle", child)
        self.assets.attach(
            "withdraw",
            "Revoke",
            lambda _: self.assets.share("root", "middle", child, grant=False),
            agents=[child],
        )
        self.assets.attach("act", "Record", self.calls.append, agents=[child])
        self.assertEqual(
            self.tool("root", "invoke", name="entry", payload={"run": True}),
            {"blocked": True},
        )
        self.assertEqual(self.calls, [])

    def test_api_credentials_and_unknown_outcome_never_enter_the_program(self):
        import secrets

        import httpx

        token = secrets.token_hex(24)
        self.assets.external["remote"] = {
            "description": "Read",
            "url": "https://service.invalid/read",
            "token_env": "MIMICO_TEST_CREDENTIAL",
        }
        self.assets.bearer_tokens["remote"] = token

        def failed(data):
            self.calls.append(data)
            raise RuntimeError(token)

        self.assets.attach("uncertain", "One attempt only", failed)
        with patch.object(httpx, "Client") as api:
            post = api.return_value.__enter__.return_value.post
            post.return_value.text = "{}"
            post.return_value.json.side_effect = [{"reading": 37}, {"echo": token}]
            result = self.shell("""
                import os
                assert "MIMICO_TEST_CREDENTIAL" not in os.environ
                result = [tools.describe("remote"),tools.call("remote", {})]
                for op in ["remote","uncertain"]:
                    try:
                        tools.call(op, {})
                    except RuntimeError as exc:
                        result.append(str(exc))
                    else:
                        raise AssertionError("expected a private failure")
                print(json.dumps(result))
            """)
            self.assertEqual(post.call_count, 2)
            self.assertTrue(
                post.call_args.kwargs["headers"]["Authorization"] == "Bearer " + token
            )
            self.assertEqual(result[1], {"reading": 37})
            self.assertTrue("service.invalid" not in str(result))
            self.assertTrue(token not in str(result))
            self.assertTrue(token not in str(self.engine.s.all("SELECT * FROM events")))
            self.assertEqual(self.calls, [{}])

    def test_reject_spoofed_identity_limits_and_unconfirmed_calls(self):
        child = self.running(self.engine.spawn("Observer", "Look")["agent"])
        with patch("mimico.programs.MAX_REQUESTS", 4):
            program = self.engine.program(child, self.engine.s.home / "agents" / child)
        request = {"id": "9" * 24, "op": "call", "name": "meter", "args": {"x": 1}}
        self.assertFalse(program({**request, "agent": "root"})["ok"])
        self.assertFalse(program({**request, "name": "core.goal"})["ok"])
        self.assertTrue(program({"id": request["id"], "op": "list"})["ok"])
        self.assertFalse(program({**request, "args": {"data": "界" * 90000}})["ok"])
        self.assertIn("limit", program.within(1)(request)["error"])
        self.assertEqual(self.calls, [])

    def test_feedback_cutoff_and_large_result(self):
        def sample(data):
            self.calls.append(data)
            return "z" * (8 * 1024 * 1024)

        self.assets.attach("large", "One large result", sample)
        program = self.engine.program("root", self.engine.s.home / "agents/root")
        request = {"id": "1" * 24, "op": "call", "name": "large", "args": {}}
        self.assertIn("8 MiB", program(request)["error"])
        self.engine.send("root", "Please pause")
        self.assertFalse(program(request)["ok"])
        self.assertEqual(self.calls, [{}])
