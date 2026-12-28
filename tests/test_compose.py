"""Host-only tests for the deployment and the DSH recovery boundary."""

import json
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from deploy import start
from mimico import container_runtime, dsh
from mimico.engine import Engine


class Compose(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.data = self.root / "data"
        self.data.mkdir()
        environment = patch.dict(
            os.environ,
            MIMICO_HOME=str(self.data),
            MIMICO_DATA_VOLUME="check_data",
            MIMICO_WORKER_IMAGE="check-console",
            MIMICO_DSH_ROOTLESS_UID0="",
        )
        environment.start()
        self.addCleanup(environment.stop)

    def test_bootstrap_does_not_replace_the_key(self):
        key = self.root / "keys" / "master"
        key.parent.mkdir()
        with patch.object(start, "KEY", key), patch.object(start, "DATA", self.data):
            start.create_key()
            value = key.read_bytes()
            self.assertEqual(len(value), 32)
            self.assertEqual(key.stat().st_mode & 0o777, 0o600)
            (self.data / "connections.enc").write_bytes(b"existing")
            start.create_key()
            self.assertEqual(key.read_bytes(), value)
            key.unlink()
            with self.assertRaisesRegex(RuntimeError, "original keys volume"):
                start.create_key()
            self.assertFalse(key.exists())

    def test_dsh_worker_only_gets_its_own_session_and_files(self):
        with patch("os.getuid", return_value=1000):
            args = dsh.options(self.data / "agents" / "root", "worker")
        mounts = [args[i + 1] for i, arg in enumerate(args) if arg == "--mount"]
        self.assertEqual(
            mounts,
            [
                "type=volume,src=check_data,dst=/work,volume-nocopy,volume-subpath=agents/root/files",
                "type=volume,src=check_data,dst=/state,volume-nocopy,volume-subpath=agents/root/sdk",
            ],
        )
        self.assertIn("check-console", args)
        self.assertIn("--network=none", args)
        self.assertIn("--log-driver=none", args)
        self.assertNotIn("MIMICO_VAULT_KEY_FILE", repr(args))

    def test_invalid_subpaths_fail_closed(self):
        outside = self.root / "keys"
        outside.mkdir()
        target = self.data / "assets" / "sample"
        target.mkdir(parents=True)
        link = target.with_name("link")
        link.symlink_to(target)
        for path in (
            outside,
            self.data,
            self.data / "assets",
            link,
            target / ".." / "sample",
        ):
            with self.subTest(path=path), self.assertRaises(ValueError):
                container_runtime.mount(path, "/work")
        with (
            patch.dict(os.environ, MIMICO_DATA_VOLUME="some-volume,readonly"),
            self.assertRaises(ValueError),
        ):
            container_runtime.mount(target, "/state")

    def test_web_mount_is_session_scoped_and_read_only(self):
        web = self.data / "tmp/mimico-web-123"
        web.mkdir(parents=True)
        with patch("os.getuid", return_value=1000):
            args = dsh.options(self.data / "agents/root", "worker", web)
        self.assertIn("--network=none", args)
        self.assertIn(
            "type=volume,src=check_data,dst=/run/mimico-web,volume-nocopy,"
            "volume-subpath=tmp/mimico-web-123,readonly",
            args,
        )
        with self.assertRaises(ValueError):
            container_runtime.mount(web, "/run/mimico-web")
        with self.assertRaises(ValueError):
            container_runtime.mount(
                self.data / "agents/root/sdk", "/run/mimico-web", True
            )

    def test_typo_does_not_grant_web_access(self):
        with (
            patch.dict(os.environ, MIMICO_NETWORK="ofline"),
            self.assertRaisesRegex(ValueError, "MIMICO_NETWORK"),
        ):
            Engine(self.data, profile="mimico")

    def test_missing_worker_blocks_startup(self):
        with (
            patch("mimico.engine.sandbox.available", return_value=False),
            self.assertRaisesRegex(RuntimeError, "Docker worker probe failed"),
        ):
            Engine(self.data, profile="auto")


class Shutdown(unittest.TestCase):
    @patch("mimico.engine.sandbox.available", return_value=True)
    def test_stopping_a_dsh_worker_keeps_its_recovery_checkpoint(self, _):
        def stopping(engine, agent, events):
            engine.s.execute(
                "UPDATE agents SET checkpoint=? WHERE id='root'",
                json.dumps({"session": "root", "pending_model": pending}),
            )
            engine.exiting = True
            if broken_pipe:
                raise BrokenPipeError

        for pending in (False, True):
            for broken_pipe in (False, True):
                with (
                    self.subTest(pending=pending, broken_pipe=broken_pipe),
                    TemporaryDirectory() as home,
                    patch("mimico.engine.dsh.run", side_effect=stopping),
                ):
                    first = Engine(home, profile="auto")
                    try:
                        first.goal(title="Keep working")
                        first.cycle("root")
                    finally:
                        first.close()
                    second = Engine(home, profile="auto")
                    try:
                        agent = second.s.agent("root")
                        self.assertEqual(
                            agent["status"], "queued" if pending else "paused"
                        )
                        self.assertFalse(agent["active"])
                    finally:
                        second.close()
