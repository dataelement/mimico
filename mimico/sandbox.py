"""Run a short, offline shell command with exactly one writable directory.

The host selects all mounts. Commands, including their descendants, only see
the isolated filesystem. A missing security mechanism never enables a native
fallback. See docs/sandbox.md for deployment requirements.
"""

from __future__ import annotations

import contextlib
import ctypes as c
import errno
import math
import os
import selectors
import signal
import stat
import subprocess
import tempfile
import time
from collections.abc import Callable
from pathlib import Path

from . import container_runtime
from .pipes import Channel, ProtocolError

_MAX_OUTPUT = 256 * 1024
_MAX_INPUT = 8 * 1024 * 1024
_MAX_FILE = 16 * 1024 * 1024

# bwrap can orphan an intermediate child while constructing the PID namespace.
# A container PID 1 may not reap orphans. Give each invocation a dedicated
# subreaper so we neither leak zombies nor reap a different worker's children.
# This trusted helper runs in isolated Python, with no application imports.
_REAPER = """
import ctypes, os, signal, sys, time
prctl = ctypes.CDLL(None).prctl
if prctl(36, 1, 0, 0, 0) or prctl(1, signal.SIGKILL, 0, 0, 0):
    sys.exit("sandbox subreaper unavailable")
if os.getppid() != int(sys.argv[1]):
    sys.exit("sandbox parent changed")
deadline = float(sys.argv[2])
child = os.fork()
if not child:
    # Keep an independent kernel timer on bwrap's outer monitor. ITIMER_REAL
    # survives exec but is not inherited by the programs it forks. With
    # --die-with-parent the namespace is torn down when the monitor exits,
    # even if the application's pipe reader has been descheduled.
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        os._exit(124)
    signal.signal(signal.SIGALRM, signal.SIG_DFL)
    signal.pthread_sigmask(signal.SIG_UNBLOCK, {signal.SIGALRM})
    signal.setitimer(signal.ITIMER_REAL, remaining)
    os.execv(sys.argv[3], sys.argv[3:])

def stop(*_):
    if child:
        try:
            os.kill(child, signal.SIGKILL)
        except ProcessLookupError:
            pass

signal.signal(signal.SIGTERM, stop)
code = 125
while True:
    try:
        pid, status = os.wait()
    except ChildProcessError:
        break
    if pid == child:
        child = None
        code = os.waitstatus_to_exitcode(status)
        if code == -signal.SIGALRM:
            code = 124
sys.exit(code if code >= 0 else 128 - code)
"""

# A positive syscall list for a shell and the system Python interpreter. In
# particular there is no socket, io_uring, mount, bpf, ptrace, open_by_handle,
# link, symlink, mknod, userfaultfd, unshare, setns or kernel keyring API.
_SYSCALLS = """
    read write readv writev pread64 pwrite64 preadv pwritev preadv2 pwritev2
    close close_range lseek ftruncate truncate fallocate sync_file_range
    fsync fdatasync fstat lstat stat statx newfstatat statfs fstatfs
    open openat openat2 creat access faccessat faccessat2
    fcntl flock dup dup2 dup3 pipe pipe2 poll ppoll select pselect6
    getxattr fgetxattr lgetxattr listxattr flistxattr llistxattr
    epoll_create epoll_create1 epoll_ctl epoll_wait epoll_pwait
    eventfd eventfd2 sendfile copy_file_range getdents getdents64
    readlink readlinkat getcwd chdir fchdir rename renameat renameat2
    mkdir mkdirat rmdir unlink unlinkat chmod fchmod fchmodat umask
    utime utimes utimensat futimesat
    mmap mprotect munmap mremap madvise mincore msync brk
    fork vfork execve execveat exit exit_group wait4 waitid
    getpid getppid gettid getpgid getpgrp getsid setpgid
    getuid geteuid getgid getegid getgroups getresuid getresgid
    time clock_gettime gettimeofday clock_getres clock_nanosleep nanosleep
    getitimer setitimer alarm times getrusage prlimit64 getrlimit
    rt_sigaction rt_sigreturn rt_sigprocmask rt_sigpending rt_sigsuspend
    rt_sigtimedwait sigaltstack restart_syscall kill tgkill
    uname getrandom sysinfo futex rseq set_tid_address set_robust_list
    arch_prctl sched_getaffinity sched_yield getcpu
""".split()


