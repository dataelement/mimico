"""No model required. Publish once, wait for simulated feedback, compare."""

import json
import sys

POST = {
    "op": "publish",
    "key": "demo-screen-v1",
    "title": "调低屏幕亮度，真的能省电吗？",
    "body": "把屏幕亮度从最高降到一半，可以减少显示部分的耗电。续航能增加多少，还受面板类型和应用负载影响。试着固定视频和音量，比较两档亮度下半小时的耗电量。",
}


def invoke(payload, stage):
    return {
        "action": "tool",
        "name": "invoke",
        "args": {"name": "media", "payload": payload},
        "state": {"stage": stage},
    }


def decide(packet):
    if packet["phase"] == "wake":
        return invoke(POST, "published")
    if packet["phase"] != "receipt":
        raise ValueError("缺少发稿回执")
    data = json.loads(packet["messages"][-1]["content"])
    if "error" in data:
        raise ValueError(data["error"])
    if data["simulated"] is not True:
        raise ValueError("需要模拟编辑室")
    post = next((p for p in data["posts"] if p.get("key") == POST["key"]), None)
    if not post:
        raise ValueError("未找到稿件，需核对发布记录")
    if post["reads"] is None:
        if packet["state"]["stage"] == "published":
            return invoke({"op": "advance"}, "observed")
        raise ValueError("尚无可用读者反馈")
    older = [p for p in data["posts"] if p["id"] < post["id"] and p["reads"]]
    if not older:
        raise ValueError("缺少对照稿件")
    previous = (
        100
        * sum(p["likes"] + p["comments"] for p in older)
        / sum(p["reads"] for p in older)
    )
    delta = post["engagement"] - previous
    text = (
        f"模拟编辑室 · 《{post['title']}》发布 {post['hours']} 小时，"
        f"阅读 {post['reads']:,} 次，互动率 {post['engagement']:.2f}%。"
        f"相对旧稿合计互动率 {previous:.2f}%，相差 {delta:+.2f} 个百分点。"
        f"读者留言「{post['note']}」建议下一篇实测同一段视频在两档亮度下的耗电量。"
    )
    return {"action": "rest", "text": text}


try:
    decision = decide(json.load(sys.stdin))
except (ValueError, KeyError, IndexError, TypeError, AttributeError) as error:
    decision = {
        "action": "rest",
        "text": f"模拟发稿流程已停止，请先核对回执。{str(error)[:160]}",
    }
print(json.dumps(decision, ensure_ascii=False))
