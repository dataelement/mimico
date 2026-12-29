import { locale, t } from "./i18n.js";
import { alarmReason, modelRetry, stepName, wakeText } from "./story.js";

const working = (a) => a.status === "running" || a.status === "queued";
const actions = new Set([
  "wake", "call", "tool", "expression", "contact", "release", "restore",
  "edit", "spawn", "share", "warning", "retry", "resume",
]);

// Only the current wake can describe work in progress. A tool receipt is a
// completed step, not evidence that the tool is still running.
function now(a, state) {
  if (a.status === "queued") return { label: t("等待中") };
  if (a.status !== "running") return {};
  const since = a.ts ?? 0;
  const events = state.events.filter((e) => e.agent === a.id && e.ts >= since);
  const wake = events.find((e) => e.kind === "wake");
  const event = events.find((e) => actions.has(e.kind));
  const expression = state.expression;
  const subject =
    expression?.agent === a.id && expression.ts >= since
      ? expression.text
      : wake ? wakeText(wake.text) : a.parent ? a.task : "";
  if (!event) return { label: t("工作中"), subject };
  const label = event.kind === "tool"
    ? t("已收到结果 · {0}", stepName({ ...event, kind: "call" }))
    : event.kind === "resume" ? t("恢复模型请求") : stepName(event);
  return { label, subject, event };
}

export function schedule(state) {
  const current = [], upcoming = [], suspended = [];
  for (const agent of state.agents) {
    if (agent.sample || agent.status === "stopped") continue;
    if (agent.id === "root" || working(agent))
      current.push({ agent, ...now(agent, state) });
    // Each new alarm replaces the previous one. Historical events and the
    // reason left behind after an alarm fires are not future appointments.
    if (agent.job || !Number.isFinite(agent.due) || agent.due <= 0) continue;
    const item = {
      agent,
      due: agent.due,
      ready: agent.due <= state.time,
      retry: agent.reason === modelRetry,
      reason: alarmReason(agent.reason) || t("定时唤醒"),
    };
    if (["paused", "error"].includes(agent.status)) suspended.push(item);
    else upcoming.push(item);
  }
  const byTime = (a, b) => a.due - b.due;
  return { current, upcoming: upcoming.sort(byTime), suspended: suspended.sort(byTime) };
}

const local = new Intl.DateTimeFormat(locale, {
  month: "short", day: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
});
export const timeZone = local.resolvedOptions().timeZone;
export const localTime = (due) => local.format(due * 1000);

export function summary(plan, focus = "root") {
  const current = plan.current.find(({ agent }) => agent.id === focus && working(agent))
    || plan.current.find(({ agent }) => working(agent));
  const next = plan.upcoming[0];
  const owner = (a) => a.id === focus ? "" : a.name + " · ";
  const lines = [];
  if (current) lines.push({
    icon: "log",
    label: owner(current.agent) + current.label,
    detail: current.subject,
  });
  if (next) lines.push({
    icon: "clock",
    label: (next.ready ? t("等待调度") : next.retry ? t("自动重试") : t("下次唤醒")) + " · " + localTime(next.due),
    detail: owner(next.agent) + next.reason,
  });
  if (!lines.length) lines.push({
    icon: "clock",
    label: plan.suspended.length ? t("定时计划已暂停") : t("暂无定时计划"),
  });
  return lines;
}
