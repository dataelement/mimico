"""Fixed synthetic price stream. No broker calls or real holdings."""

import json
import math
import os
import sys
from pathlib import Path

STORE = Path("portfolio.json")


def simulate(equity):
    values = [1.0]
    weight = equity / 100
    peak = 1.0
    drawdown = 0.0
    for day in range(1, 91):
        stock = (
            0.0019
            + 0.007 * math.sin(day / 3.7)
            + 0.009 * math.sin(day * 2.3)
            + 0.006 * math.cos(day * 1.7)
            - (0.013 if 42 <= day <= 49 else 0)
        )
        bond = 0.00031 + 0.0006 * math.cos(day / 2.7) - 0.0007 * math.sin(day / 3.7)
        value = values[-1] * (1 + weight * stock + (1 - weight) * bond)
        values.append(value)
        peak = max(peak, value)
        drawdown = max(drawdown, 1 - value / peak)
    return values, round(100 * drawdown, 2)


def handle(data):
    op = data.get("op", "report")
    if op not in ("report", "preview", "rebalance"):
        raise ValueError("未知操作")
    weights = json.loads(STORE.read_text()) if STORE.exists() else [75]
    weight = weights[-1] if op == "report" else data.get("equity")
    if type(weight) is not int or not 0 <= weight <= 100:
        raise ValueError("权益比例必须是 0 至 100 的整数")
    if op == "rebalance" and weight != weights[-1]:
        weights = (weights + [weight])[-5:]
        temp = STORE.with_suffix(".new")
        temp.write_text(json.dumps(weights))
        os.replace(temp, STORE)
    values, dd = simulate(weight)
    benchmark, _ = simulate(60)
    return {
        "simulated": True,
        "equity": weight,
        "saved": weights[-1],
        "history": weights,
        "capital": 100000,
        "balance": round(100000 * values[-1], 2),
        "return_pct": round(100 * (values[-1] - 1), 2),
        "drawdown_pct": dd,
        "benchmark_pct": round(100 * (benchmark[-1] - 1), 2),
        "curve": [[round(v, 6), round(b, 6)] for v, b in zip(values, benchmark)],
    }


if __name__ == "__main__":
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("需要 JSON 对象")
        print(json.dumps(handle(payload), ensure_ascii=False))
    except ValueError as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False))
