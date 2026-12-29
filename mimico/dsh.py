"""Console adapter for a DSH-owned session. No local model/tool decision loop."""

import copy
import json
import random
import subprocess
import tempfile
import threading
import time
import uuid
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import httpx

from . import chat_images, container_runtime, egress, harness, protocol
from .llm import DEFAULT_CONTEXT_WINDOW, DEFAULT_MAX_TOKENS, model_limits
from .programs import MAX_REQUESTS
from .receipts import tool_json
from .store import ROOT, dump


def options(base, name, web_dir=None):
    args = harness._options(base / "files", name)
    state = base / "sdk"
    state.mkdir(mode=0o700, exist_ok=True)
    if state.is_symlink():
        raise ValueError("Invalid DSH home")
    if container_runtime.enabled():
        # In Compose the profile, SDK and plugins are immutable image files.
        mounts = ["--mount", container_runtime.mount(state, "/state")]
    else:
        mounts = []
        for path, dest, mode in [
            (state, "/state", ""),
            (ROOT / "profiles/mimico", "/opt/mimico/profiles/mimico", ",readonly"),
            (ROOT / "plugins", "/opt/mimico/plugins", ",readonly"),
            (ROOT / "sdk", "/opt/mimico-sdk", ",readonly"),
        ]:
            mounts += [
                "--mount",
                f"type=bind,src={path},dst={dest},bind-recursive=disabled{mode}",
            ]
    if web_dir is not None:
        target = "/run/mimico-web"
        if container_runtime.enabled():
            source = container_runtime.mount(web_dir, target, readonly=True)
        else:
            if any(c in str(web_dir) for c in (",", '"', "\r", "\n")):
                raise ValueError("Invalid web socket directory")
            source = (
                f"type=bind,src={web_dir},dst={target},bind-recursive=disabled,readonly"
            )
        mounts += ["--mount", source]
    return [
        *args[:-1],
        *mounts,
        "-e",
        "PYTHONPATH=/opt/mimico-sdk",
        "--entrypoint",
        "python",
        args[-1],
        "-I",
        "-u",
        "/opt/mimico/profiles/mimico/session.py",
    ]


def schema(engine, aid):
    # DSH owns bash, history and its plugin composition. Only expose console
    # capabilities approved for this agent. The same list validates each call.
    items = protocol.schema(aid, True, engine.assets.catalog(aid))
    allowed = []
    for item in items:
        fn = item["function"]
        params = fn["parameters"]["properties"]
        if fn["name"] == "bash":
            continue
        if fn["name"] == "install":
            params["kind"]["enum"] = ["tool", "app"]
            fn["description"] = (
                "Publish a tool or app. code: Python 3, stdin JSON to stdout JSON. "
                "For apps provide inline html or html_file in /work. Inline JS can "
                "await window.mimico.call(object). For your own Cordis plugin write "
                "/work/mimico-plugin.mjs exporting apply(ctx). It loads next wake. "
                + protocol.SDK_HELP
            )
        elif fn["name"] == "source":
            fn["description"] = "Read the source of an installed tool or application."
        elif fn["name"] == "spawn":
            params.pop("template", None)
            params["runtime"]["enum"] = ["dsh", "codex", "claude"]
            fn["description"] = "Create a DSH agent or delegate to a connected device."
        allowed.append(item)
    return allowed


def _invoke(engine, aid, tools, context, tool):
    name, args = tool["name"], tool["args"]
    try:
        protocol.check(tools, name, args)
    except ValueError as exc:
        return {"result": dump({"error": str(exc)[:300]})}
    engine.s.log(aid, "call", name, args)
    try:
        result = engine.tool(aid, name, args, context)
        raw = dump(result)
    except (ValueError, KeyError, RuntimeError) as exc:
        raw = dump({"error": str(exc)[:350]})
    except Exception:
        # An external operation may already have succeeded. Never resubmit it.
        raw = dump(
            {"error": "Outcome unknown. Verify the external state before retrying."}
        )
    text = tool_json(context.path, raw)
    engine.s.log(aid, "tool", name, text)
    return {"result": text}


