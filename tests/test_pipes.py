import os
import shlex
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from mimico import pipes, sandbox


class ProtocolTest(unittest.TestCase):
    def test_invalid_frames(self):
        for raw in (
            b"[]",
            b"null",
            b"{",
            b'{"k":"\xff"}',
            b'{"k":"\\ud800"}',
            b'{"a":{"x":1,"x":2}}',
            b'{"k":NaN}',
            b'{"k":1e9999}',
        ):
            with self.subTest(raw=raw), self.assertRaises(pipes.ProtocolError):
                pipes._decode(raw)

    def test_workspace_pipes_still_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp)
            os.mkfifo(work / "request")
            result = sandbox.run(work, ":", program=dict)
            self.assertEqual(result["code"], 125)
            self.assertIn("special file", result["stderr"])

    def test_invalid_sdk_never_falls_back(self):
        with tempfile.TemporaryDirectory() as temp:
            work = Path(temp) / "work"
            work.mkdir()
            link = Path(temp) / "sdk"
            link.symlink_to(pipes._SDK)
            alias = Path(temp) / "alias"
            alias.symlink_to(pipes._SDK.parent)
            for source in (link, alias / "mimico.py"):
                with patch.object(pipes, "_SDK", source):
                    result = sandbox.run(work, "touch ran", program=dict)
                self.assertEqual(result["code"], 125)
                self.assertFalse((work / "ran").exists())


@unittest.skipUnless(sandbox.available(), "requires a working Linux sandbox")
class PipeTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)

    def execute(self, code, callback, **kwargs):
        cmd = "python3 -c " + shlex.quote(code)
        return sandbox.run(self.work, cmd, program=callback, **kwargs)

    def test_sdk_and_stdio_are_independent(self):
        calls = []

        def callback(req):
            calls.append((threading.get_ident(), req["op"]))
            return {"ok": True, "id": req["id"], "result": req.get("args", ["echo"])}

        result = self.execute(
            """
import mimico, os, socket, sys
from pathlib import Path
p = Path("/opt/mimico-sdk")
assert Path(mimico.__file__) == p / "mimico.py"
assert os.environ["PYTHONPATH"] == str(p)
assert sorted(os.listdir(p)) == ["mimico.py", "request", "response"]
assert all((p / name).is_fifo() for name in ["request", "response"])
for fn in (socket.socket, lambda: (p / "new").touch(),
           lambda: (p / "mimico.py").write_text("tamper")):
    try:
        fn()
    except OSError:
        continue
    raise AssertionError("isolation lost")
print(sys.stdin.read(), file=sys.stderr)
print('{"op":"call"}')
assert mimico.tools.list() == ["echo"]
value = {"data": "汉" * 80000}
assert mimico.tools.call("echo", value) == value
print("finished")
""",
            callback,
            stdin="unrelated",
        )
        self.assertEqual(
            result,
            {
                "code": 0,
                "stdout": '{"op":"call"}\nfinished\n',
                "stderr": "unrelated\n",
            },
        )
        self.assertEqual(
            calls, [(threading.get_ident(), op) for op in ("list", "call")]
        )
        self.assertEqual(list(self.work.iterdir()), [])
        result = sandbox.run(
            self.work, 'test ! -e /opt/mimico-sdk && test -z "$PYTHONPATH"'
        )
        self.assertEqual(result["code"], 0, result)

    def test_serialized_children(self):
        seen = []

        def callback(req):
            seen.append(req["id"])
            return {"id": req["id"], "ok": True, "result": req["args"]}

        child = (
            'import mimico,sys; v={"n":sys.argv[1],"s":"a"*75000}; '
            'assert mimico.tools.call("echo",v) == v'
        )
        cmd = "python3 -c " + shlex.quote(child)
        result = sandbox.run(
            self.work, f"{cmd} 1 & pid=$!; {cmd} 2 && wait $pid", program=callback
        )
        self.assertEqual(result["code"], 0, result)
        self.assertEqual(len(set(seen)), 2)

    def test_exact_limits_and_closed_output(self):
        result = self.execute(
            """
import os, json
os.close(1)
os.close(2)
with open("/opt/mimico-sdk/request", "wb") as f:
    f.write(b'{"x":"' + b'x'*(256*1024-9) + b'"}\\n')
with open("/opt/mimico-sdk/response", "rb") as f:
    assert len(json.loads(f.readline())["y"]) == 8*1024*1024-9
""",
            lambda request: {"y": "a" * (8 * 1024 * 1024 - 9)},
        )
        self.assertEqual(result["code"], 0, result)

    def test_invalid_requests_do_not_dispatch(self):
        callback = Mock()
        for data in (r"b'[]\n'", r"b'{}\n{}\n'", "b'x' * (256 * 1024)"):
            result = self.execute(
                f'open("/opt/mimico-sdk/request","wb").write({data})\n'
                'open("/opt/mimico-sdk/response","rb").readline()',
                callback,
                timeout=3,
            )
            self.assertEqual(result["code"], 125, result)
        callback.assert_not_called()

    def test_truncated_request_on_success_is_rejected(self):
        callback = Mock()
        result = sandbox.run(
            self.work, "printf '{}' > /opt/mimico-sdk/request", program=callback
        )
        self.assertEqual(result["code"], 125, result)
        callback.assert_not_called()

    def test_bad_callback_results_are_private(self):
        for callback in (
            Mock(side_effect=ValueError("private")),
            lambda _: None,
            lambda _: {"s": "a" * (8 * 1024 * 1024)},
        ):
            result = self.execute("import mimico; mimico.tools.list()", callback)
            self.assertEqual(result["code"], 125, result)
            self.assertNotIn("private", result["stderr"])

    def test_partial_request_and_blocked_writer_respect_deadline(self):
        for data, expected in ((b"{", 0), (b"{}\n", 1)):
            callback = Mock(return_value={"s": "a" * 1000000})
            result = self.execute(
                f'open("/opt/mimico-sdk/request","wb").write({data!r})\n'
                "import time; time.sleep(5)",
                callback,
                timeout=0.7,
            )
            self.assertEqual(result["code"], 124, result)
            self.assertEqual(callback.call_count, expected)

    def test_callback_cannot_disable_watchdog(self):
        def stall(_):
            time.sleep(1.1)
            return {}

        result = sandbox.run(
            self.work,
            "(sleep 0.8; touch late) & printf '{}\\n' > /opt/mimico-sdk/request; wait",
            program=stall,
            timeout=0.5,
        )
        self.assertEqual(result["code"], 124, result)
        self.assertFalse((self.work / "late").exists())
