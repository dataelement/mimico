// Reconstruct each activity from one agent's events. The cursor below is
// deliberately read-only. It never calls the runtime or guesses a goal link.
const visible = new Set([
  "wake",
  "call",
  "tool",
  "answer",
  "warning",
  "error",
  "release",
  "restore",
  "edit",
  "spawn",
  "share",
  "interrupted",
]);
export function stories(state) {
  const runs = [],
    open = new Map();
  for (const e of [...state.events].reverse()) {
    if (!visible.has(e.kind)) continue;
    if (e.kind === "wake") {
      // Feedback can pre-empt a run before its final text response.
      if (open.has(e.agent)) open.get(e.agent).superseded = true;
      const entry = state.agents.find((a) => a.id === e.agent);
      const timer = /^(?:clock: )*Wake requested$/.test(e.text);
      const app = entry?.parent
        ? state.assets.find(
            (v) =>
              v.kind === "app" &&
              v.active &&
              state.grants.some(
                (g) => g.name === v.name && g.agent === entry.id,
              ),
          )
        : null;
      const run = {
        id: e.id,
        entry,
        timer,
        app,
        title: timer
          ? "检查待办"
          : entry?.parent
            ? entry.name
            : e.text
                .replace(/^(?:human|root|clock): /, "")
                .replace(/^目标 #\d+ · /, ""),
        goalId:
          e.agent === "root"
            ? Number(e.text.match(/^(?:(?:human|root): )?目标 #(\d+) · /)?.[1])
            : null,
        steps: [],
        latest: e,
      };
      open.set(e.agent, run);
      runs.push(run);
    }
    const r = open.get(e.agent);
    if (!r) continue;
    r.steps.push(e);
    r.latest = e;
    if (["answer", "error", "interrupted"].includes(e.kind))
      open.delete(e.agent);
  }
  return runs.sort((a, b) => b.latest.id - a.latest.id);
}

const toolNames = {
  bash: "运行命令",
  set_wakeup: "安排下次检查",
  install: "发布新版本",
  source: "读取程序",
  restore: "恢复版本",
  spawn: "创建智能体",
  share: "分配工具",
  message: "发送消息",
  invoke: "调用工具",
  agents: "查看智能体",
  stop: "停止智能体",
  goal: "更新目标",
};
const eventNames = {
  wake: "开始工作",
  tool: "收到结果",
  answer: "给出回复",
  warning: "遇到问题",
  error: "运行中断",
  interrupted: "运行中断",
  release: "发布版本",
  restore: "恢复版本",
  edit: "整理记忆",
  spawn: "创建智能体",
  share: "分配工具",
};
export function stepName(e) {
  return e.kind === "call"
    ? toolNames[e.text] || "执行操作"
    : eventNames[e.kind] || "查看进展";
}
export function stepText(e, detail) {
  if (e.kind === "wake")
    return e.text
      .replace(/^(?:clock: )*Wake requested$/, "检查当前是否有待办")
      .replace(/^(?:human|root|clock): /, "");
  if (e.kind === "call")
    return (
      detail?.command ||
      detail?.reason ||
      detail?.title ||
      detail?.name ||
      toolNames[e.text] ||
      e.text
    );
  if (e.kind === "tool" || e.kind === "warning") {
    let data = detail;
    try {
      if (typeof data === "string") data = JSON.parse(data);
    } catch {
      /* long receipts may be truncated */
    }
    if (data?.error) return String(data.error);
    if (data?.due)
      return "下次检查  " + new Date(data.due * 1000).toLocaleString("zh-CN");
    if (typeof data?.stdout === "string" || typeof data?.stderr === "string")
      return (
        String(data.stdout ?? "").trim() ||
        String(data.stderr ?? "").trim() ||
        "命令已执行"
      );
    if (data?.version) return "已切换到版本 v" + data.version;
    if (data?.agent) return "已创建智能体";
    return (
      (toolNames[e.text] || e.text) +
      (e.kind === "warning" ? "时发生异常" : "的回执已保存")
    );
  }
  return e.text;
}
