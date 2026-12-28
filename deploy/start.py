"""Bootstrap only the trusted console. No worker receives either host mount."""

import fcntl
import os
import stat
import sys
import tempfile
from pathlib import Path

DATA = Path("/data")
KEY = Path("/keys/master")
SOCKET = Path("/var/run/docker.sock")
UID = 1000


def create_key():
    fd = os.open(KEY.parent, os.O_DIRECTORY | os.O_RDONLY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        if os.path.lexists(KEY):
            return
        if os.path.lexists(DATA / "connections.enc"):
            raise RuntimeError(
                "Restore the original keys volume before restarting Mimico"
            )
        with tempfile.NamedTemporaryFile(dir=KEY.parent, delete=False) as f:
            try:
                f.write(os.urandom(32))
                f.flush()
                os.fsync(f.fileno())
                os.replace(f.name, KEY)
                os.fsync(fd)
            finally:
                Path(f.name).unlink(missing_ok=True)
    finally:
        os.close(fd)


def main():
    os.umask(0o077)
    sock = SOCKET.stat()
    if not stat.S_ISSOCK(sock.st_mode):
        raise RuntimeError("Expected a mounted Docker socket")
    for directory in (DATA, KEY.parent):
        if directory.stat().st_uid != UID:
            os.chown(directory, UID, UID)
    os.setgroups([sock.st_gid])
    os.setgid(UID)
    os.setuid(UID)
    for directory in (DATA, KEY.parent):
        directory.chmod(0o700)
    if not os.access(SOCKET, os.R_OK | os.W_OK):
        raise RuntimeError("Cannot connect to the Docker socket. See docs/docker.md")
    tmp = DATA / "tmp"
    tmp.mkdir(mode=0o700, exist_ok=True)
    if tmp.is_symlink():
        raise RuntimeError("Invalid temporary directory")
    create_key()
    os.chdir("/opt/app")
    os.execv(
        sys.executable,
        [
            sys.executable,
            "-m",
            "mimico",
            "--bind",
            "0.0.0.0",
            "--extension",
            "integrations.welcome",
            "--extension",
            "integrations.search",
            "--extension",
            "integrations.connections",
            *sys.argv[1:],
        ],
    )


if __name__ == "__main__":
    main()
