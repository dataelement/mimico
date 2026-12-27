"""Outbound-only worker for an operator-provisioned Codex/Claude CLI host.

Run on Linux or macOS with Python 3.11+. Never accept commands, environment
variables or workspace paths from the server. Only prompts travel to the CLI.
"""

import argparse
import fcntl
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from urllib import error, parse, request


class NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def transport(url, device, token):
    parts = parse.urlsplit(url)
    if (
        not parts.hostname
        or parts.username
        or parts.query
        or parts.fragment
        or (
            parts.scheme != "https"
            and not (
                parts.scheme == "http"
                and parts.hostname in ("localhost", "127.0.0.1", "::1")
            )
        )
    ):
        raise ValueError("Use an HTTPS endpoint or HTTP loopback address")
    http = request.build_opener(NoRedirect())

    def post(action, data):
        req = request.Request(
            url.rstrip("/") + "/api/relay/" + action,
            data=json.dumps(data).encode(),
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + token,
                "X-Mimico-Device": device,
            },
        )
        with http.open(req, timeout=8) as response:
            return json.load(response)

    return post


def command(runtime, edits):
    if runtime == "codex":
        return [
            "codex",
            "exec",
            "--skip-git-repo-check",
            "--sandbox",
            "workspace-write" if edits else "read-only",
            "--color",
            "never",
            "-",
        ]
    if runtime == "claude":
        return [
            "claude",
            "-p",
            "--output-format",
            "text",
            "--permission-mode",
            "acceptEdits" if edits else "dontAsk",
            "--tools",
            "Read,Glob,Grep,Edit,Write" if edits else "Read,Glob,Grep",
        ]
    raise ValueError("Unknown runtime")


