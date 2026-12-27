"""Ordered tool output. Local media references are not wire-format messages."""

import base64
import hashlib
import json
import os
import stat
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Union


@dataclass(frozen=True)
class TextContent:
    text: str


@dataclass(frozen=True)
class ImageContent:
    path: str


@dataclass(frozen=True)
class VideoContent:
    path: str


@dataclass(frozen=True)
class AudioContent:
    path: str


@dataclass(frozen=True)
class ToolResult:
    content: list[Union[TextContent, ImageContent, VideoContent, AudioContent]]

    def __post_init__(self):
        if not isinstance(self.content, list) or not self.content:
            raise ValueError("Expected an ordered, non-empty content list")
        for block in self.content:
            if isinstance(block, TextContent):
                if not isinstance(block.text, str):
                    raise TypeError("Expected text")
            elif type(block) not in KINDS:
                raise TypeError("Unknown content block")

    def log_record(self):
        return [
            {"type": "text", "text": b.text}
            if isinstance(b, TextContent)
            else {"type": KINDS[type(b)], "path": str(b.path)}
            for b in self.content
        ]


KINDS = {ImageContent: "image", VideoContent: "video", AudioContent: "audio"}
FORMATS = {
    "image": {
        ".png": "png",
        ".jpg": "jpeg",
        ".jpeg": "jpeg",
        ".webp": "webp",
        ".gif": "gif",
    },
    "audio": {".mp3": "mp3", ".wav": "wav"},
    "video": {".mp4": "mp4", ".webm": "webm"},
}


@contextmanager
def open_local(root, path):
    """Anchor each open to its parent FD; no links, devices, FIFOs or traversal."""
    path = Path(path)
    if path.is_absolute() or not path.parts or ".." in path.parts:
        raise ValueError("unsafe_path")
    if not hasattr(os, "O_NOFOLLOW") or os.open not in os.supports_dir_fd:
        raise ValueError("secure_open_unavailable")
    flags = os.O_RDONLY | os.O_NOFOLLOW
    fd = os.open(root, flags | os.O_DIRECTORY)
    try:
        for part in path.parts[:-1]:
            child = os.open(part, flags | os.O_DIRECTORY, dir_fd=fd)
            os.close(fd)
            fd = child
        with os.fdopen(os.open(path.name, flags | os.O_NONBLOCK, dir_fd=fd), "rb") as f:
            info = os.fstat(f.fileno())
            if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
                raise ValueError("not_regular_file")
            yield f
    finally:
        os.close(fd)


def read_local(root, path, limit, *, allow_empty=False):
    with open_local(root, path) as f:
        if os.fstat(f.fileno()).st_size > limit:
            raise ValueError("media_bytes_exceeded")
        data = f.read(limit + 1)
        if (not data and not allow_empty) or len(data) > limit:
            raise ValueError("empty_or_oversized")
        return data


def fingerprint(root, path):
    # Reference-only files need not fit in a model request or in memory.
    digest = hashlib.sha256()
    size = 0
    with open_local(root, path) as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
            size += len(chunk)
    if not size:
        raise ValueError("empty_file")
    return size, digest.hexdigest()


def references(result, root, limit):
    blocks = []
    for item in result.content:
        if isinstance(item, TextContent):
            blocks.append({"type": "text", "text": item.text})
            continue
        kind = KINDS[type(item)]
        path = str(item.path)
        fmt = FORMATS[kind].get(Path(path).suffix.lower())
        try:
            if not fmt:
                raise ValueError("unsupported_format")
            if kind in ("video", "audio"):
                size, digest = fingerprint(root, path)
            else:
                raw = read_local(root, path, limit)
                size, digest = len(raw), hashlib.sha256(raw).hexdigest()
            blocks.append(
                {
                    "type": "media_ref",
                    "kind": kind,
                    "path": path,
                    "format": fmt,
                    "sha256": digest,
                    "bytes": size,
                }
            )
        except (OSError, ValueError) as exc:
            blocks.append(error_block(kind, exc))
    return blocks


def error_block(kind, exc):
    reason = "missing_or_inaccessible" if isinstance(exc, OSError) else str(exc)
    return {"type": "text", "text": f"[{kind} NOT delivered: {reason}]"}


def file_receipt(root, block, sandbox):
    kind, path = block["kind"], block["path"]
    mime = "audio/mpeg" if block["format"] == "mp3" else f"{kind}/{block['format']}"
    result = dict(
        type=kind,
        path=path,
        mime_type=mime,
        bytes=block["bytes"],
        native_input_supported=False,
        file_available=False,
    )
    try:
        if fingerprint(root, path) != (block["bytes"], block["sha256"]):
            raise ValueError("file_changed")
        result["file_available"] = True
        if sandbox:
            result["path"] = str(Path("/work") / path)
    except (OSError, ValueError) as exc:
        result["error"] = (
            "missing_or_inaccessible" if isinstance(exc, OSError) else str(exc)
        )
    return {"type": "text", "text": json.dumps(result, ensure_ascii=False)}


def compile_media(messages, root, modalities, limit, *, sandbox=False):
    """Expand only trusted internal references on a disposable request copy."""
    for msg in messages:
        if msg["role"] != "user" or not isinstance(msg.get("content"), list):
            continue
        for index, block in enumerate(msg["content"]):
            if block["type"] != "media_ref":
                continue
            kind, fmt = block["kind"], block["format"]
            if kind == "video" or (kind == "audio" and kind not in modalities):
                msg["content"][index] = file_receipt(root, block, sandbox)
                continue
            try:
                if kind not in modalities or kind not in ("image", "audio"):
                    raise ValueError("unsupported_modality")
                data = read_local(root, block["path"], limit)
                if hashlib.sha256(data).hexdigest() != block["sha256"]:
                    raise ValueError("file_changed")
                limit -= len(data)
                payload = base64.b64encode(data).decode("ascii")
                if kind == "audio":
                    wire = {
                        "type": "input_audio",
                        "input_audio": {"format": fmt, "data": payload},
                    }
                else:
                    wire = {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/{fmt};base64,{payload}"},
                    }
            except (OSError, ValueError) as exc:
                wire = error_block(kind, exc)
            msg["content"][index] = wire
    return messages