def _memfd(stack, label):
    fd = os.memfd_create(label)
    stack.callback(os.close, fd)
    return fd


def _filter(fd: int | None) -> None:
    """Export a filter for bwrap or apply it in a disposable worker child."""
    lib = c.CDLL("libseccomp.so.2")
    lib.seccomp_init.restype = c.c_void_p
    lib.seccomp_init.argtypes = (c.c_uint32,)
    lib.seccomp_release.argtypes = (c.c_void_p,)
    lib.seccomp_syscall_resolve_name.argtypes = (c.c_char_p,)
    lib.seccomp_export_bpf.argtypes = (c.c_void_p, c.c_int)
    lib.seccomp_load.argtypes = (c.c_void_p,)

    class Comparison(c.Structure):
        _fields_ = [
            ("arg", c.c_uint),
            ("op", c.c_int),
            ("a", c.c_uint64),
            ("b", c.c_uint64),
        ]

    lib.seccomp_rule_add_array.argtypes = (
        c.c_void_p,
        c.c_uint32,
        c.c_int,
        c.c_uint,
        c.POINTER(Comparison),
    )
    allow = 0x7FFF0000  # SCMP_ACT_ALLOW
    deny = 0x00050000  # SCMP_ACT_ERRNO
    ctx = lib.seccomp_init(deny | errno.EPERM)
    if not ctx:
        raise RuntimeError("libseccomp init failed")

    def rule(name, action=allow, comparison=None):
        number = lib.seccomp_syscall_resolve_name(name.encode())
        if number < 0:
            return  # syscall unavailable on this ABI, still denied by default
        tests = c.byref(comparison) if comparison is not None else None
        if lib.seccomp_rule_add_array(
            ctx, action, number, int(tests is not None), tests
        ):
            raise RuntimeError(f"seccomp rule failed: {name}")

    try:
        for syscall in _SYSCALLS:
            rule(syscall)
        # No terminals/devices. CPython expects ENOTTY from isatty() when
        # opening a regular script file; still deny every ioctl request.
        rule("ioctl", deny | errno.ENOTTY)
        # libc can fall back to clone. Reject namespace, ptrace and parent flags.
        rule("clone3", deny | errno.ENOSYS)
        rule("clone", allow, Comparison(0, 7, 0x7E02A000, 0))  # SCMP_CMP_MASKED_EQ
        if fd is None:
            if lib.seccomp_load(ctx):
                raise RuntimeError("seccomp load failed")
        else:
            if lib.seccomp_export_bpf(ctx, fd):
                raise RuntimeError("seccomp export failed")
            os.lseek(fd, 0, os.SEEK_SET)
    finally:
        lib.seccomp_release(ctx)


def _directory(stack, path: Path) -> int:
    """Pin every mount source by descriptor, refusing links in any component."""
    path = Path(path).absolute()
    if not path.name or ".." in path.parts:
        raise ValueError("invalid mount path")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open("/", flags)
    try:
        for part in path.parts[1:]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
    except BaseException:
        os.close(fd)
        raise
    stack.callback(os.close, fd)
    return fd


def _validate_tree(fd: int) -> None:
    """Do not expose pre-existing hard links, symlinks or special files."""

    def fail(exc):
        raise exc

    for _, dirs, files, parent in os.fwalk(".", dir_fd=fd, onerror=fail):
        for name in dirs + files:
            st = os.stat(name, dir_fd=parent, follow_symlinks=False)
            if stat.S_ISDIR(st.st_mode):
                continue
            if not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
                raise ValueError("mount contains a link or special file")


