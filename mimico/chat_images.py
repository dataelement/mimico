"""Private chat pictures. Only the model transport expands attachment references."""

import base64
import binascii
import io
import json
import re
import struct
import uuid
from collections import deque
from dataclasses import dataclass
from typing import Literal

from PIL import Image, ImageOps
from pydantic import BaseModel, ConfigDict, Field, ValidationError

MAX_IMAGES = 4
PER_IMAGE = 8 << 20
TOTAL = 12 << 20
MAX_REQUEST = TOTAL * 4 // 3 + (128 << 10)
FORMATS = {"image/png": "PNG", "image/jpeg": "JPEG", "image/webp": "WEBP"}
REFERENCE = re.compile(r"\[mimico-image:([a-f0-9]{32})\]")


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    agent: str = Field(default="root", min_length=1, max_length=128)
    kind: Literal["feedback", "goal"]
    text: str = Field(default="", max_length=16000)
    client_id: str = Field(
        pattern=r"^(?:[a-f0-9]{32}|[a-f0-9]{8}(?:-[a-f0-9]{4}){3}-[a-f0-9]{12})$"
    )
    images: list[str] = Field(min_length=1, max_length=MAX_IMAGES)


def _encode(image, fmt):
    out = io.BytesIO()
    image.save(out, format=fmt, quality=92)
    return out.getvalue()


def _picture(data, mime):
    # Decode only static raster images, apply orientation before discarding
    # metadata, and store a newly encoded image rather than the uploaded bytes.
    try:
        fmt = FORMATS[mime]
        with Image.open(io.BytesIO(data), formats=[fmt]) as src:
            if src.width * src.height > 24_000_000 or max(src.size) > 16384:
                raise ValueError("image_dimensions")
            if getattr(src, "is_animated", False):
                raise ValueError("image_invalid")
            src.thumbnail((2048, 2048))
            frame = ImageOps.exif_transpose(src)
            alpha = "A" in frame.getbands() or "transparency" in frame.info
            clean = frame.convert("RGBA" if alpha else "RGB")
            clean.info.clear()
            # Retain text and transparency on screenshots. Bound noisy rasters
            # so a batch of four cannot overflow a model request.
            output = fmt
            raw = _encode(clean, output)
            if len(raw) > 3 << 20:
                output = "WEBP"
                raw = _encode(clean, output)
            if len(raw) > 3 << 20:
                raise ValueError("image_limit")
            clean.thumbnail((288, 288))
            return Image.MIME[output], raw, _encode(clean, "WEBP")
    except Image.DecompressionBombError:
        raise ValueError("image_dimensions") from None
    except (
        OSError,
        ValueError,
        SyntaxError,
        KeyError,
        OverflowError,
        IndexError,
        struct.error,
    ) as exc:
        if str(exc) in ("image_limit", "image_dimensions"):
            raise
        raise ValueError("image_invalid") from None


@dataclass
class Upload:
    client_id: str
    pictures: list

    def save(self, db, agent, goal_id=None):
        # Called in the same write transaction as the event and inbox insert.
        if db.execute(
            "SELECT 1 FROM chat_images WHERE client_id=?", (self.client_id,)
        ).fetchone():
            raise ValueError("image_conflict")
        ids = []
        for mime, body, thumb in self.pictures:
            key = uuid.uuid4().hex
            db.execute(
                """INSERT INTO chat_images(id,agent,client_id,goal_id,mime,body,thumb)
                   VALUES (?,?,?,?,?,?,?)""",
                (key, agent, self.client_id, goal_id, mime, body, thumb),
            )
            ids.append(key)
        return {"images": ids, "client_id": self.client_id}


def supports(model):
    return model is not None and "image" in getattr(model, "modalities", ())


