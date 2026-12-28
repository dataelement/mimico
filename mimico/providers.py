import json
import os
import select
import subprocess
import threading
import uuid

from .llm import ChatModel, model_limits
from .store import ROOT, dump


class LocalModel:
    """Serialized, stateless turns; each caller gets its own usage accounting."""

    def __init__(self, path):
        self.path = path
        self.model = os.getenv("MIMICO_LOCAL_NAME", "Qwen3 · 本地")
        self.lock = threading.Lock()
        self.usage = threading.local()
        self.proc = None

    def close(self):
        if self.proc:
            self.proc.kill()
            self.proc.wait()
            self.proc.stdin.close()
            self.proc.stdout.close()
            self.proc = None

    @property
    def last_usage(self):
        return self.usage.value

    def __call__(self, messages, tools, *, prefix_only=False):
        with self.lock:
            if not self.proc or self.proc.poll() is not None:
                self.close()
                self.proc = subprocess.Popen(
                    ["node", str(ROOT / "local/qwen.mjs"), str(self.path)],
                    text=True,
                    stdin=subprocess.PIPE,
                    stdout=subprocess.PIPE,
                    env={k: os.environ[k] for k in ("PATH", "HOME") if k in os.environ},
                )
            p = self.proc
            p.stdin.write(
                dump(dict(messages=messages, tools=tools, prefixOnly=prefix_only))
                + "\n"
            )
            p.stdin.flush()
            # A cold CPU sidecar has to evaluate the entire native tool catalog.
            if not select.select([p.stdout], [], [], 450)[0]:
                self.close()
                raise TimeoutError("本地推理超时")
            response = json.loads(p.stdout.readline())
            if "error" in response:
                raise ValueError(response["error"])
            if prefix_only:
                return
            self.usage.value = dict(
                prompt_tokens=response["prompt"],
                completion_tokens=response["completion"],
                total_tokens=response["prompt"] + response["completion"],
            )
            fn = response["value"]
            if fn["name"] in ("answer", "final", ""):
                return dict(role="assistant", content=fn["arguments"])
            return dict(
                role="assistant",
                content="",
                tool_calls=[dict(id=uuid.uuid4().hex, type="function", function=fn)],
            )


def configured_limits():
    limits = model_limits()
    for field in limits:
        name = "MIMICO_" + field.upper()
        if value := os.getenv(name):
            try:
                limits[field] = int(value)
            except ValueError:
                raise ValueError(f"Expected an integer for {name}") from None
    return model_limits(**limits)


def configured():
    if os.getenv("MIMICO_GGUF"):
        return LocalModel(os.environ["MIMICO_GGUF"])
    if os.getenv("MIMICO_MODEL") and os.getenv("OPENAI_API_KEY"):
        return ChatModel(
            os.environ["MIMICO_MODEL"],
            **configured_limits(),
            options={"parallel_tool_calls": False},
        )
    return None
