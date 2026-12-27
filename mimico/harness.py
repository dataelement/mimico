"""DeepSeek sdk-minimal worker. The SDK and shell never receive the API key."""

from __future__ import annotations

import base64
import json
import os
import re
import shutil
import subprocess
import threading
import uuid
from pathlib import Path

import httpx

_IMAGE = "mimico-harness:0.3.0rc2"
_DOCKER = ["docker", "--host=unix:///var/run/docker.sock"]
_LIMIT = 2_000_000
_MAX_CALLS = 8


def available() -> bool:
    if not (
        os.getenv("MIMICO_HARNESS") == "1"
        and os.getenv("DEEPSEEK_API_KEY")
        and shutil.which("docker")
    ):
        return False
    try:
        return (
            subprocess.run(
                [*_DOCKER, "image", "inspect", _IMAGE],
                timeout=4,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            ).returncode
            == 0
        )
    except (OSError, subprocess.TimeoutExpired):
        return False


def _options(workspace: Path, name: str) -> list[str]:
    uid = f"{os.getuid()}:{os.getgid()}"
    if os.getenv("MIMICO_DSH_ROOTLESS_UID0") == "1":
        security = subprocess.check_output(
            [*_DOCKER, "info", "--format", "{{.SecurityOptions}}"], timeout=5, text=True
        )
        if "name=rootless" not in security:
            raise RuntimeError("UID mapping option requires rootless Docker")
        uid = "0"
    path = workspace.resolve()
    if (
        workspace.is_symlink()
        or path in {Path("/"), Path.home(), Path.cwd()}
        or any(char in str(path) for char in (",", '"', "\n", "\r"))
    ):
        raise ValueError("Harness requires a dedicated workspace")
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    return [
        *_DOCKER,
        "run",
        "--rm",
        "--pull=never",
        "-i",
        "--name",
        name,
        "--network=none",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges",
        "--user",
        uid,
        "--read-only",
        "--pids-limit=96",
        "--memory=1g",
        "--cpus=1",
        "--tmpfs",
        "/tmp:rw,exec,nosuid,nodev,size=256m,mode=1777",
        "--mount",
        f"type=bind,src={path},dst=/work,bind-recursive=disabled",
        *[
            arg
            for var in (
                "HTTP_PROXY",
                "HTTPS_PROXY",
                "ALL_PROXY",
                "FTP_PROXY",
                "NO_PROXY",
            )
            for key in (var, var.lower())
            for arg in ("-e", key + "=")
        ],
        _IMAGE,
    ]


def _forward(data: dict, model: str) -> dict:
    """Accept only chat input. No user-provided URL, headers or passthrough options."""
    if not isinstance(data, dict) or not isinstance(data.get("messages"), list):
        raise ValueError("Invalid model request")
    allowed = (
        "messages",
        "system",
        "tools",
        "tool_choice",
        "thinking",
        "output_config",
        "temperature",
        "stop_sequences",
        "stream",
    )
    payload = {k: data[k] for k in allowed if k in data}
    payload.update(model=model, max_tokens=4096)
    headers = {
        "x-api-key": os.environ["DEEPSEEK_API_KEY"],
        "anthropic-version": "2023-06-01",
    }
    with httpx.stream(
        "POST",
        "https://api.deepseek.com/anthropic/v1/messages",
        json=payload,
        headers=headers,
        timeout=90,
    ) as response:
        if response.is_error:
            # The SDK owns retry decisions. Never copy an upstream error body,
            # reason phrase, or arbitrary headers into the untrusted worker.
            error = {"status": response.status_code}
            delay = response.headers.get("retry-after", "").strip(" \t")
            if re.fullmatch(r"[0-9]{1,2}", delay) and int(delay) <= 60:
                error["retry_after"] = int(delay)
            return error
        response.raise_for_status()
        content = bytearray()
        for chunk in response.iter_bytes():
            content.extend(chunk)
            if len(content) > 4 * _LIMIT:
                raise RuntimeError("DeepSeek response too large")
    mime = "text/event-stream" if payload.get("stream") else "application/json"
    return {"type": mime, "body": base64.b64encode(content).decode()}


def _exchange(proc, packet: dict) -> str:
    model = packet["model"]
    for i in range(_MAX_CALLS + 1):
        proc.stdin.write(json.dumps(packet).encode() + b"\n")
        proc.stdin.flush()
        line = proc.stdout.readline(_LIMIT + 1)
        if not line or len(line) > _LIMIT:
            raise RuntimeError("DeepSeek worker stopped or exceeded the message limit")
        msg = json.loads(line)
        if isinstance(msg.get("response"), str):
            return msg["response"]
        if i == _MAX_CALLS:
            break
        packet = _forward(msg.get("request"), model)
        if "status" in packet and msg.get("http_errors") is not True:
            # Older runners always emit HTTP 200. Abort before writing to them.
            raise RuntimeError(
                f"DeepSeek HTTP {packet['status']}. Rebuild the Harness image "
                "for SDK error handling (docs/harness.md)."
            )
    raise RuntimeError("DeepSeek worker reached its model call limit")


def run_harness(task: str, workspace: Path, session_id: str) -> str:
    """Run one isolated activity. Only the dedicated workspace survives between calls."""
    if not available():
        raise RuntimeError("DeepSeek Harness unavailable. Check docs/harness.md")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", session_id):
        raise ValueError("Invalid session identifier")
    name = "mimico-dsh-" + uuid.uuid4().hex
    packet = {
        "task": task,
        "session": session_id,
        "model": os.getenv("MIMICO_DSH_MODEL", "deepseek-v4-flash"),
        "no_compact": os.getenv("MIMICO_DSH_NO_COMPACT") == "1",
    }
    args = _options(workspace, name)
    with subprocess.Popen(
        args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    ) as proc:
        timer = threading.Timer(300, proc.kill)
        timer.start()
        try:
            result = _exchange(proc, packet)
            if proc.wait(timeout=8):
                raise RuntimeError("DeepSeek worker shutdown failed")
            return result
        finally:
            timer.cancel()
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if proc.returncode:
                subprocess.run(
                    [*_DOCKER, "rm", "-f", name],
                    timeout=12,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