def _request(client, data, store, agent):
    """One attempt. Preserve error status so the DSH retry plugin decides."""
    try:
        messages = chat_images.model_messages(store, agent, data["messages"], client)
        message = client(messages, data.get("tools", []))
    except httpx.HTTPStatusError as exc:
        res = exc.response
        reply = {"status": res.status_code}
        if res.status_code in (400, 413, 422):
            # Give DSH an opportunity to compact a rejected prompt. Do not
            # forward provider messages, which can include private content.
            try:
                code = res.json()["error"]["code"]
            except (ValueError, KeyError, TypeError, RecursionError):
                code = None
            if code in (
                "context_length_exceeded",
                "context_window_exceeded",
                "prompt_too_long",
            ):
                reply["context_overflow"] = True
        delay = res.headers.get("retry-after", "").strip()
        if delay.isascii() and delay.isdigit() and len(delay) <= 2 and int(delay) <= 60:
            reply["retry_after"] = int(delay)
        return reply
    except httpx.TransportError:
        return {"status": 503}
    return {"message": message, "usage": getattr(client, "last_usage", None) or {}}


# Long outages leave the SDK's short retry loop. Reuse the console's durable
# alarm instead of keeping a worker or a second model retry loop alive.
_TRANSIENT = {408, 429, 500, 502, 503, 504}
_RETRY = "DSH · resume the interrupted model step"


def _defer(store, aid, checkpoint, status):
    delay = min(1800, max(60, checkpoint.get("delay", 0) * 2))
    due = time.time() + min(1800, delay * random.uniform(0.9, 1.1))
    with store.db(True) as db:
        # Keep an earlier wake-up the agent requested, and never undo a pause.
        changed = db.execute(
            """UPDATE agents SET checkpoint=?,active=0,
               status=CASE WHEN EXISTS (SELECT 1 FROM inbox WHERE agent=?)
                    THEN 'queued' ELSE 'sleeping' END,
               reason=CASE WHEN due IS NULL OR due > ? THEN ? ELSE reason END,
               due=min(coalesce(due,?),?) WHERE id=? AND status='running'""",
            (dump({"session": aid, "delay": delay}), aid, due, _RETRY, due, due, aid),
        )
        if changed.rowcount:
            store.log(aid, "retry", f"DSH · HTTP {status}", {"due": due}, db)


