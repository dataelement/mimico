"""Replay two allocations on the same simulated prices without changing saved weights."""

import json
import sys

WEIGHTS = (75, 40)


def decide(packet):
    rows = []
    if packet["phase"] == "receipt":
        result = json.loads(packet["messages"][-1]["content"])
        if "error" in result:
            raise ValueError(result["error"])
        rows = packet["state"]["rows"]
        if result["simulated"] is not True or result["equity"] != WEIGHTS[len(rows)]:
            raise ValueError("模拟组合与请求不匹配")
        rows.append(
            {
                "equity": result["equity"],
                "gain": result["return_pct"],
                "risk": result["drawdown_pct"],
            }
        )
    elif packet["phase"] != "wake":
        raise ValueError("缺少回放回执")
    if len(rows) < len(WEIGHTS):
        payload = {"op": "preview", "equity": WEIGHTS[len(rows)]}
        return {
            "action": "tool",
            "name": "invoke",
            "args": {"name": "portfolio", "payload": payload},
            "state": {"rows": rows},
        }

    summary = "；".join(
        f"股债 {r['equity']}/{100 - r['equity']} 收益 {r['gain']:+.2f}%，最大回撤 {r['risk']:.2f}%"
        for r in rows
    )
    safe, other = sorted(rows, key=lambda r: (r["risk"], -r["gain"]))
    text = (
        f"90 日模拟回放 · {summary}。若优先控制回撤，选权益 {safe['equity']}% 的组合，"
        f"回撤减少 {other['risk'] - safe['risk']:.2f} 个百分点，收益相差 "
        f"{safe['gain'] - other['gain']:+.2f} 个百分点。仅试算，保留原配置。"
    )
    return {"action": "rest", "text": text}


try:
    decision = decide(json.load(sys.stdin))
except (ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
    decision = {
        "action": "rest",
        "text": f"组合回放已停止，请先核对回执。{str(error)[:160]}",
    }
print(json.dumps(decision, ensure_ascii=False))