def submit(engine, raw, account=None):
    try:
        b = Submission.model_validate_json(raw)
    except ValidationError:
        # Pydantic's standard response can echo the entire private image.
        raise ValueError("image_invalid") from None
    if b.kind == "goal" and (not b.text.strip() or len(b.text) > 3000):
        raise ValueError("image_missing_text")
    if engine.model is None:
        raise ValueError("image_model_required")
    a = engine.s.agent(b.agent)
    if (
        not supports(engine.model)
        or a["runtime"] not in ("native", "dsh")
        or a["notify"] == -1
        or (b.kind == "goal" and b.agent != "root")
    ):
        raise ValueError("image_unsupported")
    pictures = []
    total = 0
    for url in b.images:
        header, _, payload = url.partition(",")
        mime = header.removeprefix("data:").removesuffix(";base64")
        if mime not in FORMATS or header != f"data:{mime};base64":
            raise ValueError("image_invalid")
        if len(payload) > ((PER_IMAGE + 2) // 3) * 4:
            raise ValueError("image_limit")
        try:
            data = base64.b64decode(payload, validate=True)
        except (ValueError, binascii.Error):
            raise ValueError("image_invalid") from None
        total += len(data)
        if len(data) > PER_IMAGE or total > TOTAL:
            raise ValueError("image_limit")
        pictures.append(_picture(data, mime))
    upload = Upload(b.client_id, pictures)
    if b.kind == "goal":
        return engine.goal(title=b.text, status="active", upload=upload, account=account)
    return engine.send(b.agent, b.text, upload=upload, account=account)


def input_text(event):
    """Use short opaque markers in inbox-derived user text, never base64."""
    text = event["text"]
    if event.get("images") and event.get("sender") == "human":
        refs = (f"[mimico-image:{key}]" for key in json.loads(event["images"]))
        return (text + "\n" + " ".join(refs)).strip()
    return text


def model_messages(store, agent, messages, model):
    """Expand at most four recent images on a disposable Chat Completions copy.

    Never dereference paths, external URLs, or another agent's pictures. Keep
    references through retries while keeping pixels out of long-term sessions.
    """
    if not supports(model):
        return messages
    resolved = {}
    # Keep the current user turn and one follow-up. Timer wakes should not
    # continually resend old images. Support string and structured user turns.
    turns = 0
    for i in range(len(messages) - 1, -1, -1):
        msg = messages[i]
        if msg.get("role") != "user":
            continue
        content = msg.get("content")
        parts = (
            [{"type": "text", "text": content}] if isinstance(content, str) else content
        )
        if not isinstance(parts, list):
            continue
        for j in range(len(parts) - 1, -1, -1):
            block = parts[j]
            if not isinstance(block, dict) or block.get("type") != "text":
                continue
            text = block.get("text")
            if not isinstance(text, str) or "[mimico-image:" not in text:
                continue
            for match in reversed(deque(REFERENCE.finditer(text), maxlen=MAX_IMAGES)):
                if len(resolved) >= MAX_IMAGES:
                    break
                key = match[1]
                if key not in resolved:
                    resolved[key] = (i, j)
        turns += 1
        if turns >= 2 or len(resolved) == MAX_IMAGES:
            break
    if not resolved:
        return messages
    result = list(messages)
    with store.db() as db:
        for key, (i, j) in reversed(resolved.items()):
            row = db.execute(
                "SELECT mime,body FROM chat_images WHERE id=? AND agent=?", (key, agent)
            ).fetchone()
            if not row:
                continue
            if result[i] is messages[i]:
                content = messages[i]["content"]
                parts = (
                    [{"type": "text", "text": content}]
                    if isinstance(content, str)
                    else list(content)
                )
                result[i] = {**messages[i], "content": parts}
            parts = result[i]["content"]
            parts[j] = {
                **parts[j],
                "text": parts[j]["text"].replace(f"[mimico-image:{key}]", "[image]"),
            }
            data = base64.b64encode(row["body"]).decode("ascii")
            parts.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:{row['mime']};base64,{data}"},
                }
            )
    return result
