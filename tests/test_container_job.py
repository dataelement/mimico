"""Short job checks. The live tests run inside an isolated Compose console."""

import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from mimico import sandbox


class JobDispatch(unittest.TestCase):
    def test_worker_arguments_never_include_command_or_payload(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.dict(
                os.environ,
                MIMICO_DATA_VOLUME="test_data",
                MIMICO_HOME=tmp,
                MIMICO_WORKER_IMAGE="test-console",
            ),
            patch("os.getuid", return_value=1000),
            patch("os.getgid", return_value=1000),
            patch("mimico.container_job.subprocess.Popen") as popen,
            patch.object(sandbox, "_capture", return_value={"code": 0}),
        ):
            work = Path(tmp) / "tmp" / "work"
            ro = Path(tmp) / "tmp" / "source"
            work.mkdir(parents=True)
            ro.mkdir()
            result = sandbox.run(work, "echo private", stdin="payload", readonly=(ro,))
            self.assertEqual(result["code"], 0)
            args = popen.call_args.args[0]
            self.assertIn("--network=none", args)
            self.assertIn("--read-only", args)
            self.assertIn("--log-driver=none", args)
            self.assertEqual(args[args.index("--user") + 1], "1000:1000")
            mounts = [args[i + 1] for i, arg in enumerate(args) if arg == "--mount"]
            self.assertEqual(len(mounts), 2)
            self.assertIn("volume-subpath=tmp/work", mounts[0])
            self.assertIn("volume-subpath=tmp/source", mounts[1])
            self.assertIn("readonly", mounts[1])
            self.assertNotIn("private", repr(args))
            self.assertNotIn("payload", repr(args))

    def test_input_is_framed_and_no_fallback_on_error(self):
        def launch(work, inputs, sdk, channel, stdin, timeout):
            self.assertEqual(os.read(stdin, 128), "echo 值\0测试\0".encode())
            raise OSError("worker unavailable")

        with (
            tempfile.TemporaryDirectory() as work,
            patch.dict(os.environ, MIMICO_DATA_VOLUME="test_data"),
            patch("mimico.container_job.launch", side_effect=launch) as job,
            patch("mimico.sandbox._command", side_effect=AssertionError),
        ):
            result = sandbox.run(Path(work), "echo 值", stdin="测试\0")
            self.assertEqual(result["code"], 125)
            self.assertIn("worker unavailable", result["stderr"])
            self.assertEqual(sandbox.run(Path(work), "echo\0arg")["code"], 125)
            (Path(work) / "bad-link").symlink_to("/tmp")
            self.assertEqual(sandbox.run(Path(work), ":")["code"], 125)
            job.assert_called_once()


@unittest.skipUnless(os.getenv("MIMICO_DATA_VOLUME"), "requires a Compose console")
class ComposeJob(unittest.TestCase):
    def test_offline_worker_and_sdk(self):
        def respond(req):
            self.assertEqual(req["op"], "list")
            return {"id": req["id"], "ok": True, "result": ["meter"]}

        with tempfile.TemporaryDirectory() as work, tempfile.TemporaryDirectory() as ro:
            (Path(ro) / "sample").write_text("fixture")
            result = sandbox.run(
                Path(work),
                """python3 -c '
import os, pathlib, resource, socket, sys
from mimico import tools
p = pathlib.Path
assert os.geteuid() != 0
assert not p("/var/run/docker.sock").exists()
assert not p("/data/mimico.sqlite").exists()
assert not p("/keys/master").exists()
assert not any(k.startswith("MIMICO_") for k in os.environ)
assert resource.getrlimit(resource.RLIMIT_FSIZE)[1] == 16 * 1024 * 1024
for action in [
    lambda: socket.socket(),
    lambda: socket.socket(socket.AF_UNIX),
    lambda: p("link").symlink_to("sample"),
    lambda: p("/ro/0/sample").write_text("unexpected"),
]:
    try:
        action()
    except OSError:
        continue
    raise AssertionError("missing sandbox restriction")
assert tools.list() == ["meter"]
p("saved").write_text(sys.stdin.read() + p("/ro/0/sample").read_text())
print("ok")
'""",
                stdin="样本",
                readonly=(Path(ro),),
                program=respond,
            )
            self.assertEqual(result["code"], 0, result)
            self.assertEqual(result["stdout"], "ok\n")
            self.assertEqual((Path(work) / "saved").read_text(), "样本fixture")
            self.assertEqual((Path(ro) / "sample").read_text(), "fixture")

    def test_timeout_stops_descendants(self):
        with tempfile.TemporaryDirectory() as work:
            result = sandbox.run(
                Path(work), "(sleep 0.6; touch late) & wait", timeout=0.2
            )
            self.assertEqual(result["code"], 124, result)
            time.sleep(0.7)
            self.assertFalse((Path(work) / "late").exists())


if __name__ == "__main__":
    unittest.main()
