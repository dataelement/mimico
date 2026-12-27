"""Mimico's initial agent loop. Edit this entire program in your instance.
Each invocation receives a JSON packet on stdin. Only stdout is the decision.
Persist additional state in this program's own /work directory, if desired.
"""

import json
import sys


def decide(packet):
    if packet["phase"] in ("wake", "receipt", "invalid"):
        return {"action": "model"}
    message = packet["reply"]
    calls = message.get("tool_calls") or []
    if not calls:
        return {"action": "rest", "text": message.get("content") or ""}
    if len(calls) != 1:
        return {"action": "model", "note": "Use one tool at a time."}
    fn = calls[0]["function"]
    return {"action": "tool", "name": fn["name"], "args": json.loads(fn["arguments"])}


print(json.dumps(decide(json.load(sys.stdin)), ensure_ascii=False))