def _limits(model):
    limits = model_limits(
        getattr(model, "context_window", DEFAULT_CONTEXT_WINDOW),
        getattr(model, "max_tokens", DEFAULT_MAX_TOKENS),
    )
    window = limits["context_window"]
    # DSH's stock 65536-token headroom can exhaust a smaller window
    # before the pre-step compactor has a chance to run.
    headroom = min(8192, window // 8)
    return {
        **limits,
        "headroom": headroom,
        "threshold": min(window * 4 // 5, window - limits["max_tokens"] - headroom),
        "frame_bytes": min(32 << 20, max(4 << 20, window * 12)),
    }


def _exchange(engine, agent, events, base, proc, web_ready=None):
    aid = agent["id"]
    # A connection change applies on the next wake, including all SDK caps.
    model = copy.copy(engine.model)
    limits = _limits(model)
    frame_bytes = limits["frame_bytes"]
    checkpoint = json.loads(agent["checkpoint"] or "{}")
    tools = schema(engine, aid)
    goals = (
        engine.s.all("SELECT id,title FROM goals WHERE status='active'")
        if aid == "root"
        else []
    )
    through = max((e.get("id", 0) for e in events), default=0)
    packet = {
        "session": aid,
        "resume": checkpoint.get("session") == aid,
        "public_web": web_ready is not None,
        "model_limits": limits,
        "text": dump(
            {
                "bash_network": (
                    "Public HTTPS on port 443 via HTTPS_PROXY (e.g. Python urllib.request). "
                    "No host credentials or direct internet sockets."
                    if web_ready is not None
                    else "Offline. Only configured tools can access external services."
                ),
                "active_goals": goals,
                "messages": [
                    {
                        "sender": e.get("sender", "human"),
                        "text": chat_images.input_text(e),
                    }
                    for e in events
                ],
            }
        ),
        "tools": [i["function"] for i in tools],
    }
    calls = attempts = actions = 0
    context = SimpleNamespace(path=base, program=None)
    last_error = None
    # A DSH session is flushed before the first inference. A crash before
    # that point leaves its inbox intact; never replay a consumed input.
    accepted = False
    # Program owns a separate wake-scoped budget, including nested calls.
    # Bound all pipe traffic as well, including rejected requests.
    for _ in range(32 * engine.limit + MAX_REQUESTS):
        raw = (
            json.dumps(
                packet, ensure_ascii=False, allow_nan=False, separators=(",", ":")
            ).encode()
            + b"\n"
        )
        if len(raw) > frame_bytes:
            raise RuntimeError(
                f"DSH model input or response exceeds {frame_bytes} bytes"
            )
        if len(raw) > harness._LIMIT and not (
            "session" in packet or "message" in packet
        ):
            raise RuntimeError("DSH tool response exceeded its size limit")
        proc.stdin.write(raw)
        proc.stdin.flush()
        line = proc.stdout.readline(frame_bytes + 1)
        if not line:
            if not accepted:
                raise RuntimeError("DSH worker exited before the first model request")
            raise RuntimeError("DSH worker stopped during the session")
        if len(line) > frame_bytes:
            raise RuntimeError(
                f"DSH model request or response exceeds {frame_bytes} bytes"
            )
        event = json.loads(line)
        if (
            len(line) > harness._LIMIT
            and "request" not in event
            and "finish" not in event
        ):
            raise RuntimeError("DSH tool request exceeded its size limit")
        if engine.exiting or engine.s.agent(aid)["status"] != "running":
            return None
        if not accepted and event.get("startup_error") == "network_isolation":
            raise RuntimeError(
                "DSH network isolation check failed before the first model request. "
                "Check Docker worker interfaces and --network=none (docs/docker.md)."
            )
        if event.get("transport_error") == "model_too_large":
            raise RuntimeError(
                f"DSH model request or response exceeds {frame_bytes} bytes"
            )
        if "finish" in event:
            if event["finish"] not in (None, "completed"):
                if event.get("error_code") == "CONTEXT_WINDOW_EXCEEDED":
                    raise RuntimeError(
                        "DSH context window exceeded (CONTEXT_WINDOW_EXCEEDED). "
                        f"Window {limits['context_window']}, max output {limits['max_tokens']}, "
                        f"compaction threshold {limits['threshold']} tokens. "
                        "Check model limits and existing actions before resuming."
                    )
                if last_error in _TRANSIENT:
                    _defer(engine.s, aid, checkpoint, last_error)
                    return None
                if last_error:
                    raise RuntimeError(f"DSH model request failed: HTTP {last_error}")
                raise RuntimeError("DSH session did not finish")
            if not accepted:
                raise RuntimeError("DSH stopped before receiving the input")
            return event.get("text") or ""
        if not accepted and "request" not in event:
            raise RuntimeError("Expected DSH model request")
        if "request" in event:
            if web_ready is not None:
                web_ready.clear()
            attempts += 1
            if calls >= engine.limit or attempts > 6 * engine.limit:
                raise RuntimeError("Model call limit reached")
            with engine.s.db(True) as db:
                db.execute(
                    "UPDATE agents SET checkpoint=? WHERE id=?",
                    (dump({"session": aid, "pending_model": True}), aid),
                )
                if not accepted:
                    db.execute(
                        "DELETE FROM inbox WHERE agent=? AND id<=?", (aid, through)
                    )
                    accepted = True
            if engine.s.all(
                "SELECT 1 FROM inbox WHERE agent=? AND sender='human'", aid
            ):
                return None
            packet = _request(model, event["request"], engine.s, aid)
            if engine.exiting or engine.s.agent(aid)["status"] != "running":
                return None
            last_error = packet.get("status")
            if last_error:
                engine.s.log(aid, "warning", f"DSH · HTTP {last_error}")
            else:
                calls += 1
                checkpoint = {"session": aid}
                engine.s.execute(
                    """UPDATE agents SET step=step+1,turns=turns+1,cost=cost+?,
                       checkpoint=?, due=CASE WHEN reason=? THEN NULL ELSE due END WHERE id=?""",
                    int(packet["usage"].get("total_tokens") or 0),
                    dump(checkpoint),
                    _RETRY,
                    aid,
                )
            # Withhold a stale model decision before DSH can act on it.
            # The next wake uses the persisted session and the new feedback.
            if engine.s.all(
                "SELECT 1 FROM inbox WHERE agent=? AND sender='human'", aid
            ):
                return None
            if web_ready is not None and not last_error:
                web_ready.set()
        elif engine.s.all("SELECT 1 FROM inbox WHERE agent=? AND sender='human'", aid):
            # A single decision may dispatch more than one action.
            return None
        elif "program" in event and accepted and last_error is None:
            if context.program is None:
                context.program = engine.program(aid, base)
            packet = context.program(event["program"])
        elif "tool" in event and not last_error:
            actions += 1
            if actions > 4 * engine.limit:
                raise RuntimeError("DSH console tool limit reached")
            packet = _invoke(engine, aid, tools, context, event["tool"])
        else:
            raise RuntimeError("Unexpected DSH event")
    raise RuntimeError("DSH session message limit reached")


@contextmanager
def _web(enabled, ready):
    if not enabled:
        yield None
        return
    with tempfile.TemporaryDirectory(prefix="mimico-web-") as tmp:
        directory = Path(tmp)
        with egress.serve(directory, ready.is_set):
            yield directory


def run(engine, agent, events):
    if engine.model is None:
        raise RuntimeError("Configure the model before starting a DSH session")
    base = engine.s.home / "agents" / agent["id"]
    name = "mimico-session-" + uuid.uuid4().hex
    ready = threading.Event()
    with (
        _web(engine.public_web, ready) as web_dir,
        subprocess.Popen(
            options(base, name, web_dir),
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as proc,
    ):
        done = threading.Event()

        def supervise():
            # A blocked SDK read must not hold a paused session open. The
            # in-container watchdog also bounds orphan lifetime after a crash.
            deadline = time.monotonic() + 900
            while not done.wait(1):
                if proc.poll() is not None:
                    break
                if (
                    engine.exiting
                    or time.monotonic() >= deadline
                    or engine.s.agent(agent["id"])["status"] in ("stopped", "paused")
                ):
                    ready.clear()
                    proc.kill()
                    break
            if proc.wait(timeout=15):
                try:
                    removed = subprocess.run(
                        [*harness._DOCKER, "rm", "-f", name],
                        timeout=15,
                        capture_output=True,
                    )
                    if (
                        removed.returncode
                        and b"No such container" not in removed.stderr
                    ):
                        raise RuntimeError("Docker cleanup failed")
                except (OSError, RuntimeError, subprocess.TimeoutExpired):
                    engine.s.log(
                        agent["id"], "warning", f"Check Docker container {name}"
                    )

        watchdog = threading.Thread(target=supervise, daemon=True)
        watchdog.start()
        try:
            result = _exchange(
                engine, agent, events, base, proc, ready if web_dir else None
            )
            ready.clear()
            if result is not None and proc.wait(timeout=15):
                raise RuntimeError("DSH session did not close cleanly")
            return result
        finally:
            ready.clear()
            if proc.poll() is None:
                proc.kill()
            done.set()
            watchdog.join(timeout=32)
