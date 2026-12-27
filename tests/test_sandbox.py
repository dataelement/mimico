import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from mimico import sandbox


class WorkspaceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.work = self.root / "work"
        self.work.mkdir()
        self.ro = self.root / "input"
        self.ro.mkdir()
        (self.ro / "data").write_text("fixed")

    def test_no_native_fallback(self):
        with patch.object(sandbox, "_filter", side_effect=OSError("unsupported")):
            result = sandbox.run(self.work, "echo forbidden > leaked")
        self.assertEqual(result["code"], 125)
        self.assertFalse((self.work / "leaked").exists())

    def test_refuse_links(self):
        link = self.root / "link"
        link.symlink_to(self.work)
        self.assertEqual(sandbox.run(link, ":")["code"], 125)
        (self.work / "outside").symlink_to(self.ro / "data")
        self.assertEqual(sandbox.run(self.work, ":")["code"], 125)
        (self.work / "outside").unlink()
        os.link(self.ro / "data", self.work / "inside")
        self.assertEqual(sandbox.run(self.work, ":")["code"], 125)


@unittest.skipUnless(
    sandbox.available(), "requires bwrap, Linux user namespaces and libseccomp"
)
class RuntimeTest(unittest.TestCase):
    setUp = WorkspaceTest.setUp

    def test_python_readonly_and_state(self):
        cmd = """python3 -c 'import sys,json,pathlib
p = pathlib.Path
v = json.loads(sys.stdin.read())["key"]
p("result").write_text(v + p("/ro/0/data").read_text())'
"""
        result = sandbox.run(
            self.work, cmd, readonly=(self.ro,), stdin='{"key":"成功"}'
        )
        self.assertEqual(result["code"], 0, result)
        result = sandbox.run(self.work, "cat result | tr a-z A-Z")
        self.assertEqual(result["stdout"], "成功FIXED", result)
        self.assertEqual(result["code"], 0)

    def test_isolation(self):
        with patch.dict(os.environ, {"MIMICO_SECRET_TEST": "not-for-shell"}):
            result = sandbox.run(
                self.work,
                """
set -e
test ! -d /proc
test ! -f /etc/passwd
test ! -e /workspace
test -z "$MIMICO_SECRET_TEST"
python3 - <<'CODE'
import os, socket, pathlib, resource
for f in [
    lambda: socket.socket(),
    lambda: socket.socket(socket.AF_UNIX),
    lambda: pathlib.Path("/ro/0/data").write_text("overwrite"),
    lambda: pathlib.Path("/usr/lib/sandbox-probe").write_text("overwrite"),
    lambda: pathlib.Path("/sandbox-probe").write_text("overwrite"),
    lambda: os.symlink("/etc/passwd","link"),
    lambda: os.link("test","link"),
    lambda: os.mkfifo("pipe"),
]:
    pathlib.Path("test").touch()
    try:
        f()
    except OSError: continue
    raise AssertionError(f)
assert resource.getrlimit(resource.RLIMIT_FSIZE)[1] == 16 * 1024 * 1024
assert resource.getrlimit(resource.RLIMIT_NPROC)[1] == 32
assert resource.getrlimit(resource.RLIMIT_AS)[1] == 512 * 1024 * 1024
CODE
""",
                readonly=(self.ro,),
            )
        self.assertEqual(result["code"], 0, result)
        self.assertEqual((self.ro / "data").read_text(), "fixed")

    def test_wall_timeout_stops_children(self):
        result = sandbox.run(self.work, "(sleep 0.4; touch after) & wait", timeout=0.2)
        self.assertEqual(result["code"], 124, result)
        time.sleep(0.5)
        self.assertFalse((self.work / "after").exists())

    def test_watchdog_does_not_depend_on_parent_pipe_polling(self):
        capture = sandbox._capture

        def stalled(proc, timeout):
            time.sleep(1.1)
            return capture(proc, timeout)

        with patch.object(sandbox, "_capture", side_effect=stalled):
            result = sandbox.run(
                self.work, "(sleep 0.8; touch late) & wait", timeout=0.4
            )
        self.assertEqual(result["code"], 124, result)
        self.assertFalse((self.work / "late").exists())

    def test_output_limit_and_exit_status(self):
        result = sandbox.run(self.work, "yes 0123456789")
        self.assertEqual(result["code"], 125, result["stderr"])
        self.assertLessEqual(len(result["stdout"]), sandbox._MAX_OUTPUT)
        result = sandbox.run(self.work, "echo oops >&2; exit 42")
        self.assertEqual(result, {"code": 42, "stdout": "", "stderr": "oops\n"})
