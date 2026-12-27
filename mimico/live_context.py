"""Editable live transcript: numbering is for display; edited tools become inert text."""

import hashlib
import json
import re
from copy import deepcopy

HEADER = re.compile(r"^\[\[CTX_TURN\s+\d+\s+role=([a-zA-Z]+)\]\]\s*$", re.M)
MEDIA = re.compile(r"(\[\[MEDIA:[0-9a-f]{64}\]\])")


def marker(block):
    key = json.dumps(block, sort_keys=True, ensure_ascii=False).encode()
    return "[[MEDIA:" + hashlib.sha256(key).hexdigest() + "]]"


def body(message):
    value = message.get("content")
    if isinstance(value, list):
        value = "".join(
            part
            if isinstance(part, str)
            else marker(part)
            if part.get("type") == "media_ref"
            else part.get("text", "")
            for part in value
        )
    lines = [message.get("reasoning_content"), value]
    for call in message.get("tool_calls") or []:
        fn = call.get("function", {})
        args = fn.get("arguments")
        if not isinstance(args, str):
            args = json.dumps(args or {})
        lines.append((fn.get("name", "") + " " + args).strip())
    return "\n".join(line for line in lines if isinstance(line, str) and line)


def render(messages, protected=2):
    return "\n\n".join(
        f"[[CTX_TURN {n} role={msg.get('role', 'user')}]]\n{body(msg)}"
        for n, msg in enumerate(messages[protected:], 1)
    )


def parse(text, messages, protected=2):
    # Only references already present in the editable region may survive an edit.
    media = {
        marker(part): part
        for m in messages[protected:]
        if isinstance(m.get("content"), list)
        for part in m["content"]
        if isinstance(part, dict) and part.get("type") == "media_ref"
    }
    out = deepcopy(messages[:protected])
    chunks = HEADER.split(text)
    chunks.insert(0, "user")
    for i in range(0, len(chunks), 2):
        content = chunks[i + 1].strip()
        if not content:
            continue
        role = "assistant" if chunks[i].lower() == "assistant" else "user"
        if len(out) > protected and out[-1]["role"] == role:
            out[-1]["content"] += "\n\n" + content
        else:
            out.append(dict(role=role, content=content))
    for msg in out[protected:]:
        if "[[MEDIA:" not in msg["content"]:
            continue
        parts = []
        for j, part in enumerate(MEDIA.split(msg["content"])):
            if j % 2:
                if part not in media or msg["role"] != "user":
                    raise ValueError("Unknown or misplaced media reference")
                parts.append(deepcopy(media[part]))
            elif part:
                parts.append({"type": "text", "text": part})
        msg["content"] = parts
    return out
