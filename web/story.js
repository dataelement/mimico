import { t, lang } from "./i18n.js";
import { system } from "./extra-locales.js";

// Only call this for system notices. Commands, output, answers and ordinary
// messages remain verbatim even when they happen to match an interface label.
export function systemText(value) {
  if (typeof value !== "string") return value;
  if (Object.hasOwn(system, value)) return t(value);
  const http = value.match(/^模型或环境服务返回 HTTP (\d{3})$/);
  if (http) return t("模型或环境服务返回 HTTP {0}", http[1]);
  if (value.startsWith("执行失败 "))
    return t("执行失败") + " " + value.slice("执行失败 ".length);
  return value;
}

const timerWake = /^(?:clock: )*Wake requested$/;
const wakeSource = /^(?:human|root|clock): /;
const goalPrefix = /^目标 #(\d+) · /;

export const modelRetry = "DSH · resume the interrupted model step";
export function alarmReason(value) {
  if (value === modelRetry)
    return t("恢复模型请求");
  return value === "定时检查目标" ? t(value) : value;
}

export function wakeText(value) {
  const reason = alarmReason(value);
  if (reason !== value) return reason;
  if (timerWake.test(value)) return t("检查当前是否有待办");
  return value
    .replace(wakeSource, "")
    .replace(goalPrefix, (_, id) => t("目标 #{0}", id) + " · ");
}

// Reconstruct each activity from one agent's events. The cursor below is
// deliberately read-only. It never calls the runtime or guesses a goal link.
const visible = new Set([
  "wake",
  "call",
  "tool",
  "answer",
  "warning",
  "retry",
  "error",
  "release",
  "restore",
  "edit",
  "spawn",
  "share",
  "contact",
  "expression",
  "interrupted",
]);
const publicEvents = { contact_human: "contact", express: "expression" };
export function stories(state) {
  const runs = [],
    open = new Map();
  for (const e of [...state.events].reverse()) {
    if (!visible.has(e.kind)) continue;
    if (e.kind === "wake") {
      // Feedback can pre-empt a run before its final text response.
      if (open.has(e.agent)) open.get(e.agent).superseded = true;
      const entry = state.agents.find((a) => a.id === e.agent);
      const timer = timerWake.test(e.text);
      const subject = e.text.replace(wakeSource, "");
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
          ? t("检查待办")
          : entry?.parent
            ? entry.name
            : alarmReason(subject.replace(goalPrefix, "")),
        goalId:
          e.agent === "root"
            ? Number(
                e.text.replace(/^(?:human|root): /, "").match(goalPrefix)?.[1],
              )
            : null,
        steps: [],
        latest: e,
      };
      open.set(e.agent, run);
      runs.push(run);
    }
    const r = open.get(e.agent);
    if (!r) continue;
    // The middle event contains the actual human-facing message. Keep it
    // as the replay frame, retaining failed or incomplete calls verbatim.
    if (e.kind === "tool" && publicEvents[e.text]) {
      const call = r.steps.at(-2);
      if (
        call?.kind === "call" &&
        call.text === e.text &&
        r.steps.at(-1).kind === publicEvents[e.text]
      ) {
        r.steps.splice(-2, 1);
        continue;
      }
    }
    r.steps.push(e);
    r.latest = e;
    if (["answer", "error", "interrupted"].includes(e.kind))
      open.delete(e.agent);
  }
  return runs.sort((a, b) => b.latest.id - a.latest.id);
}

const toolNames = {
  contact_human: "联系用户",
  express: "表达想法",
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
  contact: "给你的留言",
  expression: "此刻的想法",
  wake: "开始工作",
  tool: "收到结果",
  answer: "给出回复",
  warning: "遇到问题",
  retry: "已安排自动重试",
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
    ? t(toolNames[e.text] || "执行操作")
    : t(eventNames[e.kind] || "查看进展");
}
export function stepText(e, detail) {
  if (e.kind === "wake" || e.kind === "goal") return wakeText(e.text);
  if (e.kind === "release" || e.kind === "restore")
    return e.text.replace(/ · 运行程序(?= · v\d+$)/, " · " + t("运行程序"));
  if (e.kind === "error" || e.kind === "interrupted") return systemText(e.text);
  const tool = toolNames[e.text] ? t(toolNames[e.text]) : e.text;
  if (e.kind === "retry" && detail?.due)
    return t("下次检查 {0}", new Date(detail.due * 1000).toLocaleString(lang));
  if (e.kind === "call")
    return (
      detail?.command || detail?.reason || detail?.title || detail?.name || tool
    );
  if (e.kind === "tool" || e.kind === "warning") {
    let data = detail;
    try {
      if (typeof data === "string") data = JSON.parse(data);
    } catch {
      /* long receipts may be truncated */
    }
    if (data?.error)
      return e.kind === "warning"
        ? systemText(String(data.error))
        : String(data.error);
    if (data?.due)
      return t("下次检查 {0}", new Date(data.due * 1000).toLocaleString(lang));
    if (typeof data?.stdout === "string" || typeof data?.stderr === "string")
      return (
        String(data.stdout ?? "").trim() ||
        String(data.stderr ?? "").trim() ||
        t("命令已执行")
      );
    if (data?.version) return t("已切换到版本 v{0}", data.version);
    if (data?.agent) return t("已创建智能体");
    if (e.kind === "warning" && !toolNames[e.text]) return systemText(e.text);
    return e.kind === "warning"
      ? t("{0}时发生异常", tool)
      : t("{0}的回执已保存", tool);
  }
  return e.text;
}
