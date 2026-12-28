"""Run sibling workers using subdirectories of a Compose data volume.

The Docker daemon resolves bind paths on its own host. A path in the console
container is not a host path, so never translate it to a bind mount.
"""

import os
import re
from pathlib import Path

DOCKER = ["docker", "--host=unix:///var/run/docker.sock"]
LEGACY_IMAGE = "mimico-harness:0.3.0rc2"


def enabled():
    return bool(os.getenv("MIMICO_DATA_VOLUME"))


def image():
    if not enabled():
        return LEGACY_IMAGE
    ref = os.environ.get("MIMICO_WORKER_IMAGE", "")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_.-]*(?::[a-zA-Z0-9_.-]+)?", ref):
        raise ValueError("Compose worker image missing or invalid")
    return ref


def volume():
    name = os.environ.get("MIMICO_DATA_VOLUME", "")
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.-]+", name):
        raise ValueError("Invalid Docker data volume")
    return name


def mount(path: Path, destination: str, readonly: bool = False):
    """Only dedicated workspaces can be exposed. Never mount the volume root."""
    root = Path(os.environ.get("MIMICO_HOME", ""))
    path = path.absolute()
    subpath = path.relative_to(root).as_posix()
    if (
        not root.is_absolute()
        or path.resolve(strict=True) != path
        or not path.is_dir()
        or not re.fullmatch(
            r"agents/[a-z0-9_-]+/(?:files|sdk)|(?:assets|workers)/[a-z0-9_-]+"
            r"|tmp/[a-zA-Z0-9_-]+(?:/(?:agents/[a-z0-9_-]+/(?:files|sdk)|assets/[a-z0-9_-]+))?",
            subpath,
        )
        or not re.fullmatch(
            r"/(?:work|state|opt/mimico-sdk|ro/[0-9]+|run/mimico-web)", destination
        )
        or (
            destination == "/run/mimico-web"
            and (
                not readonly or not re.fullmatch(r"tmp/mimico-web-[a-z0-9_-]+", subpath)
            )
        )
    ):
        raise ValueError("Expected an isolated workspace under MIMICO_HOME")
    return (
        f"type=volume,src={volume()},dst={destination},volume-nocopy,"
        f"volume-subpath={subpath}" + (",readonly" if readonly else "")
    )


def worker(name, *, uid=None):
    if uid is None:
        uid = f"{os.getuid()}:{os.getgid()}"
    args = [
        *DOCKER,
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
    ]
    if enabled():
        if uid.split(":")[0] == "0":
            raise ValueError("Compose workers require an unprivileged user")
        args += ["--label", "io.mimico.data-volume=" + volume()]
    for key in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "FTP_PROXY", "NO_PROXY"):
        args += ["-e", key + "=", "-e", key.lower() + "="]
    return args
