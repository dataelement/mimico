"""Short-lived, offline jobs for a console running in Docker Compose."""

import contextlib
import math
import os
import resource
import signal
import subprocess
import sys
import time
import uuid

from . import sandbox

# Only import trusted image files before the syscall filter is active. In
# particular /work can contain arbitrary files, including Python startup hooks.
_ENTRY = (
    "import sys; sys.path.insert(0, '/opt/app'); "
    "from mimico.container_job import supervise; supervise()"
)
_STARTUP = 20


def launch(work, inputs, sdk, channel, stdin, timeout):
    """The caller already checked the directories, request and channel."""
    from . import container_runtime

    name = "mimico-job-" + uuid.uuid4().hex
    args = [
        *container_runtime.worker(name),
        "--init=false",
        "--log-driver=none",
        "--pids-limit=32",
        "--memory=512m",
        "--cpus=1",
        "--workdir=/work",
        "--mount",
        container_runtime.mount(work, "/work"),
    ]
    for i, path in enumerate(inputs):
        args += ["--mount", container_runtime.mount(path, f"/ro/{i}", readonly=True)]
    if sdk is not None:
        args += [
            "--mount",
            container_runtime.mount(sdk, "/opt/mimico-sdk", readonly=True),
        ]
    # Both containers use the same engine's monotonic clock. Bound startup
    # separately from execution, even when the console stops draining output.
    deadline = time.monotonic() + _STARTUP + timeout
    args += [
        "--entrypoint=/usr/local/bin/python3",
        container_runtime.image(),
        "-IS",
        "-c",
        _ENTRY,
        str(timeout),
        str(deadline),
        "1" if sdk is not None else "0",
    ]
    with subprocess.Popen(
        args,
        stdin=stdin,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        start_new_session=True,
    ) as proc:
        result = sandbox._capture(proc, deadline - time.monotonic(), channel)
    # --rm cleans up normal exits. If the host killed the CLI, also stop
    # the specific worker before releasing the workspace to another invocation.
    if result["code"] in (124, 125) and proc.returncode != result["code"]:
        with contextlib.suppress(OSError, subprocess.TimeoutExpired):
            subprocess.run(
                [*container_runtime.DOCKER, "rm", "-f", name],
                capture_output=True,
                check=False,
                timeout=5,
            )
    return result


def _execute(command, data, timeout, sdk):
    """Prepare isolated stdin and load the same allowlist as the Linux host."""
    fd = os.memfd_create("stdin")
    if os.write(fd, data) != len(data):
        raise OSError("short stdin write")
    os.lseek(fd, 0, os.SEEK_SET)
    os.dup2(fd, 0)
    os.close(fd)
    for key, limit in (
        (resource.RLIMIT_CORE, 0),
        (resource.RLIMIT_NOFILE, 96),
        (resource.RLIMIT_AS, 512 * 1024 * 1024),
        (resource.RLIMIT_CPU, math.ceil(timeout)),
        (resource.RLIMIT_FSIZE, sandbox._MAX_FILE),
    ):
        resource.setrlimit(key, (limit, limit))
    env = {
        "PATH": "/usr/local/bin:/usr/bin:/bin",
        "HOME": "/work",
        "TMPDIR": "/work",
        "LANG": "C.UTF-8",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    if sdk:
        env["PYTHONPATH"] = "/opt/mimico-sdk"
    sandbox._filter(None)
    os.execve("/bin/sh", ["sh", "-c", command], env)


def supervise():
    """Trusted PID 1. Its exit tears down every descendant in this PID namespace."""
    if os.getpid() != 1 or os.geteuid() == 0:
        sys.exit(125)
    timeout = float(sys.argv[1])
    remaining = float(sys.argv[2]) - time.monotonic()
    if not 0 < timeout <= 300 or remaining <= 0:
        sys.exit(124)
    signal.signal(signal.SIGTERM, lambda *_: os._exit(125))
    signal.signal(signal.SIGALRM, lambda *_: os._exit(124))
    signal.setitimer(signal.ITIMER_REAL, min(remaining, timeout + _STARTUP))
    packet = sys.stdin.buffer.read(sandbox._MAX_INPUT + 120002)
    command, sep, data = packet.partition(b"\0")
    if not sep or len(command) > 120000 or len(data) > sandbox._MAX_INPUT:
        sys.exit(125)
    # Keep a separate watchdog outside the command. A process-local alarm
    # on the shell alone could be cancelled by the program being timed.
    left = float(sys.argv[2]) - time.monotonic()
    if left <= 0:
        sys.exit(124)
    signal.setitimer(signal.ITIMER_REAL, min(left, timeout))
    child = os.fork()
    if not child:
        _execute(command, data, timeout, sys.argv[3] == "1")
        os._exit(125)
    while True:
        pid, status = os.wait()
        if pid == child:
            code = os.waitstatus_to_exitcode(status)
            os._exit(code if code >= 0 else 128 - code)
