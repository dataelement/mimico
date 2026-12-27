"""Run directly to test the installed SDK. All modules execute inside Docker."""

import os
import subprocess
import sys
from pathlib import Path


def _test():
    sys.path.insert(0, "/opt/mimico")
    from deepseek_harness import DeepSeekHarness

    from plugins.revisions.activate import open_harness

    source = Path("/work/mimico-plugin.mjs")
    log = Path("/work/proof")
    home = Path("/state")
    boots = []

    def factory(patches):
        boots.append(bool(patches))
        return DeepSeekHarness(
            cwd="/work",
            dsh_home=str(home),
            provider="deepseek-official",
            model="deepseek-v4-flash",
            profile="sdk-minimal",
            api_key="offline-placeholder",
            base_url="http://127.0.0.1:1",
            patches=patches,
            initialize_timeout_seconds=12,
            shutdown_timeout_seconds=2,
        )

    def publish(body):
        # Same write the agent can make using sdk-minimal's Bash tool.
        subprocess.run(
            ["bash", "-c", "cat > /work/mimico-plugin.mjs"],
            input=body.encode(),
            check=True,
        )

    good = """
import { appendFileSync } from 'node:fs';
export function apply(ctx) {
  appendFileSync('/work/proof', 'A');
}
"""
    bad = """
import { appendFileSync } from 'node:fs';
export function apply(ctx) {
  appendFileSync('/work/proof', 'X');
  throw new Error('Synthetic startup failure');
}
"""
    publish(good)
    with open_harness(factory):
        assert log.read_text() == "A"
        assert boots == [True]
    print("PASS startup of new workspace module", flush=True)

    publish(bad)
    with open_harness(factory, home=home):
        assert log.read_text() == "AXA"
        assert boots == [True, True, True]
        assert source.read_text() == bad
    print("PASS broken update restored earlier working code", flush=True)

    try:
        with open_harness(factory):
            assert log.read_text() == "AXAA"
            raise LookupError("caller error")
    except LookupError:
        pass
    else:
        raise AssertionError("caller failure was hidden")
    assert len(boots) == 4
    print("PASS same broken candidate skipped and caller not replayed", flush=True)

    publish(good.replace("'A'", "'B'"))
    with open_harness(factory):
        assert log.read_text() == "AXAAB"
    print("PASS corrected update applied", flush=True)

    source.unlink()
    with open_harness(factory):
        assert not boots[-1] and log.read_text() == "AXAAB"
    print("PASS removal restored base profile", flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"] and Path("/.dockerenv").exists():
        _test()
    else:
        directory = Path(__file__).resolve().parent
        subprocess.run(
            [
                "docker",
                "--host=unix:///var/run/docker.sock",
                "run",
                "--rm",
                "--pull=never",
                "--network=none",
                "--cap-drop=ALL",
                "--security-opt=no-new-privileges",
                "--read-only",
                "--pids-limit=96",
                "--memory=1g",
                "--cpus=1",
                "--user",
                f"{os.getuid()}:{os.getgid()}",
                "--tmpfs",
                "/tmp:rw,exec,nosuid,nodev,size=256m,mode=1777",
                "--tmpfs",
                "/work:rw,nosuid,nodev,size=16m,mode=1777",
                "--tmpfs",
                "/state:rw,nosuid,nodev,size=32m,mode=1777",
                "--mount",
                f"type=bind,src={directory},dst=/opt/mimico/plugins/revisions,readonly",
                "-e",
                "DSH_HOME=/state",
                "--entrypoint",
                "python",
                "mimico-harness:0.3.0rc2",
                "-I",
                "-B",
                "/opt/mimico/plugins/revisions/test_revisions.py",
                "--worker",
            ],
            check=True,
            timeout=170,
        )
