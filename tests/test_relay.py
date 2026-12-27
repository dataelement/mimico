import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from connector.worker import Worker, execute, transport
from mimico.relay import Relay


class RelayTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.key = "development-fixture-key-" * 2
        env = patch.dict(os.environ, MIMICO_RELAY_TOKEN=self.key, MIMICO_RELAY_KEYS="")
        env.start()
        self.addCleanup(env.stop)
        self.now = 10000
        self.relay = Relay(str(self.root / "data.db"), ttl=30, clock=lambda: self.now)
        app = FastAPI()
        app.include_router(self.relay.router)
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.headers = {
            "X-Mimico-Device": "laptop",
            "Authorization": "Bearer " + self.key,
        }
        self.claim = dict(lease="a" * 32, runtimes=["codex"])
        self.journal = self.root / "state.json"
        self.cwd = self.root / "workspace"
        self.cwd.mkdir()

    def post(self, action, data, device="laptop"):
        resp = self.client.post(
            "/api/relay/" + action,
            json=data,
            headers={**self.headers, "X-Mimico-Device": device},
        )
        resp.raise_for_status()
        return resp.json()

    def test_offline_no_reassignment_late_ack(self):
        job = self.relay.submit("codex", "plan", "brain")
        self.assertFalse(
            self.post("claim", dict(self.claim, runtimes=["claude"]))["job"]
        )
        self.assertEqual(job, self.post("claim", self.claim)["job"]["id"])
        self.assertEqual(job, self.post("claim", self.claim)["job"]["id"])
        self.now += 31
        snap = self.relay.snapshot()
        self.assertEqual("offline", snap["devices"][0]["status"])
        self.assertEqual("unknown", snap["jobs"][0]["status"])
        self.assertNotIn(self.key, str(snap))
        self.assertNotIn("lease", snap["jobs"][0])
        self.assertFalse(
            self.post("claim", dict(self.claim, lease="b" * 32), "other")["job"]
        )
        ticket = {"id": job, "lease": self.claim["lease"]}
        self.post("heartbeat", ticket)
        self.assertEqual(self.relay.get(job)["status"], "running")
        self.post("finish", dict(ticket, status="succeeded", result="ok"))
        self.post("finish", dict(ticket, status="failed", result="conflict"))
        self.assertEqual("ok", self.relay.get(job)["result"])

    def test_auth_and_ownership(self):
        resp = self.client.post(
            "/api/relay/claim", json=self.claim, headers={"X-Mimico-Device": "pc"}
        )
        self.assertEqual(401, resp.status_code)
        job = self.relay.submit("codex", "plan", "brain")
        self.post("claim", self.claim)
        resp = self.client.post(
            "/api/relay/heartbeat",
            json=dict(id=job, lease="0" * 32),
            headers=self.headers,
        )
        self.assertEqual(409, resp.status_code)
        with self.assertRaises(ValueError):
            transport("http://my-host.net", "pc", self.key)

    def test_concurrent_claim_only_once(self):
        self.relay.submit("codex", "please do this once", "brain")

        def pull(n):
            return self.post(
                "claim", dict(self.claim, lease=str(n) * 32), "pc" + str(n)
            )["job"]

        with ThreadPoolExecutor(max_workers=4) as pool:
            self.assertEqual(1, sum(bool(job) for job in pool.map(pull, range(4))))

    def test_cancel_does_not_pretend_offline_worker_has_stopped(self):
        job = self.relay.submit("codex", "a", "brain")
        self.assertEqual("cancelled", self.relay.cancel(job)["status"])
        job = self.relay.submit("codex", "b", "brain")
        self.post("claim", self.claim)
        self.now += 31
        self.assertEqual("unknown", self.relay.cancel(job)["status"])
        ticket = {"id": job, "lease": self.claim["lease"]}
        self.assertTrue(self.post("heartbeat", ticket)["cancel_requested"])
        self.post("finish", dict(ticket, status="cancelled", result="ok"))
        self.assertEqual("cancelled", self.relay.get(job)["status"])

    def test_crash_after_start_does_not_execute_again(self):
        job = self.relay.submit("codex", "test", "brain")
        worker = Worker(self.post, self.journal, self.cwd, ["codex"])
        with patch("connector.worker.execute", side_effect=KeyboardInterrupt) as cli:
            with self.assertRaises(KeyboardInterrupt):
                worker.tick()
            with self.assertRaisesRegex(ValueError, "Interrupted"):
                worker.tick()
            self.assertEqual("unknown", self.relay.get(job)["status"])
            worker.tick(("succeeded", "confirmed by operator"))
            self.assertEqual(1, cli.call_count)
        self.assertEqual("succeeded", self.relay.get(job)["status"])

    def test_cli_stdin_readonly_and_lost_ack(self):
        for runtime in ("codex", "claude"):
            task = "--help; touch unexpected"
            job = self.relay.submit(runtime, task, "a")
            stub = self.root / runtime
            stub.write_text(
                '#!/bin/sh\n[ -z "$MIMICO_RELAY_TOKEN" ] || exit 2\n'
                'echo ok >> count\necho "$@"\ncat\n'
            )
            stub.chmod(0o700)

            def lose_ack(action, data):
                resp = self.post(action, data)
                if action == "finish":
                    raise ConnectionError
                return resp

            with patch.dict(os.environ, PATH=str(self.root) + ":" + os.environ["PATH"]):
                worker = Worker(lose_ack, self.journal, self.cwd, [runtime])
                with self.assertRaises(ConnectionError):
                    worker.tick()
                Worker(self.post, self.journal, self.cwd, [runtime]).tick()
            self.assertEqual("ok\n", (self.cwd / "count").read_text())
            (self.cwd / "count").unlink()
            self.assertFalse((self.cwd / "unexpected").exists())
            result = self.relay.get(job)["result"]
            self.assertIn("read-only" if runtime == "codex" else "dontAsk", result)
            self.assertIn(task, result)
            self.assertFalse(self.journal.exists())

    def test_lost_claim_before_launch_recovers_same_lease(self):
        job = self.relay.submit("codex", "plan", "a")

        def drop(action, data):
            self.post(action, data)
            raise ConnectionError

        with self.assertRaises(ConnectionError):
            Worker(drop, self.journal, self.cwd, ["codex"]).tick()
        self.now += 45
        self.assertEqual("unknown", self.relay.get(job)["status"])
        with patch(
            "connector.worker.execute", return_value=("succeeded", "one")
        ) as cli:
            Worker(self.post, self.journal, self.cwd, ["codex"]).tick()
            self.assertEqual(1, cli.call_count)
        self.assertEqual("one", self.relay.get(job)["result"])

    def test_cancel_process(self):
        stub = self.root / "claude"
        stub.write_text("#!/bin/sh\nsleep 60")
        stub.chmod(0o700)
        with patch.dict(os.environ, PATH=str(self.root) + ":" + os.environ["PATH"]):
            state, _ = execute(
                {"task": "test", "runtime": "claude"},
                self.cwd,
                lambda: True,
                interval=0.02,
            )
        self.assertEqual("cancelled", state)


if __name__ == "__main__":
    unittest.main()
