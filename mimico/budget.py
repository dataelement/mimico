"""Budget transitions for the editable transcript. No summary or recent-K window."""

import json


class ContextLimit(RuntimeError):
    pass


class Budget:
    def __init__(self, total, reserve, urgent, retries):
        self.total, self.reserve, self.urgent = total, reserve, urgent
        self.limit, self.retries = total - reserve, retries
        self.state = dict(
            tiers=[],
            final=False,
            streak=0,
            dropped=0,
            retries=0,
            tried=[],
            ledger=False,
            nudges=0,
        )

    def decide(self, tokens, editable):
        s = self.state
        levels = [pct for pct in (25, 50, 75) if tokens >= self.total * pct // 100]
        fresh = set(levels).difference(s["tiers"])
        s["tiers"] = sorted(set(levels).intersection(s["tiers"]))
        if tokens > self.limit:
            if editable and s["retries"] < self.retries and self.limit > self.reserve:
                s["retries"] += 1
                s["streak"] += 1
                return "rollback"
            if s["final"]:
                raise ContextLimit("Context recovery retries exhausted")
            s["final"] = True
            return "final"
        s["final"] = False
        if tokens >= int(self.limit * (self.urgent / self.limit)):
            s["nudges"] += 1
            return "urgent"
        if fresh:
            s["tiers"] = levels
            s["nudges"] += 1
            return str(max(fresh))
        return None

    def trim(self, messages, protected, size, reminder_size):
        s = self.state
        margin = self.reserve * max(1, s["streak"] - 3)
        margin = min(margin, max(self.reserve, self.limit * 3 // 4))
        target = max(0, self.limit - margin - reminder_size)
        end = len(messages)
        while end > protected and size(messages[:end]) > target:
            end -= 1
            # A media observation and its tool exchange roll back together.
            if (
                isinstance(messages[end].get("content"), list)
                and end > protected
                and messages[end - 1]["role"] == "tool"
            ):
                end -= 1
            while end > protected and messages[end - 1].get("tool_calls"):
                end -= 1
        removed = messages[end:]
        del messages[end:]
        for msg in removed:
            for tool in msg.get("tool_calls") or []:
                try:
                    args = json.loads(tool["function"]["arguments"])
                    brief = " ".join(args.get("command", "").split())[:70]
                except (ValueError, TypeError, AttributeError, KeyError):
                    continue
                if brief and brief not in s["tried"]:
                    s["tried"].append(brief)
        s["tried"] = s["tried"][-5:]
        s["dropped"] += len(removed)
        return len(removed), size(messages)
