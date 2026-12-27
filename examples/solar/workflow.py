"""Compare evening grid demand under three simulated battery sizes."""

import json
import sys

SIZES = (0, 4, 8)


def decide(packet):
    rows = []
    if packet["phase"] == "receipt":
        result = json.loads(packet["messages"][-1]["content"])
        if "error" in result:
            raise ValueError(result["error"])
        rows = packet["state"]["rows"]
        if result["simulated"] is not True or result["capacity"] != SIZES[len(rows)]:
            raise ValueError("模拟储能容量与请求不匹配")
        rows.append(
            {
                "size": result["capacity"],
                "grid": result["evening_grid"],
                "cost": result["cost"],
            }
        )
    elif packet["phase"] != "wake":
        raise ValueError("缺少试算回执")
    if len(rows) < len(SIZES):
        payload = {"op": "preview", "capacity": SIZES[len(rows)]}
        return {
            "action": "tool",
            "name": "invoke",
            "args": {"name": "solar", "payload": payload},
            "state": {"rows": rows},
        }

    summary = "；".join(f"{r['size']} kWh 电池购电 {r['grid']:.2f} 度" for r in rows)
    best = min(rows, key=lambda r: (r["grid"], r["size"]))
    text = (
        f"模拟晴天 · 18–24 时，{summary}。以晚间少购电为目标，推荐 {best['size']} kWh，"
        f"相比无电池少购 {rows[0]['grid'] - best['grid']:.2f} 度，全天电费节省 "
        f"{rows[0]['cost'] - best['cost']:.2f} 元。未计设备成本和损耗，保留原配置。"
    )
    return {"action": "rest", "text": text}


try:
    decision = decide(json.load(sys.stdin))
except (ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
    decision = {
        "action": "rest",
        "text": f"光储试算已停止，请先核对回执。{str(error)[:160]}",
    }
print(json.dumps(decision, ensure_ascii=False))