def _command(work_fd, ro_fds, filter_fd, timeout, command, sdk_fd=None):
    args = [
        "/usr/bin/bwrap",
        "--unshare-all",
        "--unshare-user",
        "--disable-userns",
        "--die-with-parent",
        "--new-session",
        "--cap-drop",
        "ALL",
        "--clearenv",
        "--hostname",
        "mimico",
        "--ro-bind",
        "/usr/bin",
        "/usr/bin",
        "--ro-bind",
        "/usr/lib",
        "/usr/lib",
        "--symlink",
        "usr/bin",
        "/bin",
        "--symlink",
        "usr/lib",
        "/lib",
        "--dev-bind",
        "/dev/null",
        "/dev/null",
        "--bind-fd",
        str(work_fd),
        "/work",
        "--symlink",
        "/work",
        "/tmp",
        "--setenv",
        "PATH",
        "/usr/bin:/bin",
        "--setenv",
        "HOME",
        "/work",
        "--setenv",
        "TMPDIR",
        "/work",
        "--setenv",
        "LANG",
        "C.UTF-8",
        "--setenv",
        "PYTHONDONTWRITEBYTECODE",
        "1",
        "--chdir",
        "/work",
    ]
    if Path("/usr/lib64").is_dir():
        args.extend(
            [
                "--ro-bind",
                "/usr/lib64",
                "/usr/lib64",
                "--symlink",
                "usr/lib64",
                "/lib64",
            ]
        )
    for index, fd in enumerate(ro_fds):
        args.extend(["--ro-bind-fd", str(fd), f"/ro/{index}"])
    if sdk_fd is not None:
        args.extend(["--ro-bind-fd", str(sdk_fd), "/opt/mimico-sdk"])
        args.extend(["--setenv", "PYTHONPATH", "/opt/mimico-sdk"])
    # Apply process-count limits in the new user namespace, after bwrap starts.
    return args + [
        "--remount-ro",
        "/",
        "--seccomp",
        str(filter_fd),
        "--",
        "/usr/bin/prlimit",
        "--core=0",
        "--nofile=96",
        "--nproc=32",
        "--as=536870912",
        f"--cpu={math.ceil(timeout)}",
        f"--fsize={_MAX_FILE}",
        "--",
        "/bin/sh",
        "-c",
        command,
    ]


def _capture(proc, timeout, channel=None):
    """Drain both pipes concurrently with one shared byte and wall-time budget."""
    deadline = time.monotonic() + timeout
    stdout, stderr = bytearray(), bytearray()
    with selectors.DefaultSelector() as ready:
        ready.register(proc.stdout, selectors.EVENT_READ, stdout)
        ready.register(proc.stderr, selectors.EVENT_READ, stderr)
        try:
            if channel:
                channel.register(ready)
            while ready.get_map():
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError
                # Host FIFO handles stay open across requests. A client may
                # close both output streams before making its first request.
                if channel and len(ready.get_map()) == 1:
                    if proc.poll() is not None:
                        break
                    remaining = min(remaining, 0.05)
                for key, _ in ready.select(remaining):
                    if channel and key.data is channel:
                        if proc.poll() is None:
                            channel.service(ready, key.fd, deadline)
                        continue
                    block = os.read(key.fd, 16384)
                    if not block:
                        ready.unregister(key.fd)
                        continue
                    if len(stdout) + len(stderr) + len(block) > _MAX_OUTPUT:
                        raise OverflowError
                    key.data.extend(block)
            code = proc.wait(max(0, deadline - time.monotonic()))
            if channel and not code:
                channel.finish()
        except (TimeoutError, subprocess.TimeoutExpired):
            code = 124
            stderr.extend(b"\ncommand timed out")
        except OverflowError:
            code = 125
            stderr.extend(b"\noutput limit exceeded")
        except ProtocolError as exc:
            code = 125
            stderr.extend(f"\n{exc}".encode())
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=1)
                except subprocess.TimeoutExpired:
                    with contextlib.suppress(ProcessLookupError):
                        os.killpg(proc.pid, signal.SIGKILL)
                    proc.wait()
    return {
        "code": code,
        "stdout": stdout.decode(errors="replace"),
        "stderr": stderr.decode(errors="replace"),
    }