def _stop(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    proc.wait()


def execute(job, workspace, beat, edits=False, timeout=1800, interval=10):
    allowed = {
        "HOME",
        "USER",
        "LOGNAME",
        "PATH",
        "SHELL",
        "LANG",
        "LC_ALL",
        "TERM",
        "TMPDIR",
        "XDG_CONFIG_HOME",
        "XDG_CACHE_HOME",
        "XDG_DATA_HOME",
        "HTTP_PROXY",
        "HTTPS_PROXY",
        "NO_PROXY",
        "SSL_CERT_FILE",
    }
    if job["runtime"] == "codex":
        allowed.update({"CODEX_HOME", "OPENAI_API_KEY", "CODEX_API_KEY"})
    else:
        allowed.update(
            {"CLAUDE_CONFIG_DIR", "ANTHROPIC_API_KEY", "CLAUDE_CODE_OAUTH_TOKEN"}
        )
    env = {k: v for k, v in os.environ.items() if k in allowed}
    with tempfile.TemporaryFile() as prompt, tempfile.TemporaryFile() as output:
        prompt.write(job["task"].encode())
        prompt.seek(0)
        try:
            proc = subprocess.Popen(
                command(job["runtime"], edits),
                env=env,
                stdin=prompt,
                stdout=output,
                stderr=subprocess.DEVNULL,
                cwd=workspace,
                start_new_session=True,
            )
        except OSError:
            return "failed", "Cannot start CLI. Check installation and workspace."
        deadline = time.monotonic() + timeout
        try:
            while proc.poll() is None:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    _stop(proc)
                    return "failed", "CLI timeout. Inspect workspace before retrying."
                try:
                    proc.wait(timeout=min(remaining, interval))
                except subprocess.TimeoutExpired:
                    try:
                        cancelled = beat()
                    except (OSError, ValueError):
                        # Keep the single execution and journal its final result,
                        # even during a transport outage. No second process starts.
                        continue
                    if cancelled and proc.poll() is None:
                        _stop(proc)
                        return "cancelled", "CLI stopped. Earlier edits may remain."
        finally:
            if proc.poll() is None:
                _stop(proc)
        output.seek(0)
        result = output.read(192000).decode(errors="replace").strip()
        if len(result) > 64000:
            result = result[:63990] + "…"
        if proc.returncode:
            return (
                "failed",
                f"CLI exit {proc.returncode}. Inspect worker before retrying.",
            )
        return "succeeded", result


class Worker:
    def __init__(
        self, post, journal, workspace, runtimes, *, edits=False, timeout=1800
    ):
        self.post, self.journal = post, Path(journal)
        self.workspace, self.runtimes = Path(workspace), runtimes
        self.edits, self.timeout = edits, timeout

    def save(self, record):
        with tempfile.NamedTemporaryFile(
            mode="w", dir=self.journal.parent, delete=False
        ) as f:
            json.dump(record, f)
            f.flush()
            os.fsync(f.fileno())
        os.replace(f.name, self.journal)
        directory = os.open(self.journal.parent, os.O_RDONLY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)

    def tick(self, resolution=None):
        if self.journal.exists():
            state = json.loads(self.journal.read_text())
        else:
            state = {"lease": uuid.uuid4().hex}
        if resolution and ("id" not in state or "status" in state):
            raise ValueError("No interrupted job in this journal")
        if "id" not in state:
            self.save(state)
            data = self.post("claim", dict(state, runtimes=self.runtimes))
            if data.get("blocked_by"):
                raise ValueError(
                    "Unconfirmed job on this device: " + data["blocked_by"]
                )
            job = data.get("job")
            if not job:
                self.journal.unlink()
                return False
            if job["runtime"] not in self.runtimes:
                raise ValueError("Unsupported runtime returned by relay")
            state["id"] = job["id"]

            def cancelled():
                receipt = self.post("heartbeat", state)
                return receipt["cancel_requested"] or receipt["status"] != "running"

            if job["cancel_requested"] or cancelled():
                status, result = "cancelled", "Cancelled before launch"
            else:
                # With an ID saved, recovery will reconcile and never re-launch.
                self.save(state)
                status, result = execute(
                    job, self.workspace, cancelled, self.edits, self.timeout
                )
            state.update(status=status, result=result)
            self.save(state)
        elif "status" not in state:
            if not resolution:
                self.post("lost", state)
                raise ValueError(
                    "Interrupted job "
                    + state["id"]
                    + ". Verify effects, then use --resolve and --result-file."
                )
            state.update(status=resolution[0], result=resolution[1])
            self.save(state)
        receipt = self.post("finish", state)
        if receipt["status"] != state["status"]:
            raise ValueError(
                "Conflicting completion recorded. Inspect job " + state["id"]
            )
        self.journal.unlink()
        return True


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--url", required=True)
    p.add_argument("--device", required=True)
    p.add_argument("--workspace", type=Path, required=True)
    p.add_argument(
        "--runtime", choices=["codex", "claude"], action="append", required=True
    )
    p.add_argument("--state-dir", type=Path, default=Path.home() / ".mimico-worker")
    p.add_argument("--once", action="store_true")
    p.add_argument("--allow-edits", action="store_true")
    p.add_argument("--timeout", type=int, default=1800)
    p.add_argument("--resolve", choices=["succeeded", "failed", "cancelled"])
    p.add_argument("--result-file", type=Path)
    args = p.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,79}", args.device):
        p.error("Use an alphanumeric device ID")
    token = os.environ.get("MIMICO_RELAY_TOKEN")
    if not token:
        p.error("Set MIMICO_RELAY_TOKEN in the worker environment")
    if not args.workspace.is_dir() or args.timeout < 1:
        p.error("Use an existing workspace and positive timeout")
    if bool(args.resolve) != bool(args.result_file):
        p.error("--resolve and --result-file must be used together")
    folder = (args.state_dir / args.device).resolve()
    if folder.is_relative_to(args.workspace.resolve()):
        p.error("Keep journal outside the agent workspace")
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (folder / "worker.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            p.error("Another worker is already using this device ID")
        worker = Worker(
            transport(args.url, args.device, token),
            folder / "journal.json",
            args.workspace,
            args.runtime,
            edits=args.allow_edits,
            timeout=args.timeout,
        )
        resolution = (
            (args.resolve, args.result_file.read_text()[:64000])
            if args.resolve
            else None
        )
        while True:
            try:
                active = worker.tick(resolution)
            except error.HTTPError as err:
                if err.code < 500:
                    sys.exit(
                        f"Relay rejected request (HTTP {err.code}). Check configuration."
                    )
                active = False
            except OSError as err:
                if not isinstance(err, (error.URLError, TimeoutError, ConnectionError)):
                    raise
                print("Relay unavailable. Journal retained.", file=sys.stderr)
                active = False
            except ValueError as err:
                sys.exit(str(err))
            else:
                if args.once or resolution:
                    return
                if not active:
                    time.sleep(5)
                continue
            if args.once or resolution:
                sys.exit("No acknowledgement. Reconnect to reconcile.")
            time.sleep(5)


if __name__ == "__main__":
    main()
