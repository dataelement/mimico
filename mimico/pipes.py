"""One private, half-duplex SDK channel per sandbox invocation."""

import json
import os
import selectors
import stat
import time
from pathlib import Path

_SDK = Path(__file__).resolve().parent.parent / "sdk" / "mimico.py"
_REQUEST = 256 * 1024
_RESPONSE = 8 * 1024 * 1024


class ProtocolError(Exception):
    """Only fixed, public messages may cross the sandbox boundary."""


def _unique(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError
    return obj


def _encode(obj):
    return json.dumps(
        obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode()


def _decode(frame):
    try:
        obj = json.loads(frame.decode("utf-8"), object_pairs_hook=_unique)
        if not isinstance(obj, dict):
            raise TypeError
        # Also reject escaped lone surrogates and overflowing floats.
        _encode(obj)
        return obj
    except (TypeError, ValueError, RecursionError) as exc:
        raise ProtocolError("invalid SDK request") from exc


class Channel:
    """Keep both FIFO ends open, even between serialized client connections.

    Only the directory fd is passed to bwrap, as a read-only bind. Never use
    a path from a request, or a file supplied by the writable workspace.
    """

    def __init__(self, stack, directory, program):
        flags = os.O_RDONLY | os.O_NOFOLLOW
        package = os.open(_SDK.parent, flags | os.O_DIRECTORY)
        try:
            source = os.open(_SDK.name, flags | os.O_NONBLOCK, dir_fd=package)
        finally:
            os.close(package)
        with os.fdopen(source, "rb") as src:
            info = os.fstat(source)
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("invalid SDK source")
            flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW
            target = os.open("mimico.py", flags, 0o400, dir_fd=directory)
            with os.fdopen(target, "wb") as dst:
                dst.write(src.read())

        def fifo(name):
            os.mkfifo(name, 0o600, dir_fd=directory)
            flags = os.O_RDWR | os.O_NONBLOCK | os.O_NOFOLLOW
            fd = os.open(name, flags, dir_fd=directory)
            stack.callback(os.close, fd)
            if not stat.S_ISFIFO(os.fstat(fd).st_mode):
                raise ValueError("invalid SDK pipe")
            return fd

        self.request = fifo("request")
        self.response = fifo("response")
        self.program = program
        self.frame = bytearray()
        self.pending = memoryview(b"")

    def register(self, ready):
        ready.register(self.request, selectors.EVENT_READ, self)

    def service(self, ready, fd, deadline):
        """Do at most one nonblocking I/O operation per selector event."""
        if time.monotonic() >= deadline:
            raise TimeoutError
        try:
            if fd == self.response:
                self.pending = self.pending[os.write(fd, self.pending) :]
                if not self.pending:
                    ready.unregister(fd)
                    self.register(ready)
                return
            self.frame.extend(os.read(fd, 65536))
        except BlockingIOError:
            return
        end = self.frame.find(b"\n")
        if len(self.frame) > _REQUEST or (end < 0 and len(self.frame) == _REQUEST):
            raise ProtocolError("SDK request limit exceeded")
        if end < 0:
            return
        if end != len(self.frame) - 1 or b"\r" in self.frame:
            raise ProtocolError("invalid SDK frame")
        request = _decode(self.frame)
        self.frame.clear()
        if time.monotonic() >= deadline:
            raise TimeoutError
        try:
            result = self.program(request)
            if not isinstance(result, dict):
                raise TypeError
            data = _encode(result) + b"\n"
        except Exception:  # noqa: BLE001 - host exceptions may include secrets
            raise ProtocolError("SDK callback failed") from None
        if time.monotonic() >= deadline:
            raise TimeoutError
        if len(data) > _RESPONSE:
            raise ProtocolError("SDK response limit exceeded")
        self.pending = memoryview(data)
        ready.unregister(fd)
        ready.register(self.response, selectors.EVENT_WRITE, self)

    def finish(self):
        if self.frame or self.pending:
            raise ProtocolError("incomplete SDK exchange")
        try:
            if os.read(self.request, 1):
                raise ProtocolError("unhandled SDK request")
        except BlockingIOError:
            pass
