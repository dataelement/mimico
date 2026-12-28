"""Optional in-container startup for a single editable Cordis module."""

import hashlib
import json
import os
import socket
import stat
import sys
from contextlib import contextmanager
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory

_SOURCE = Path("/work/mimico-plugin.mjs")
_LIMIT = 256 * 1024
_NET = Path("/sys/class/net")
_DOCKER = Path("/.dockerenv")

# Some Docker Desktop kernels create fallback devices in every network
# namespace, including --network=none. Types are from linux/if_arp.h.
_TUNNELS = {
    "tunl0": 768,
    "ip_vti0": 768,
    "ip6tnl0": 769,
    "ip6_vti0": 769,
    "sit0": 776,
    "gre0": 778,
    "ip6gre0": 823,
    "gretap0": 1,
    "ip6gretap0": 1,
    "erspan0": 1,
    "ip6erspan0": 1,
}
_IFF_UP = 0x1
_IFF_LOOPBACK = 0x8


class NetworkIsolationError(RuntimeError):
    """The worker could not verify its network namespace before loading code."""


def _networkless():
    try:
        if not _DOCKER.exists():
            return False
        names = {name for _, name in socket.if_nameindex()}
        if "lo" not in names or names - {"lo"} - _TUNNELS.keys():
            return False
        for name in names:
            link = _NET / name
            kind = int((link / "type").read_text())
            flags = int((link / "flags").read_text(), 0)
            if flags < 0:
                return False
            if name == "lo":
                if kind != 772 or not flags & _IFF_LOOPBACK:
                    return False
            elif (
                kind != _TUNNELS[name]
                or flags & _IFF_UP
                or (link / "operstate").read_text().strip() != "down"
            ):
                return False
        return True
    except (OSError, ValueError):
        return False


def _read(path):
    # Never follow links or block on a FIFO left in the workspace.
    with open(
        path, "rb", opener=lambda p, f: os.open(p, f | os.O_NOFOLLOW | os.O_NONBLOCK)
    ) as src:
        if not stat.S_ISREG(os.fstat(src.fileno()).st_mode):
            raise ValueError("Not a regular file")
        data = src.read(_LIMIT + 1)
    if len(data) > _LIMIT:
        raise ValueError("Revision too large")
    return data


def _save(path, data):
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(data)
    os.replace(tmp.name, path)


def _options(home):
    try:
        candidate = _read(_SOURCE)
    except FileNotFoundError:
        return  # Removing the workspace module explicitly selects the base.
    except (OSError, ValueError):
        print("Skipping unreadable workspace plugin", file=sys.stderr)
        candidate = None

    valid = home / "mimico-last-good.mjs"
    rejected = home / "mimico-rejected.sha256"
    try:
        previous = _read(valid)
    except (OSError, ValueError):
        previous = None
    try:
        failed = _read(rejected)
    except (OSError, ValueError):
        failed = None
    if candidate is not None and candidate != previous:
        digest = hashlib.sha256(candidate).hexdigest().encode()
        if digest != failed:
            # An interrupted startup should not loop on the next launch.
            _save(rejected, digest)
            yield candidate, valid
    if previous is not None:
        yield previous, None


# A valid patch can still be skipped by the loader. Confirm that the selected
# module's apply() actually finished before recording a known-good revision.
_ENTRY = """
import { writeFileSync } from 'node:fs';
import { apply as install } from './revision.mjs';

export async function apply(ctx) {
  const cleanup = await install(ctx);
  writeFileSync(new URL('./ready', import.meta.url), 'ok', { flag: 'wx' });
  return cleanup;
}
"""


@contextmanager
def open_harness(factory, *, home=None):
    """Yield one initialized SDK. factory(extra_patches) constructs the SDK.

    Intended for the pinned, networkless Docker worker only. The caller owns
    all base settings and supplies any required trusted patches first.
    """
    if not _networkless():
        raise NetworkIsolationError(
            "Revision loading requires a networkless Docker worker"
        )
    home = Path(home or os.environ["DSH_HOME"]).resolve()
    home.mkdir(parents=True, exist_ok=True)

    for source, save_to in _options(home):
        with TemporaryDirectory(dir="/tmp") as tmp:
            stage = Path(tmp)
            (stage / "revision.mjs").write_bytes(source)
            (stage / "entry.mjs").write_text(_ENTRY)
            overlay = stage / "revision.patch.yml"
            overlay.write_text(
                json.dumps(
                    [{"insert": [{"id": "mimico-revision", "name": "./entry.mjs"}]}]
                )
            )
            sdk = factory((str(overlay),))
            try:
                sdk.start()
                if _read(stage / "ready") != b"ok":
                    raise RuntimeError("Plugin did not confirm startup")
            except Exception:
                sdk.close()
                print("Revision startup failed, falling back", file=sys.stderr)
                continue
            try:
                if save_to is not None:
                    _save(save_to, source)
                    (home / "mimico-rejected.sha256").unlink(missing_ok=True)
                yield sdk
            finally:
                sdk.close()
            return

    sdk = factory(())
    try:
        sdk.start()
        yield sdk
    finally:
        sdk.close()
