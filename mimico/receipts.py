"""File-backed, agent-local tool receipts shared across runtime profiles."""

import hashlib
import json
import os
import tempfile
from pathlib import Path


def atomic(path, text):
    # Never follow a link created by a command in the writable work directory.
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=path.parent, mode="w", encoding="utf8", delete=False
        ) as f:
            tmp = Path(f.name)
            f.write(text)
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def tool_json(workspace, raw):
    """Keep large results usable after editing or rolling back the transcript."""
    data = raw.encode("utf-8")
    if len(data) <= 8000:
        return raw
    info = {"bytes": len(data), "preview": raw[:360]}
    # The operation has already happened. A storage error must not turn it
    # into a failed tool action that a caller might inadvertently repeat.
    try:
        root = workspace / "files"
        root.mkdir(mode=0o700, exist_ok=True)
        if root.is_symlink() or len(data) > 16 * 1024 * 1024:
            raise OSError
        name = "receipt-" + hashlib.sha256(data).hexdigest() + ".json"
        total = len(data)
        count = 1
        for other in root.glob("receipt-*.json"):
            if other.name != name:
                count += 1
                total += other.lstat().st_size
                if count > 1024 or total > 64 * 1024 * 1024:
                    raise OSError
        atomic(root / name, raw)
        info["result_file"] = "/work/" + name
        info["notice"] = "Full JSON in the bash workspace. Read selectively."
    except OSError:
        info["notice"] = "Tool completed. Full result could not be saved. Preview only."
    return json.dumps(info, ensure_ascii=False)
