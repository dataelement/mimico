"""OpenAI-compatible Chat Completions transport. No automatic paid retries."""

import os
from urllib.parse import urlsplit

import httpx


class ChatModel:
    def __init__(
        self,
        model,
        *,
        api_key=None,
        base_url=None,
        timeout=180,
        max_tokens=40000,
        options=None,
        transport=None,
        trust_env=False,
        modalities=("image",),
        preserve_provider_message=False,
    ):
        self.preserve_provider_message = preserve_provider_message
        # Explicit provider configuration, not inferred from the model name.
        self.modalities = frozenset(modalities)
        if not self.modalities <= {"image", "audio"}:
            raise ValueError(
                "Native inputs must be image or audio; video is always a file reference"
            )
        self.model = model
        self.key = api_key or os.environ.get("OPENAI_API_KEY")
        self.base = (base_url or os.environ.get("OPENAI_BASE_URL", "")).rstrip("/")
        url = urlsplit(self.base)
        if (
            not self.key
            or not self.model
            or not url.hostname
            or url.username
            or url.query
            or url.fragment
        ):
            raise ValueError(
                "Provide model, API key and a base URL including the API version"
            )
        if url.scheme != "https" and not (
            url.scheme == "http" and url.hostname in ("localhost", "127.0.0.1", "::1")
        ):
            raise ValueError("Use HTTPS except for loopback testing")
        self.timeout, self.transport = timeout, transport
        self.trust_env = trust_env
        self.options = dict(options or {})
        if self.options.keys() & {"model", "tools", "messages", "max_tokens", "stream"}:
            raise ValueError("Reserved request options")
        self.max_tokens = max_tokens
        self.last_usage = None

    def __call__(self, messages, tools):
        payload = dict(
            model=self.model,
            messages=messages,
            tools=tools,
            stream=False,
            max_tokens=self.max_tokens,
            **self.options,
        )
        with httpx.Client(
            timeout=self.timeout, transport=self.transport, trust_env=self.trust_env
        ) as client:
            response = client.post(
                self.base + "/chat/completions",
                json=payload,
                headers={"Authorization": "Bearer " + self.key},
            )
            response.raise_for_status()
            data = response.json()
        self.last_usage = data.get("usage")
        choice = data["choices"][0]
        if choice.get("finish_reason") not in ("stop", "tool_calls"):
            raise RuntimeError("Incomplete model response; no action executed")
        msg = choice["message"]
        if msg.get("role") != "assistant":
            raise ValueError("Expected an assistant message")
        if self.preserve_provider_message:
            return msg
        return {k: msg[k] for k in ("role", "content", "tool_calls") if k in msg}