def run(
    workspace: Path,
    command: str,
    *,
    stdin: str = "",
    readonly: tuple[Path, ...] = (),
    timeout: float = 10,
    program: Callable[[dict], dict] | None = None,
) -> dict:
    """Execute under /work with extra inputs at /ro/0, … and an optional SDK.

    The synchronous program callback must validate its inputs and bound its
    own work. The independent command watchdog cannot interrupt host Python.
    """
    try:
        if not 0 < timeout <= 300 or len(command.encode()) > 120000 or "\0" in command:
            raise ValueError("invalid timeout or command length")
        data = stdin.encode()
        if len(data) > _MAX_INPUT or len(readonly) > 16:
            raise ValueError("sandbox input too large")
        work = Path(workspace).absolute()
        inputs = tuple(Path(p).absolute() for p in readonly)
        if any(p.is_relative_to(work) for p in inputs):
            raise ValueError("read-only directory overlaps writable workspace")
        with contextlib.ExitStack() as stack:
            work_fd = _directory(stack, work)
            ro_fds = [_directory(stack, p) for p in inputs]
            for fd in [work_fd, *ro_fds]:
                _validate_tree(fd)
            container = container_runtime.enabled()
            channel = sdk = sdk_fd = None
            if program is not None:
                temp = tempfile.TemporaryDirectory(
                    prefix="mimico-sdk-", dir=None if container else "/tmp"
                )
                sdk = Path(stack.enter_context(temp))
                if any(sdk.is_relative_to(p) for p in (work, *inputs)):
                    raise ValueError("SDK overlaps a command mount")
                sdk_fd = _directory(stack, sdk)
                channel = Channel(stack, sdk_fd, program)
            inp = _memfd(stack, "stdin")
            if container:
                # Keep the command out of Docker's arguments and metadata.
                data = command.encode() + b"\0" + data
            if os.write(inp, data) != len(data):
                raise OSError("short stdin write")
            os.lseek(inp, 0, os.SEEK_SET)
            if container:
                from .container_job import launch

                return launch(work, inputs, sdk, channel, inp, timeout)
            bpf = _memfd(stack, "filter")
            _filter(bpf)
            pass_fds = (work_fd, *ro_fds, bpf)
            if sdk_fd is not None:
                pass_fds += (sdk_fd,)
            args = _command(work_fd, ro_fds, bpf, timeout, command, sdk_fd)
            deadline = time.monotonic() + timeout
            helper = [
                "/usr/bin/python3",
                "-I",
                "-S",
                "-c",
                _REAPER,
                str(os.getpid()),
                str(deadline),
            ]
            with subprocess.Popen(
                helper + args,
                stdin=inp,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                start_new_session=True,
                env={"PATH": "/usr/bin:/bin"},
                cwd="/",
                pass_fds=pass_fds,
            ) as proc:
                remaining = deadline - time.monotonic()
                if channel:
                    return _capture(proc, remaining, channel)
                return _capture(proc, remaining)
    except (OSError, RuntimeError, ValueError, TypeError, AttributeError) as exc:
        return {"code": 125, "stdout": "", "stderr": f"sandbox unavailable: {exc}"}


def available() -> bool:
    """Check the actual isolation stack, including namespace creation."""
    with tempfile.TemporaryDirectory() as work:
        result = run(Path(work), "/usr/bin/python3 -I -c 'print(42)'", timeout=3)
    return result["code"] == 0 and result["stdout"] == "42\n"
