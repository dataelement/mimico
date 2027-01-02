"""End-to-end Compose restart check. Only a new disposable project is touched."""

import json
import os
import secrets
import socket
import subprocess
import tempfile
import time
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, ProxyHandler, Request, build_opener

ROOT = Path(__file__).resolve().parents[1]
MOCK = r"""
import sys, json
from http.server import BaseHTTPRequestHandler, HTTPServer
key = sys.stdin.readline().strip()
second = sys.argv[1] == "2"

class Chat(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        req = json.loads(self.rfile.read(int(self.headers["content-length"])))
        history = json.dumps(req["messages"])
        assert self.path == "/v1/chat/completions"
        assert self.headers["Authorization"] == "Bearer " + key
        assert key not in history and req["model"] == "test-model"
        assert "remember-the-goal" in history
        if second:
            assert "first-reply" in history
        msg = {"role": "assistant"}
        if self.server.step == 0:
            command = (
                'test ! -e /var/run/docker.sock && test ! -e /data/mimico.sqlite '
                '&& test ! -e /data/accounts.sqlite && test ! -e /keys/master '
                '&& test -z "$MIMICO_VAULT_KEY_FILE" && '
            )
            if second:
                command += 'test -z "$HTTPS_PROXY" && test ! -e /run/mimico-web/proxy.sock && cat marker'
            else:
                command += (
                    'test -S /run/mimico-web/proxy.sock && test -n "$HTTPS_PROXY" && '
                    'python3 -c \'from urllib.request import urlopen; '
                    'urlopen("https://192.0.2.1/", timeout=5)\' 2>&1 | grep -q "403 Forbidden" && '
                    'echo workspace-ok > marker && cat marker'
                )
            msg.update(content=None, tool_calls=[{
                "id": "call_" + sys.argv[1], "type": "function",
                "function": {"name": "bash", "arguments": json.dumps({"command":command})}
            }])
        else:
            assert "workspace-ok" in str(req["messages"][-1])
            msg.update(content="second-reply" if second else "first-reply")
        reason = "stop" if self.server.step else "tool_calls"
        body = json.dumps({"choices":[{"finish_reason":reason,"message":msg}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)
        self.server.step += 1

server = HTTPServer(("127.0.0.1",19431), Chat)
server.step = 0
print("ready",flush=True)
while server.step < 2:
    server.handle_request()
"""


def check(folder):
    project = "mimico-test-" + secrets.token_hex(6)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {**os.environ, "MIMICO_PORT": str(port), "MIMICO_NETWORK": "public"}
    cmd = ["docker", "compose", "-p", project, "-f", "compose.yaml"]
    extra = Path(folder) / "local.json"
    base = "http://127.0.0.1:19431/v1"
    override = {"services": {"console": {"environment": {"OPENAI_BASE_URL": base}}}}
    if os.getenv("MIMICO_TEST_PROXY_CA"):
        override["secrets"] = {"proxy_ca": {"file": os.environ["MIMICO_TEST_PROXY_CA"]}}
        override["services"]["console"]["build"] = {"secrets": ["proxy_ca"]}
    extra.write_text(json.dumps(override))
    cmd += ["-f", str(extra)]
    key = secrets.token_hex(18)
    password = secrets.token_hex(18)
    opener = build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()))

    def api(route, *, post=False, **body):
        req = Request(
            f"http://127.0.0.1:{port}/api/{route}",
            data=json.dumps(body).encode() if body or post else None,
            headers={"X-Mimico": "console", "Content-Type": "application/json"},
        )
        with opener.open(req, timeout=15) as reply:
            data = reply.read()
            assert key.encode() not in data and password.encode() not in data
            return json.loads(data)

    def signed_out():
        try:
            api("state")
        except HTTPError as error:
            with error:
                assert error.code == 401
        else:
            raise AssertionError("Console state was available without signing in")

    def compose(*args, **kwargs):
        return subprocess.run(cmd + list(args), check=True, cwd=ROOT, env=env, **kwargs)

    execute = ["exec", "-T", "-u", "1000:1000", "-w", "/opt/app", "console"]
    up = ["up", "-d", "--wait", "--wait-timeout", "120"]
    try:
        compose(*up, "--build")
        signed_out()
        assert api("auth/session")["setup_required"]
        code = compose(
            *execute,
            "python",
            "-m",
            "mimico.accounts",
            "setup",
            stdout=subprocess.PIPE,
            text=True,
        ).stdout.strip()
        session = api(
            "auth/setup", code=code, username="owner", password=password, remember=True
        )
        assert session["user"]["role"] == "admin"
        state = api("state")
        assert state["sandbox"] and state["profile"] == "mimico" and not state["goals"]
        assert api("connections")["persistent"]
        # The other worker type must stay isolated even in public mode.
        compose(
            *execute,
            "python",
            "-B",
            "-",
            "ComposeJob",
            input=(ROOT / "tests/test_container_job.py").read_bytes(),
        )
        api("connections", provider="model", base=base, model="test-model", key=key)
        api("connections", provider="brave", key=key)
        compose(
            *execute,
            "python",
            "-I",
            "-c",
            "import sys,pathlib; f=pathlib.Path('/data/connections.enc'); "
            "assert f.is_file() and sys.stdin.buffer.read() not in f.read_bytes(); "
            "assert not pathlib.Path('/keys/master').stat().st_mode & 0o077",
            input=key.encode(),
        )
        for i in (1, 2):
            if i == 2:
                env["MIMICO_NETWORK"] = "offline"
                compose(*up, "--no-build", "--force-recreate")
                assert api("auth/session")["user"]["username"] == "owner"
                assert api("state")["goals"][0]["title"] == "remember-the-goal"
                current = api("connections")
                assert current["connected"] and current["search"]["provider"] == "brave"
            with subprocess.Popen(
                cmd + execute + ["python", "-I", "-c", MOCK, str(i)],
                env=env,
                cwd=ROOT,
                text=True,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
            ) as server:
                try:
                    server.stdin.write(key + "\n")
                    server.stdin.close()
                    assert server.stdout.readline().strip() == "ready"
                    if i == 1:
                        api("action/goal", text="remember-the-goal")
                    else:
                        api("action/feedback", text="check-the-workspace")
                    end = time.monotonic() + 140
                    while time.monotonic() < end:
                        row = api("state")["agents"][0]
                        if row["status"] in ("error", "paused", "idle"):
                            break
                        time.sleep(0.5)
                    assert row["result"] == (
                        "first-reply" if i == 1 else "second-reply"
                    ), (row["status"], row["result"][:160])
                    assert server.wait(timeout=15) == 0
                finally:
                    if server.poll() is None:
                        server.terminate()
        api("connections", provider="model", clear=True)
        api("connections", provider="off")
        compose("stop")
        compose(*up, "--no-build")
        api("auth/logout", post=True)
        signed_out()
        api("auth/login", username="owner", password=password, remember=False)
        current = api("connections")
        assert not current["connected"] and not current["search"]["enabled"]
        assert api("state")["goals"][0]["title"] == "remember-the-goal"
        print(
            "PASS: sign-in, session restore, public/offline, encrypted restore, "
            "DSH history, files, goal, credentials removed."
        )
    finally:
        # The generated project uses its own named volumes, never the user's.
        compose("down", "--volumes", "--rmi", "local")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        check(folder)
