"""Local editorial simulation with explicit observation windows."""

import hashlib
import json
import os
import sys
from pathlib import Path

STORE = Path("media.json")
INITIAL = [
    (
        "为什么卫星照片里没有星星？",
        "相机曝光时间决定了画面亮度。为拍清被阳光照亮的地球，相机需要短曝光，暗星很难在照片中留下痕迹。",
        1830,
        96,
        14,
    ),
    (
        "给旧手机一次新任务",
        "把它接上电源并固定在窗边，用延时摄影记录植物一天的变化。记得关闭不必要的网络连接。",
        3280,
        218,
        31,
    ),
    (
        "一度电能让电脑运行多久？",
        "一度电就是 1000 瓦时。平均功率 50 瓦的设备，在不考虑损耗的情况下可以运行 20 小时。",
        5120,
        325,
        47,
    ),
    (
        "让路由器少穿一堵墙",
        "将路由器放到走廊的开放区域，比较调整前后的信号强度和实际下载速度。",
        2740,
        142,
        18,
    ),
]
NOTES = [
    "能给个实际操作的例子吗？",
    "想看后续的对比数据。",
    "原来背后是这个原理！",
    "下期可以讲讲常见误区吗？",
]


def initial():
    posts = []
    for i, (title, body, reads, likes, comments) in enumerate(INITIAL):
        posts.insert(
            0,
            dict(
                id=i + 1,
                title=title,
                body=body,
                reads=reads,
                likes=likes,
                comments=comments,
                note=NOTES[i],
                created=i,
            ),
        )
    return {"step": len(posts), "posts": posts}


def read_text(data, key, limit):
    value = data.get(key, "")
    if not isinstance(value, str) or not 0 < len(value.strip()) <= limit:
        raise ValueError(f"{key} 字段应包含 1 至 {limit} 个字符")
    return value.strip()


def handle(data):
    state = json.loads(STORE.read_text()) if STORE.exists() else initial()
    posts = state["posts"]
    op = data.get("op", "report")
    if op == "publish":
        title, body = read_text(data, "title", 64), read_text(data, "body", 800)
        key = read_text(data, "key", 100) if "key" in data else f"post-{len(posts) + 1}"
        old = next((p for p in posts if p.get("key") == key), None)
        if old and (title != old["title"] or body != old["body"]):
            raise ValueError("该发布标识已用于其他稿件")
        if not old:
            if len(posts) >= 64:
                raise ValueError("示例最多保存 64 篇作品")
            posts.insert(
                0,
                dict(
                    id=len(posts) + 1,
                    title=title,
                    body=body,
                    key=key,
                    created=state["step"],
                    reads=None,
                    likes=None,
                    comments=None,
                    note=None,
                ),
            )
    elif op == "advance":
        state["step"] += 1
        for post in posts:
            age = state["step"] - post["created"]
            if age > 12:
                continue
            seed = hashlib.sha256(f"{post['title']}:{age}".encode()).digest()
            delta = (650 + int.from_bytes(seed[:2], "big") % 2800) // age
            for metric, amount in (
                ("reads", delta),
                ("likes", delta * (30 + seed[3] % 70) // 1000),
                ("comments", delta * (6 + seed[4] % 13) // 1000),
            ):
                post[metric] = (post[metric] or 0) + amount
            post["note"] = NOTES[seed[5] % len(NOTES)]
    elif op != "report":
        raise ValueError("未知操作")
    if op != "report":
        temp = STORE.with_suffix(".new")
        temp.write_text(json.dumps(state, ensure_ascii=False))
        os.replace(temp, STORE)
    totals = {k: sum(p[k] or 0 for p in posts) for k in ["reads", "likes", "comments"]}
    for p in posts:
        p["hours"] = 6 * (state["step"] - p["created"])
        p["engagement"] = (
            round(100 * (p["likes"] + p["comments"]) / p["reads"], 2)
            if p["reads"]
            else None
        )
    return dict(simulated=True, posts=posts, totals=totals, hours=6 * state["step"])


if __name__ == "__main__":
    try:
        payload = json.load(sys.stdin)
        if not isinstance(payload, dict):
            raise ValueError("需要 JSON 对象")
        print(json.dumps(handle(payload), ensure_ascii=False))
    except ValueError as error:
        print(json.dumps({"error": str(error)}, ensure_ascii=False))
