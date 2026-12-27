"""One day of synthetic household energy. All energy quantities are in kWh."""

import json
import math
import os
import sys
from pathlib import Path

STORE = Path("solar.json")
LOAD = [
    0.35,
    0.31,
    0.28,
    0.28,
    0.28,
    0.41,
    0.76,
    1.52,
    1.24,
    0.71,
    0.58,
    0.74,
    1.53,
    0.93,
    0.64,
    0.71,
    0.93,
    1.37,
    1.95,
    2.54,
    2.21,
    1.75,
    0.91,
    0.48,
]


def simulate(capacity):
    rows = []
    stored = 0
    for hour, load in enumerate(LOAD):
        pv = round(max(0, 3.6 * math.sin((hour - 6) * math.pi / 12)), 2)
        available = stored + pv - load
        grid = max(0, -available)
        export = max(0, available - capacity)
        stored = min(capacity, max(0, available))
        rows.append(
            dict(
                hour=hour,
                load=load,
                pv=pv,
                grid=round(grid, 2),
                export=round(export, 2),
                stored=round(stored, 2),
            )
        )
    summary = {
        k: round(sum(row[k] for row in rows), 2)
        for k in ["pv", "load", "grid", "export"]
    }
    summary.update(
        rows=rows,
        capacity=capacity,
        cost=round(summary["grid"] * 0.6, 2),
        evening_grid=round(sum(row["grid"] for row in rows[18:]), 2),
        self_pct=round(100 * (1 - summary["grid"] / summary["load"]), 1),
    )
    return summary


def handle(data):
    op = data.get("op", "report")
    if op not in ("report", "preview", "configure"):
        raise ValueError("未知操作")
    saved = json.loads(STORE.read_text()) if STORE.exists() else 4
    capacity = saved if op == "report" else data.get("capacity")
    if type(capacity) is not int or not 0 <= capacity <= 16:
        raise ValueError("电池容量必须是 0 至 16 的整数")
    if op == "configure":
        temp = STORE.with_suffix(".new")
        temp.write_text(str(capacity))
        os.replace(temp, STORE)
        saved = capacity
    return dict(
        simulated=True, **simulate(capacity), saved=saved, baseline=simulate(0)["cost"]
    )


if __name__ == "__main__":
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("需要 JSON 对象")
        print(json.dumps(handle(payload), ensure_ascii=False))
    except ValueError as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False))
