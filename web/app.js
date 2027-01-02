import { schedule, summary, localTime, timeZone } from "./schedule.js";
import { bindNavigation } from "./navigation.js";
import { goalIdeas, ideaCards, bindIdeas } from "./goal-ideas.js";
import {
  connectionTitle,
  guardMessages,
  looksSensitive,
  openConnections,
} from "./connections.js";
import { authCopy } from "./auth-copy.js";
import { lang, locale, t, languages, preference } from "./i18n.js";
import { exampleText, localizedExampleHtml } from "./example-locales.js";
import {
  alarmReason,
  stories,
  stepText,
  stepName,
  systemText,
} from "./story.js";
import { islandDirectory, islandMarkers, locations } from "./world.js";
import { runtimeLabel, runtimeOptions, dshDetails } from "./runtime-ui.js";
import { renderMarkdown } from "./markdown.js";
import { Outbox } from "./outbox.js";
import {
  appendImages,
  attachmentButton,
  bindImages,
  imageError,
  imagePayload,
  submissionId,
  watchPreviews,
} from "./chat-images.js";
import { oauthReturn } from "./oauth.js";
import {
  pendingConnections,
  pendingLabel,
  connectionCard,
  editConnection,
} from "./tool-connections.js";
const outbox = new Outbox();
const $ = (q) => document.querySelector(q),
  dlg = $("dialog");
const paths = {
  account: "M16 8a4 4 0 1 1-8 0 4 4 0 0 1 8 0M4 21v-2a5 5 0 0 1 5-5h6a5 5 0 0 1 5 5v2",
  clip: "m20 11-8.5 8.5a6 6 0 0 1-8.5-8.5l9-9a4 4 0 0 1 5.7 5.7l-9 9a2 2 0 0 1-2.9-2.8l8.6-8.5",
  key: "M13 11a5 5 0 1 1 2 2L7 21H3v-4l2-2h3v-3h3zM17 7h.1",
  language:
    "M2 12a10 10 0 1 0 20 0 10 10 0 1 0-20 0M2 12h20M12 2c-6 5-6 15 0 20 6-5 6-15 0-20Z",
  schedule: "M3 5h18v16H3zM3 10h18M8 3v4M16 3v4M8 15h3",
  activity: "M3 12a9 9 0 1 1 9 9M3 5v7h6M12 7v5l4 2",

  home: "M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z",
  board: "M3 3h18v15H3zM8 21h8M12 18v3M7 13V9M12 13V6M17 13v-2",
  goals: "M21 12a9 9 0 1 1-9-9M17 12a5 5 0 1 1-5-5M12 12l9-9m-4 0h4v4",
  agents:
    "M12 2l4 2v5l-4 2-4-2V4zM12 11v3H5v3m7-3h7v3M2 17h6v5H2zM16 17h6v5h-6z",
  tools: "M14 6a5 5 0 0 0-5.8 6L2 18l4 4 6-6a6 6 0 0 0 7-8l-4 4-3-3 4-4",
  brain:
    "M9 3H6v4H3v4l2 1-2 2v4h4v3h3V3zm6 0h3v4h3v4l-2 1 2 2v4h-4v3h-3V3zM6 7h2m8 10h3",
  log: "M2 12h5l3-8 4 16 3-8h5",
  chat: "M4 4h16v13H9l-5 4zM8 9h8M8 12h5",
  examples: "M12 2l10 5-10 5L2 7zM2 12l10 5 10-5M2 17l10 5 10-5",
  settings:
    "M4 6h6m4 0h6M4 18h3m4 0h9M4 12h10m4 0h2M10 4h4v4h-4zM14 10h4v4h-4zM7 16h4v4H7z",
  feedback: "M21 3L3 11l7 3 3 7 8-18zm-11 11L21 3",
  play: "M6 3l14 9-14 9z",
  pause: "M6 4h3v16H6zM15 4h3v16h-3z",
  plus: "M12 5v14M5 12h14",
  x: "M6 6l12 12M6 18L18 6",
  menu: "M4 4h5v5H4zM15 4h5v5h-5zM4 15h5v5H4zM15 15h5v5h-5z",
  chevron: "M6 9l6 6 6-6",
  prev: "M15 5l-7 7 7 7",
  arrow: "M5 12h14M13 6l6 6-6 6",
  next: "M9 5l7 7-7 7",
  goto: "M6 18L18 6M6 6h12v12",
  clock: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 6v6l4 2",
  moon: "M20 15A9 9 0 0 1 9 3a9 9 0 1 0 11 12z",
  code: "M8 6l-6 6 6 6m8-12 6 6-6 6M14 3l-4 18",
  check: "M4 12l5 5L20 6",
  tokens: "M12 2 3 7v10l9 5 9-5V7zM3 7l9 5 9-5m-9 5v10",
  zap: "M14 2 4 14h7l-1 8 10-12h-7z",
  device: "M2 4h20v13H2zM12 17v4m-5 0h10",
  alert: "M12 3 2 21h20zM12 9v5m0 3v.2",
};
function ic(n, size = 18) {
  return `<svg aria-hidden="true" width="${size}" height="${size}" fill="none" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[n] || paths.tokens}"/></svg>`;
}
const esc = (x) =>
  String(x ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
const fmt = (t) =>
  new Date(t * 1000).toLocaleString(locale, {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
const mono = (t) => `<span class="tag">${esc(t)}</span>`;
const box = (i, color = "purple") =>
  `<span class="ic ${color}">${ic(i, 19)}</span>`;
let state;
const member = () => state?.user?.role === "member";
const adminPages = ["agents", "brain", "tools", "settings", "examples"];
const canOpen = (key) => !member() || !adminPages.includes(key);
const btn = (text, cmd, cls = "", icon = "") =>
  member() && /^(status|context|version|newapp|newtool|spawn)(:|$)/.test(cmd) ? "" :
  `<button type="button" data-cmd="${esc(cmd)}" class="${cls}">${icon ? ic(icon, 16) : ""}${esc(text)}</button>`;
const link = (text, key) =>
  !canOpen(key) ? "" : `<a class="btn tiny" href="#${key}">${text} ${ic("next", 14)}</a>`;
// Use ordinary links so keyboard, middle-click and copy-link work in every view.
function boardLink(id, label, cls = "btn primary", content) {
  const hint = t("在新标签页打开");
  return `<a href="#board/${esc(id)}" target="_blank" rel="noopener noreferrer" class="${cls}" title="${hint}" aria-label="${esc(label)} · ${hint}">${content ?? ic("goto", 16) + esc(label)}</a>`;
}
const titles = {
  home: t("此刻"),
  activity: t("最近进展"),
  schedule: t("运行计划"),
  board: t("业务看板"),
  goals: t("目标"),
  agents: t("智能体"),
  tools: t("工具"),
  brain: t("主脑与记忆"),
  log: t("时间线"),
  chat: t("对话"),
  examples: t("示例库"),
  settings: t("设置"),
};
const statuses = {
  running: t("运行中"),
  active: t("进行中"),
  idle: t("待命"),
  paused: t("已暂停"),
  unknown: t("结果未知"),
  sleeping: t("休眠中"),
  queued: t("等待中"),
  error: t("异常"),
  failed: t("失败"),
  succeeded: t("成功"),
  done: t("已完成"),
  stopped: t("已停止"),
  cancelled: t("已取消"),
  cancelling: t("等待取消确认"),
  online: t("在线"),
  offline: t("离线"),
};
const kinds = {
  contact: [t("来自 Mimico 的消息"), "chat", "lime"],
  expression: [t("自述"), "chat"],
  answer: [t("回复"), "chat", "cyan"],
  goal: [t("目标"), "goals", "lime"],
  control: [t("运行控制"), "settings"],
  tool: [t("工具回执"), "tools"],
  call: [t("调用工具"), "code"],
  spawn: [t("创建智能体"), "agents"],
  wake: [t("唤醒"), "zap", "lime"],
  feedback: [t("人类反馈"), "feedback", "cyan"],
  message: [t("智能体消息"), "chat"],
  error: [t("错误"), "alert", "danger"],
  app: [t("看板操作"), "board"],
  release: [t("发布版本"), "examples"],
  restore: [t("切换版本"), "clock"],
  warning: [t("调用异常"), "alert", "orange"],
  retry: [t("已安排自动重试"), "clock", "orange"],
  resume: [t("恢复模型请求"), "zap", "lime"],
  edit: [t("上下文编辑"), "brain"],
  relay: [t("外部任务"), "device"],
  share: [t("能力分配"), "agents"],
};
const color = (s) =>
  ["active", "running", "succeeded", "done", "online"].includes(s)
    ? "lime"
    : ["idle", "sleeping"].includes(s)
      ? "purple"
      : ["error", "failed", "unknown"].includes(s)
        ? "danger"
        : ["paused", "queued", "cancelling"].includes(s)
          ? "orange"
          : "muted";
const badge = (s, label = statuses[s] || s) =>
  `<span class="badge ${color(s)}"><i class="dot"></i>${esc(label)}</span>`;
const toolbar = (left, actions) =>
  `<div class="toolbar">${left}<div class="actions">${actions}</div></div>`;
const hint = (text) => `<p class="sub">${esc(text)}</p>`;
const head = (k, right = "", text = titles[k]) =>
  `<div class="sectionHead"><h2>${ic(k)}${esc(text)}</h2>${right}</div>`;
const empty = (icon, h, p, action = "") =>
  `<div class="empty">${box(icon)}<b>${h}</b><small>${p}</small>${action}</div>`;
const newGoal = btn(t("新建目标"), "goal", "primary", "plus");
let plan,
  root,
  assets,
  route = "",
  filter = "",
  fingerprint = "",
  timer,
  tabAgent = "root",
  chatAgent = "root",
  modalToken = 0;
function toast(message) {
  const t = $("#toast");
  (dlg.open ? $("#modal") : document.body).append(t);
  t.textContent = message;
  t.className = "show";
  clearTimeout(timer);
  timer = setTimeout(() => (t.className = ""), 3200);
}
async function api(url, data) {
  let r = await fetch("/api/" + url, {
    method: data ? "POST" : "GET",
    headers: { "Content-Type": "application/json", "X-Mimico": "console" },
    body: data ? JSON.stringify(data) : undefined,
  });
  if (r.status === 401) location.replace("/auth.html" + location.hash);
  if (!r.ok) {
    const obj = await r.json().catch(() => ({}));
    throw Error(
      typeof obj.detail == "string"
        ? imageError(obj.detail) || systemText(obj.detail)
        : t("请求失败 ") + r.status,
    );
  }
  return r.json();
}
async function act(name, data = {}, label = t("操作成功")) {
  const out = await api("action/" + name, data);
  if (label) toast(label);
  await refresh(true);
  return out;
}
function close() {
  modalToken++;
  document.body.append($("#toast"));
  dlg.close();
  $("#modal").replaceChildren();
}
dlg.addEventListener("cancel", (e) => {
  e.preventDefault();
  close();
});
function modal(h, body, wide = false) {
  modalToken++;
  document.body.append($("#toast"));
  dlg.className = wide ? "wide" : "";
  $("#modal").innerHTML =
    `<div class="sectionHead"><h2 id="dialog-title">${esc(h)}</h2><button class="ghost" type="button" aria-label="${t("关闭")}" data-cmd="close">${ic("x")}</button></div>${body}`;
  if (!dlg.open) dlg.showModal();
  dlg.scrollTop = 0;
}
const field = (name, label, def = "", place = "", area = false, cls = "") =>
  `<label>${esc(label)}${area ? `<textarea class="${cls}" name="${name}" placeholder="${esc(place)}">${esc(def)}</textarea>` : `<input name="${name}" value="${esc(def)}" placeholder="${esc(place)}">`}</label>`;
const select = (name, label, items, chosen) =>
  `<label>${label}<select name="${name}">${Object.entries(items)
    .map(
      ([k, v]) =>
        `<option value="${esc(k)}" ${k === chosen ? "selected" : ""}>${esc(v)}</option>`,
    )
    .join("")}</select></label>`;
function form(h, body, submit, fn, wide = false) {
  modal(
    h,
    `<form id="editor" class="pad list">${body}<div class="actions">${btn(t("取消"), "close", "ghost")}<button class="primary">${submit}</button></div></form>`,
    wide,
  );
  const f = $("#editor");
  f.onsubmit = async (e) => {
    e.preventDefault();
    const b = f.querySelector(".primary");
    b.disabled = true;
    const n = modalToken;
    try {
      await fn(Object.fromEntries(new FormData(f)));
      if (n === modalToken) close();
    } catch (e) {
      toast(e.message);
    } finally {
      b.disabled = false;
    }
  };
}
const boardId = () =>
  Number(/^#board\/([1-9]\d*)$/.exec(location.hash)?.[1]) || 0;
const current = () =>
  boardId()
    ? "board"
    : Object.hasOwn(titles, location.hash.slice(1))
      ? location.hash.slice(1)
      : "home";

const navigation = bindNavigation($("#menu-anchor"));
function nav() {
  document.body.dataset.page = route;
  if ($("#bar").hidden) return;
  $("#page-title").hidden = route === "home";
  $("#page-title").textContent = titles[route];
  const panel = $("#main-menu");
  // Keep focus and scroll position when the state poll refreshes the header.
  if (!panel.childElementCount) {
    const more = $('[data-cmd="menu"]');
    more.innerHTML = ic("menu", 21);
    more.setAttribute("aria-label", t("更多"));
    const switcher = $('#right [data-cmd="language"]');
    switcher.title = t("语言");
    switcher.setAttribute("aria-label", switcher.title);
    switcher.innerHTML =
      ic("language", 18) + "<span>" + lang.toUpperCase() + "</span>";
    $(".brand").setAttribute("aria-label", t("Mimico 首页"));
    panel.setAttribute("aria-label", t("主导航"));
    panel.innerHTML = menuLinks();
  }
  for (const el of panel.querySelectorAll("a")) {
    if (el.hash === "#" + route) el.setAttribute("aria-current", "page");
    else el.removeAttribute("aria-current");
  }
  if (route === "home") {
    const status = $("#island-status");
    const line = summary(plan)[0];
    const preview = line.label === statusNow() ? "" : `<span class="status-preview cut">${esc(line.label)}</span>`;
    status.innerHTML = `<i class="dot ${color(root.status)}"></i><span class="cut">${statusNow()}</span>${preview}${ic("chevron", 14)}`;
    status.title = titles.schedule;
  }
}
function languageMenu() {
  modal(
    t("语言"),
    '<div class="menu-list">' +
      Object.entries(languages)
        .map(
          ([key, name]) =>
            `<button type="button" lang="${key}" data-cmd="locale:${key}" class="row locale-option" aria-pressed="${lang === key}"><span class="grow">${name}</span>${lang === key ? ic("check") : ""}</button>`,
        )
        .join("") +
      "</div>",
  );
}
function startLink() {
  return state.start_page
    ? `<a class="row" href="${esc(state.start_page)}">${ic("play")}<span class="grow">${t("初次体验")}</span>${ic("next", 15)}</a>`
    : "";
}
function menuLinks() {
  const links = (keys) =>
    keys.filter(canOpen).map((key) => `<a href="#${key}">${ic(key, 17)}${titles[key]}</a>`).join("");
  const guide = state.start_page
    ? `<a href="${esc(state.start_page)}">${ic("play", 17)}${t("初次体验")}</a>`
    : "";
  return (
    links(["home", "goals", "schedule", "activity", "board", "chat"]) +
    "<hr>" + links(["examples", "log"]) + guide +
    "<hr>" + links(["agents", "brain", "tools", "settings"]) +
    (state.user ? `<a href="/auth.html">${ic("account", 17)}<span class="cut">${esc(authCopy(lang).account)} · ${esc(state.user.username)}</span></a>` : "")
  );
}
// Both chat surfaces show the same live summary without changing the draft.
function planButton() {
  return `<button type="button" class="plan-preview" data-cmd="statusmenu"
    aria-haspopup="dialog" title="${titles.schedule}"></button>`;
}
function updatePlanButton() {
  const button = $(".plan-preview");
  if (!button) return;
  const lines = summary(plan, route === "chat" ? chatAgent : "root");
  button.innerHTML = `<span class="grow">${lines.map(({ icon, label, detail }) =>
    `<span class="plan-line">${ic(icon, 15)}<strong class="cut">${esc(label)}</strong>${detail ? `<span class="cut">${esc(detail)}</span>` : ""}</span>`
  ).join("")}</span>${ic("next", 15)}`;
}
function schedulePanel() {
  const current = plan.current.map(({ agent, label, subject, event }) =>
    `<div class="plan-agent">
      <div class="between"><strong>${esc(agent.name)}</strong>${badge(agent.status)}</div>
      ${subject ? `<p>${esc(subject)}</p>` : ""}
      ${label ? `<div class="plan-step">${ic("log", 15)} ${esc(label)}${event ? `<time>${fmt(event.ts)}</time>` : ""}</div>`
        : `<p class="sub">${esc(statusText())}</p>`}
    </div>`
  ).join("");
  const alarms = (items) => items.map(({ agent, due, retry, reason, ready }) => {
    const tags = [agent.name];
    if (retry) tags.push(t("自动重试"));
    if (items === plan.suspended) tags.push(statuses[agent.status]);
    else if (ready) tags.push(t("等待调度"));
    return `<li><time datetime="${new Date(due * 1000).toISOString()}">${localTime(due)}</time>
      <div><small>${esc(tags.join(" · "))}</small><p>${esc(reason)}</p></div></li>`;
  }).join("");
  const { upcoming, suspended } = plan;
  return `<section class="plan-list">
    <h2>${ic("log")}${t("此刻")}</h2>
    ${current}
    <h2>${ic("clock")}${t("定时计划")}<small>${esc(timeZone)}</small></h2>
    ${upcoming.length ? `<ol>${alarms(upcoming)}</ol>` : `<p class="muted">${t("暂无定时计划")}</p>`}
    ${suspended.length ? `<h2>${ic("pause")}${t("已暂停")}</h2><ol class="suspended">${alarms(suspended)}</ol>` : ""}
  </section>`;
}
const leadControls = () => controls(root) + btn(t("给我反馈"), "feedback", "primary", "feedback");
function rootMenu() {
  modal(
    titles.schedule,
    `<div class="pad list"><div id="live-plan">${schedulePanel()}</div>
      <div class="actions" id="lead-controls">${leadControls()}</div></div>` +
    (member() ? "" : `<a href="#brain" class="row">${ic("brain")}<span class="grow">${t("主脑与记忆")}</span>${ic("next")}</a>`),
  );
}
function statusText() {
  if (root.status === "paused")
    return t("已经暂停。收到的目标和留言会在继续后处理。");
  if (root.status === "error")
    return systemText(root.result) || t("上次工作中断，请先查看详情。");
  if (root.status === "sleeping") return t("有新消息时我会提前醒来。");
  return t("有了新目标或反馈，我就会醒来。");
}
function artwork() {
  return `<div class="stars" aria-hidden="true">${Array.from({ length: 18 }, (_, i) => `<i style="--i:${i};left:${(i * 37 + 4) % 96}%;top:${(i * 23 + 6) % 62}%"></i>`).join("")}</div><div class="scenery" aria-hidden="true"><div class="meteor"></div></div>
 <div class="island" role="group" aria-label="${t("浮岛")}">${islandMarkers(state, { esc, statuses })}</div>
 <button class="spirit" data-cmd="talk" aria-label="${t("和 Mimico 对话")}" title="${t("和 Mimico 对话")}">
 <span class="sprite"><img class="wing w1" src="art/wing.svg" alt=""><img class="wing w2" src="art/wing.svg" alt=""><img src="art/${["sleeping", "paused"].includes(root.status) ? "rest" : "avatar"}.svg" alt="" class="bean"></span>
 <span class="state-glyph" aria-hidden="true">${{ sleeping: "z ᶻ", paused: "Ⅱ", running: "•••", queued: "•••", error: "!" }[root.status] || ""}</span></button>`;
}
function covers(spec) {
  const file = spec?.id || "custom";
  return `<img alt="" class="landscape" src="art/${esc(file)}.svg">`;
}
const statusNow = () =>
  ({
    idle: t("待命中"),
    sleeping: t("休息中"),
    paused: t("已暂停"),
    running: t("工作中"),
    queued: t("准备中"),
    error: t("需要关注"),
  })[root.status];
function issue() {
  const a =
    state.agents.find(
      (a) => a.job && (a.status === "unknown" || a.status === "cancelling"),
    ) ||
    state.agents.find(
      (a) => a.parent && ["error", "failed"].includes(a.status),
    );
  if (!a) return "";
  const reason =
    { unknown: t("设备失联，结果待核对"), cancelling: t("等待设备确认取消") }[
      a.status
    ] || t("上次任务中断");
  return `<button class="notice" data-cmd="agent:${a.id}">${ic("alert", 16)}<span class="cut grow">${esc(a.name)} · ${reason}</span>${ic("next", 15)}</button>`;
}
let activities = [],
  player = null,
  autoPlay;
function recent() {
  // System check-ins stay available in the log. Prioritize requests and
  // their results here, even after the agent has scheduled more check-ins.
  const work = activities.filter(
    (r) =>
      !r.timer ||
      r.steps.some((e) => e.kind === "call" && e.text !== "set_wakeup"),
  );
  const active = state.goals.filter(
    (g) => g.status === "active" && !work.some((r) => r.goalId === g.id),
  );
  return (
    issue() +
    active
      .slice(0, 2)
      .map((g) => goalRows([g]))
      .join("") +
    (work
      .slice(0, 3)
      .map((r) => {
        const goal = state.goals.find((g) => g.id === r.goalId),
          e = r.latest;
        const ended = e.kind === "answer",
          failed = e.kind === "error" || e.kind === "interrupted";
        const status = failed
          ? t("中断")
          : r.superseded
            ? t("已转入下一轮")
            : r.entry?.status === "stopped" && !ended
              ? t("已停止")
              : goal?.status === "paused"
                ? t("已暂停")
                : ended
                  ? goal?.status === "done"
                    ? t("已完成")
                    : t("有新结果")
                  : r.entry?.status === "paused"
                    ? t("已暂停")
                    : e.kind === "retry"
                      ? t("等待重试")
                      : e.kind === "tool"
                        ? t("收到结果")
                        : t("进行中");
        const action = goal ? "goalitem:" + goal.id : "event:" + e.id;
        return `<article class="entry">
   <div class="meta"><span class="${failed ? "danger" : ended ? "lime" : "purple"}">${ic(failed ? "alert" : ended ? "check" : "clock", 15)}${status}</span><time>${fmt(e.ts)}</time></div>
   <button data-cmd="${action}" class="story-link"><h3 class="clamp">${esc(goal?.title || r.title)}</h3>
   <p class="clamp">${esc(ended || failed ? eventText(e) : stepName(e))}</p></button>
   <div class="quick">${btn(t("回放过程"), "replay:" + r.id, "watch", "play")}
   ${r.app ? boardLink(r.app.id, t("打开看板"), "btn tiny") : ""}
   ${btn(t("反馈"), "remark:" + e.id, "tiny", "feedback")}</div>
  </article>`;
      })
      .join("") ||
      (!active.length
        ? `<div class="intro">${ic("log", 23)}<div><h3>${t("还没有工作记录")}</h3><p class="sub">${member() ? t("给主脑一个值得持续探索的问题。") : t("给我一个目标，或先运行一个示例。这里可以回看每一步。")}</p>${link(t("选择示例"), "examples")}</div></div>`
        : ""))
  );
}
const firstGoal = () => !state.goals.some((g) => g.author === "human");
const connectionsButton = () =>
  state.connections
    ? `<button type="button" data-cmd="connections" class="ghost" aria-label="${connectionTitle(lang)}" title="${connectionTitle(lang)}">${ic("key", 18)}</button>`
    : "";
function home() {
  return `<section class="hero" data-mode="${root.status}">
  ${artwork()}
  <div id="expression" role="status" hidden></div>
  <button id="talk-open" data-cmd="talk" aria-expanded="false" aria-controls="island-chat">${ic("chat", 22)}<span></span></button>
  <section id="island-chat" class="panel" aria-label="${t("对话")}" hidden>
    <div class="between"><div class="speaker"><img src="art/avatar.svg" alt="">Mimico <button type="button" class="ghost" id="chat-status" aria-haspopup="dialog" title="${titles.schedule}" data-cmd="statusmenu"></button></div>
    <div class="actions">${connectionsButton()}<a class="ghost" href="#chat" aria-label="${t("完整对话")}" title="${t("完整对话")}">${ic("goto", 18)}</a>${btn(t("关闭"), "talk", "ghost", "x")}</div></div>
    ${planButton()}
    <div id="transcript" class="list" role="log"></div>
    ${firstGoal() ? ideaCards(lang) : ""}
    <form id="intention">
      <div class="image-tray" hidden></div>
      <textarea required id="direction" maxlength="16000" rows="2"></textarea>
      <div class="between"><div class="composer-modes">${btn(t("对话"), "compose:chat", "tiny", "chat")}${btn(t("新建目标"), "compose:goal", "tiny", "goals")}</div>
      <div class="send-actions">${attachmentButton(ic)}<button class="primary send" title="${t("发送")}" aria-label="${t("发送")}">${ic("arrow", 19)}</button></div></div>
    </form>
    <div class="model-note" ${state.model ? "hidden" : ""}>${link(t("配置模型"), "settings")}${link(t("试试示例"), "examples")}</div>
  </section>
 </section>`;
}
let composing = "chat",
  openChat = false,
  readContact = "";
// Share the lead agent's draft across both chat surfaces. A different
// recipient or the goal composer must never inherit those attachments.
const drafts = { chat: { text: "", files: [] }, goal: { text: "", files: [] } };
const agentDrafts = new Map([["root", drafts.chat]]);
function chatDraft(recipient) {
  if (!agentDrafts.has(recipient)) agentDrafts.set(recipient, { text: "", files: [] });
  return agentDrafts.get(recipient);
}
function bindComposer(field, draft, recipient) {
  field.value = draft.text;
  field.oninput = () => {
    if (draft.text !== field.value) draft.client_id = undefined;
    draft.text = field.value;
  };
  bindImages(field.form, draft, agent(recipient), draft === drafts.goal, { toast, modal, ic });
}
try {
  readContact = localStorage.getItem("mimico.readContact") || "";
} catch {}
function markRead() {
  if (!state.contact || readContact === String(state.contact.ts)) return;
  readContact = String(state.contact.ts);
  try {
    localStorage.setItem("mimico.readContact", readContact);
  } catch {}
}
// Both chat surfaces use the same in-memory sends and server receipts.
async function sendChat(field, recipient) {
  const draft = chatDraft(recipient);
  const { files } = draft;
  const text = field.value;
  if (!text.trim() && !files.length) return;
  // Reuse the ID for an unchanged retry after a lost response.
  const attachment = files.length
    ? { files, client_id: draft.client_id ?? submissionId() }
    : undefined;
  const message = outbox.add(recipient, text, state.events, attachment);
  draft.text = "";
  draft.files = [];
  draft.client_id = undefined;
  bindComposer(field, draft, recipient);
  updateConversation(true);
  try {
    const ack = files.length
      ? await api("chat", await imagePayload(recipient, "feedback", text, files, message.client_id))
      : await api("action/feedback", { agent: recipient, text });
    if (!Number.isSafeInteger(ack?.event_id)) throw Error(t("未确认送达"));
    message.id = ack.event_id;
    message.delivery = "";
  } catch (err) {
    // A lost response doesn't prove the server rejected the request.
    // Never repeat it automatically or overwrite a newer draft.
    message.delivery = "unconfirmed";
    toast(err.message);
  }
  updateConversation();
  refresh();
}

function showExpression(panel, event) {
  panel.replaceChildren();
  panel.hidden = !event;
  if (!event) return;
  if (event.frames?.length) {
    const sprite = document.createElement("span");
    sprite.className = "pixel-loop";
    const count = event.frames.length;
    sprite.style.setProperty("--frames", count);
    const canvas = document.createElement("canvas");
    canvas.width = 12 * count;
    canvas.height = 12;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#c5ff58";
    event.frames.forEach((bits, n) => {
      for (let row = 0; row < 12; row++) {
        const line = parseInt(bits.slice(row * 3, row * 3 + 3), 16);
        for (let x = 0; x < 12; x++)
          if (line & (2048 >> x)) ctx.fillRect(n * 12 + x, row, 1, 1);
      }
    });
    sprite.append(canvas);
    panel.append(sprite);
  }
  const line = document.createElement("span");
  line.textContent = event.text;
  panel.append(line);
}
function updateHome() {
  const hero = $(".hero");
  if (!hero) return;
  hero.dataset.mode = root.status;
  const sprite = $(".bean");
  const resting = ["sleeping", "paused"].includes(root.status);
  sprite.setAttribute("src", resting ? "art/rest.svg" : "art/avatar.svg");
  $(".state-glyph").textContent =
    { sleeping: "z ᶻ", paused: "Ⅱ", running: "•••", queued: "•••", error: "!" }[
      root.status
    ] || "";
  const island = $(".island"),
    markers = islandMarkers(state, { esc, statuses });
  if (island.innerHTML !== markers) island.innerHTML = markers;
  const expr = $("#expression"),
    live =
      !resting && !["error", "stopped"].includes(root.status)
        ? state.expression
        : null;
  if (expr.dataset.event !== String(live?.id)) {
    expr.dataset.event = String(live?.id);
    showExpression(expr, live);
  }
  const cards = $("#island-chat .goal-ideas");
  if (cards) {
    cards.hidden = composing !== "goal" || !firstGoal();
    $("#transcript").hidden = !cards.hidden;
  }
  $("#island-chat .model-note").hidden = !!state.model;
  if (openChat) updateConversation();
  if (openChat && !document.hidden) markRead();
  const requests = pendingConnections(state).length;
  const pending = state.contact && readContact !== String(state.contact.ts);
  $("#talk-open").classList.toggle("has-message", !!(requests || pending));
  $("#talk-open span").textContent = requests
    ? pendingLabel
    : pending
      ? t("Mimico 给你发了消息")
      : t("和 Mimico 对话");
  $("#chat-status").innerHTML = badge(root.status);
  if (openChat) updatePlanButton();
}
function mode(value) {
  const field = $("#direction");
  if (field.readOnly) return;
  composing = value;
  bindComposer(field, drafts[composing], "root");
  updateHome();
  field.maxLength = composing === "chat" ? 16000 : 3000;
  field.placeholder =
    composing === "chat"
      ? t("给 Mimico 发消息…")
      : t("描述你的长期目标或想探索的问题…");
  field.setAttribute(
    "aria-label",
    composing === "chat" ? t("消息") : t("新目标"),
  );
  document
    .querySelectorAll(".composer-modes button")
    .forEach((b) =>
      b.setAttribute(
        "aria-pressed",
        String(b.dataset.cmd === "compose:" + composing),
      ),
    );
}
function toggleChat(on = !openChat) {
  openChat = on;
  $("#island-chat").hidden = !on;
  $("#talk-open").hidden = on;
  $("#talk-open").setAttribute("aria-expanded", String(on));
  updateHome();
  if (on) {
    $("#transcript").scrollTop = $("#transcript").scrollHeight;
    $("#direction").focus({ preventScroll: true });
  } else $("#talk-open").focus({ preventScroll: true });
}
// A language change reloads the translations. Keep only the in-progress
// composer across that navigation, then remove the transient copy.
const pendingDraft = () => "mimico.switchingLanguage." + (state.user?.id || "local");
function bindHome() {
  fitChat();
  const transcript = $("#transcript");
  transcript.onscroll = () => {
    followChat =
      transcript.scrollHeight - transcript.scrollTop - transcript.clientHeight <
      36;
  };
  try {
    const saved = sessionStorage.getItem(pendingDraft());
    sessionStorage.removeItem(pendingDraft());
    if (saved) {
      const item = JSON.parse(saved);
      composing = item.mode === "goal" ? "goal" : "chat";
      openChat = item.open === true;
      for (const key of ["chat", "goal"])
        if (typeof item[key] === "string") drafts[key].text = item[key];
    }
  } catch {
    /* Session storage can be unavailable. */
  }
  const form = $("#intention"),
    field = $("#direction");
  mode(composing);
  if ($("#island-chat .goal-ideas")) bindIdeas($("#island-chat"), field, lang);
  field.onkeydown = (e) => {
    if (
      e.key === "Enter" &&
      !e.shiftKey &&
      !e.isComposing &&
      e.keyCode !== 229
    ) {
      e.preventDefault();
      form.requestSubmit();
    }
  };
  form.onsubmit = async (e) => {
    e.preventDefault();
    if (field.readOnly) return;
    if (composing === "chat") return sendChat(field, "root");
    if (!field.value.trim()) return toast(t("请为目标添加文字说明。"));
    const { files } = drafts.goal;
    field.readOnly = true;
    try {
      if (files.length) {
        drafts.goal.client_id ??= submissionId();
        const payload = await imagePayload("root", "goal", field.value, files, drafts.goal.client_id);
        await api("chat", payload);
      } else await api("action/goal", { text: field.value });
      drafts.goal.text = "";
      drafts.goal.files = [];
      drafts.goal.client_id = undefined;
      if (composing === "goal") bindComposer(field, drafts.goal, "root");
      toast(
        root.status === "paused"
          ? t("目标已保存，继续工作后会处理")
          : t("目标已交给 Mimico"),
      );
      await refresh(true);
      if ($("#transcript"))
        $("#transcript").scrollTop = $("#transcript").scrollHeight;
    } catch (e) {
      toast(e.message);
    } finally {
      field.readOnly = false;
    }
  };
  if (openChat) toggleChat(true);
  else updateHome();
}
function activity() {
  activities = stories(state);
  return (
    toolbar(
      hint(t("选择一段活动，查看主脑采取的行动与结果。")),
      link(t("全部记录"), "log"),
    ) +
    (player ? playerShell() : "") +
    '<div id="progress">' +
    recent() +
    "</div>"
  );
}
function playerShell() {
  const { run, step } = player;
  return `<div class="player">
 <div class="between"><strong>${ic("clock", 16)} ${t("过程回放")}</strong>${btn(t("回到此刻"), "exitplay", "glass", "x")}</div>
 <div id="frame"></div>
 <div class="playbar"><button class="ghost" data-cmd="playpause" aria-label="${t("播放或暂停")}"></button>
 <input aria-label="${t("回放进度")}" type="range" min="0" max="${run.steps.length - 1}" value="${step}">
 <span id="fraction"></span><button class="ghost" aria-label="${t("上一步")}" data-cmd="seek:-1">${ic("prev", 16)}</button><button class="ghost" aria-label="${t("下一步")}" data-cmd="seek:1">${ic("next", 16)}</button></div>
 </div>`;
}
function pauseReplay() {
  clearTimeout(autoPlay);
  if (player) player.playing = false;
}
function showFrame() {
  clearTimeout(autoPlay);
  if (!player || !$("#frame")) return;
  const { run, step, playing } = player;
  const item = run.steps[step],
    last = step === run.steps.length - 1;
  const range = $(".playbar input");
  range.value = step;
  range.oninput = () => {
    pauseReplay();
    player.step = Number(range.value);
    showFrame();
  };
  if (last) pauseReplay();
  $('[data-cmd="playpause"]').innerHTML = ic(
    player.playing ? "pause" : "play",
    17,
  );
  $("#fraction").textContent = step + 1 + " / " + run.steps.length;

  const frame = $("#frame");
  frame.innerHTML = `<div class="meta"><span>${fmt(item.ts)}</span><span>${esc(run.entry?.name)}</span></div>
 <h2>${esc(stepName(item))}</h2><p></p><div class="quick">${btn(t("详情"), "event:" + item.id, "glass", "goto")}${btn(t("针对这一步反馈"), "remark:" + item.id, "glass", "feedback")}</div>`;
  const copy = frame.querySelector("p");
  copy.textContent = stepText(item);
  if (["call", "tool", "warning", "retry", "expression"].includes(item.kind))
    api("events/" + item.id)
      .then((v) => {
        if (item.kind === "expression") {
          const expr = document.createElement("div");
          expr.className = "replay-expression";
          showExpression(expr, {
            text: v.text,
            frames: JSON.parse(v.detail || "null")?.frames,
          });
          copy.replaceChildren(expr);
        } else copy.textContent = stepText(item, JSON.parse(v.detail || "null"));
      })
      .catch(() => {});
  if (playing && !last)
    autoPlay = setTimeout(() => {
      if (player) {
        player.step++;
        showFrame();
      }
    }, 3000);
}
function goReplay(run) {
  pauseReplay();
  player = { run, step: 0, playing: true };
  window.scrollTo(0, 0);
  render();
}

function eventText(e) {
  if (e.kind === "error" || e.kind === "interrupted") return systemText(e.text);
  if (["goal", "wake", "release", "restore"].includes(e.kind))
    return stepText(e);
  return e.text;
}
function eventList(rows) {
  return `<div class="timeline">${
    rows
      .map((e) => {
        const [name, icon, tone] = kinds[e.kind] || [e.kind, "log"];
        return `<div class="event" role="button" tabindex="0" data-cmd="event:${e.id}">${box(icon, tone)}<div class="grow"><div class="between"><strong>${esc(name)} · ${esc(e.account || agent(e.agent)?.name || e.agent)}</strong><small>${fmt(e.ts)}</small></div><p class="cut">${esc(eventText(e))}</p></div></div>`;
      })
      .join("") || empty("log", t("暂无事件"), t("运行记录会显示在这里"))
  }</div>`;
}
const agent = (id) => state.agents.find((a) => a.id === id);
const tabs = (items, value, cmd = "filter") =>
  `<div class="tabs">${Object.entries(items)
    .map(([k, v]) => btn(v, cmd + ":" + k, k === value ? "active" : ""))
    .join("")}</div>`;
function goalRows(rows) {
  return (
    rows
      .map(
        (g) =>
          `<div class="row" role="button" tabindex="0" data-cmd="goalitem:${g.id}">${box(g.status === "done" ? "check" : "goals", color(g.status))}<div class="grow"><div class="clamp">${esc(g.title)}</div><small>${g.author === "human" ? t("人类") : "Mimico"} · ${fmt(g.ts)}</small></div>${badge(g.status)}</div>`,
      )
      .join("") ||
    empty(
      "goals",
      t("暂无目标"),
      t("给主脑一个值得持续探索的问题。"),
      '<div class="actions">' +
        btn(t("新建目标"), "goal", "tiny", "plus") +
        (member() ? "" : btn(t("运行示例"), "page:examples", "tiny", "play")) +
        "</div>",
    )
  );
}
function controls(a) {
  if (member() || ["stopped", "cancelling"].includes(a.status)) return "";
  return (
    (a.job
      ? ""
      : a.status === "paused"
        ? btn(t("继续"), "resume:" + a.id, "", "play")
        : btn(t("暂停"), "pause:" + a.id, "", "pause") +
          (!["running", "queued"].includes(a.status)
            ? btn(t("唤醒"), "wake:" + a.id, "", "zap")
            : "")) +
    (a.parent
      ? btn(a.job ? t("请求取消") : t("停止"), "stop:" + a.id, "danger")
      : "")
  );
}

function applications(example = false) {
  const apps = example
    ? state.examples
    : assets.filter((a) => a.kind === "app");
  return (
    toolbar(
      hint(example
        ? t("用模拟数据体验一次完整的任务。")
        : t("打开看板查看进展，或告诉 Mimico 你还想看什么。")),
      example
        ? link(t("已添加的看板"), "board")
        : link(t("示例库"), "examples") +
            btn(t("让 Mimico 搭建"), "buildboard", "primary", "plus"),
    ) +
    `<div class="grid">${apps
      .map((a) => {
        const name = example ? a.id : a.example_id,
          spec = state.examples.find((x) => x.id === name),
          installed = example
            ? assets.find((x) => x.kind === "app" && x.example_id === name)
            : a;
        const cover = installed
          ? boardLink(installed.id, t("打开") + " " + a.title, "cover", covers(spec))
          : `<button class="cover" data-cmd="example:${esc(name)}" aria-label="${t("添加")} ${esc(a.title)}">${covers(spec)}</button>`;
        const action = installed
          ? boardLink(installed.id, t("打开看板"), example ? "btn ghost" : "btn primary")
          : btn(t("添加看板"), "example:" + name, "ghost", "plus");
        return `<article class="card appcard">${cover}<div class="pad"><div class="between"><h2>${esc(a.title)}</h2>${spec ? mono(t("模拟数据")) : ""}</div>
 <p class="sub clamp">${esc(spec?.description || a.description)}</p>
 <div class="actions">${example ? btn(t("运行示例"), "workflow:" + name, "primary", "play") : ""}${action}${spec ? btn(t("作为目标"), "goal:" + name, "tiny") : ""}</div></div></article>`;
      })
      .join("")}</div>` +
    (!apps.length
      ? empty(
          "board",
          t("还没有看板"),
          member() ? t("打开看板查看进展，或告诉 Mimico 你还想看什么。") : t("先通过示例了解看板能做什么。"),
          link(t("打开示例库"), "examples"),
        )
      : "") +
    (!example
      ? `<div class="spaced">${btn(t("手动编写看板"), "newapp", "tiny", "code")}</div>`
      : "")
  );
}

const boardChecks = new Map();
function watchBoard() {
  const panel = $("#board-note");
  if (!panel) return;
  const board = state.assets.find((a) => a.id === frameVersion);
  if (!board) return;
  const active = assets.find((a) => a.kind === "app" && a.name === board.name);
  const last = boardChecks.get(frameVersion);
  let label = "",
    text = "";
  if (last) {
    // Only show later output from the root after its next wake. If more
    // requests arrived, present the result as recent activity, not a reply.
    const next = state.events
      .filter((e) => e.agent === "root" && e.id > last)
      .reverse();
    const wake = next.find((e) => e.kind === "wake");
    const result =
      wake &&
      next.find((e) => e.id > wake.id && ["answer", "error"].includes(e.kind));
    label = result
      ? result.kind === "error"
        ? t("运行中断")
        : t("Mimico 的后续进展")
      : root.status === "paused"
        ? t("已收到，继续工作后处理")
        : next.length >= 119
          ? t("已送达，可在记录中查看")
          : wake
            ? t("Mimico 正在处理")
            : t("已送达，等待处理");
    if (result) text = result.text;
  }
  panel.querySelector(".updates").innerHTML =
    `${active && active.id !== frameVersion ? boardLink(active.id, t("打开新版看板")) : ""}${label ? `<strong>${label}</strong><span>${esc(text)}</span>` : ""}`;
}
function bindBoard(a) {
  const panel = $("#board-note");
  watchBoard();
  panel.onsubmit = async (ev) => {
    ev.preventDefault();
    const input = panel.querySelector("input"),
      button = panel.querySelector(".send");
    if (!input.value.trim() || button.disabled) return;
    button.disabled = true;
    try {
      const result = await api("action/feedback", {
        text: t(
          "关于看板「{0}」（{1}，v{2}），{3}",
          assets.find((item) => item.id === a.id)?.title || a.title,
          a.name,
          a.id,
          input.value,
        ),
      });
      boardChecks.set(a.id, result.event_id);
      panel.querySelector(".citation").hidden = true;
      input.value = "";
      await refresh(true);
      watchBoard();
    } catch (err) {
      toast(err.message);
    } finally {
      button.disabled = false;
    }
  };
}

function agents() {
  const dev = state.relay.devices;
  return (
    toolbar(
      hint(t("主脑可自行创建、唤醒和管理子智能体。")),
      btn(t("创建智能体"), "spawn", "primary", "plus"),
    ) +
    '<div class="list"><div class="card">' +
    head(
      "agents",
      mono(
        state.agents.filter((a) => !a.sample && a.status !== "stopped").length +
          " / " +
          state.max_agents,
      ),
      t("组织与运行状态"),
    ) +
    state.agents
      .map(
        (a) =>
          `<div class="row" role="button" tabindex="0" data-cmd="agent:${a.id}">${a.parent ? box(a.sample || ["native", "dsh"].includes(a.runtime) ? "agents" : "device", "cyan") : '<img width="40" src="art/avatar.svg">'}<div class="grow"><h3>${esc(a.name)} <small>${a.parent ? "← " + esc(agent(a.parent)?.name) : t("根智能体")}</small></h3><p class="sub cut">${esc(a.parent ? a.task : t("自主调度、环境交互与长期记忆"))}</p><small>${esc(runtimeLabel(a.runtime))} · ${a.wakes} ${t("次唤醒 ·")} ${a.turns} ${t("轮推理")}</small></div>${badge(a.status)}${ic("next", 14)}</div>`,
      )
      .join("") +
    '</div><div class="card">' +
    head(
      "device",
      mono(state.relay.enabled ? t("已配置") : t("未配置")),
      t("外部设备"),
    ) +
    (dev
      .map(
        (d) =>
          `<div class="row">${box("device")}<div class="grow">${esc(d.name)}<div class="sub">${esc(d.runtimes.join(" / "))} ${t("· 最近心跳")} ${fmt(d.last_seen)}</div></div>${badge(d.status)}</div>`,
      )
      .join("") ||
      empty(
        "device",
        t("暂无外部设备"),
        t("连接 Codex 或 Claude Code 执行端后可查看心跳和任务状态。"),
        btn(t("查看接入方法"), "devices", "tiny"),
      )) +
    '</div><div class="card">' +
    head("log", "", t("外部任务")) +
    (state.relay.jobs
      .map(
        (j) =>
          `<div class="row"><div class="grow"><strong>${esc(j.runtime)} · ${esc(j.device_id || t("未分配"))}</strong><p>${esc(j.task)}</p><small>${esc(j.result || (j.status === "cancelled" ? t("取消已确认") : j.cancel_requested ? t("已请求取消，等待设备确认") : j.status === "unknown" ? t("连接中断，等待原设备对账") : t("等待执行回执")))}</small></div>${badge(j.status)}</div>`,
      )
      .join("") || `<div class="pad muted">${t("尚未派发外部任务")}</div>`) +
    "</div></div>"
  );
}
function assetRow(a) {
  return `<div class="row" role="button" tabindex="0" data-cmd="version:${a.id}">${box(a.kind === "runtime" ? "code" : a.kind === "tool" ? "tools" : "board")}<div class="grow"><h3 class="cut">${esc(a.title)}</h3><small>${esc(a.name)} · v${a.id} · ${esc(agent(a.owner)?.name)}</small></div>${mono(a.active ? t("当前版本") : t("历史版本"))}${ic("next", 14)}</div>`;
}
function tools() {
  const dsh = root.runtime === "dsh";
  const connections = state.tool_connections || [];
  return (
    toolbar(
      tabs({
        "": t("全部"),
        tool: t("自建工具"),
        app: t("业务应用"),
        ...(dsh ? {} : { runtime: t("运行程序") }),
        history: t("历史版本"),
      }, filter),
      btn(t("新建工具"), "newtool", "primary", "plus"),
    ) +
    '<div class="list"><div class="card">' +
    ((filter === "history" ? state.assets : assets)
      .filter((a) => !dsh || a.kind !== "runtime")
      .filter((a) => filter === "history" || !filter || a.kind === filter)
      .map(assetRow)
      .join("") ||
      empty(
        "tools",
        t("暂无对应版本"),
        t("工具可以由主脑自行开发，也可以手动添加。"),
      )) +
    '</div><div class="card">' +
    head("device", "", t("外部接口")) +
    (connections.map((c) => connectionCard(c, { btn, esc, ic })).join("") +
      state.environment
        .filter((a) => !connections.some((c) => c.name === a.name))
        .map(
          (a) =>
            `<div class="row"><div>${esc(a.name)}<p class="sub">${esc(a.description)}</p></div></div>`,
        )
        .join("") ||
      `<p class="pad muted">${t("尚未接入外部接口。你仍可使用自建工具和看板。")}</p>`) +
    "</div></div>"
  );
}
function personOptions() {
  return Object.fromEntries(
    state.agents
      .filter((a) => !a.sample && a.status !== "stopped")
      .map((a) => [a.id, a.name]),
  );
}
function brain() {
  const internal = state.agents.filter((a) => a.runtime === root.runtime);
  const a = internal.find((entry) => entry.id === tabAgent) || root;
  const dsh = a.runtime === "dsh";
  const version = !dsh && assets.find((v) => v.name === "runtime-" + a.id);
  return (
    toolbar(
      tabs(Object.fromEntries(internal.map((a) => [a.id, a.name])), a.id, "brain"),
      dsh
        ? mono("DeepSeek Harness")
        : btn(t("查看上下文"), "context:" + a.id, "primary", "brain"),
    ) +
    `<div class="list"><div class="card">${head("brain", badge(a.status), a.name)}
 <div class="pad list"><div class="between">${dsh ? "" : `<div><small>${t("上下文编辑")}</small><h3>${a.edits} ${t("次")}</h3></div>`}<div><small>${t("唤醒次数")}</small><h3>${a.wakes}</h3></div><div><small>${t("模型调用")}</small><h3>${a.turns}</h3></div></div>
 <pre>${esc(a.task)}</pre><p class="sub">${a.due ? t("下次唤醒 ") + fmt(a.due) + " · " + esc(alarmReason(a.reason)) : t("暂无闹钟，收到人类反馈时立即唤醒。")}</p><div class="actions">${controls(a)}${btn(t("发送反馈"), "feedback:" + a.id, "", "feedback")}</div></div>
 ${dsh ? dshDetails() : version ? assetRow(version) : ""}</div><div class="card">${head("log", "", t("演化记录"))}${eventList(state.events.filter((v) => v.agent === a.id && ["edit", "release", "restore", "spawn", "share"].includes(v.kind)))}</div></div>`
  );
}
function goalAuthor(e) {
  // Older consoles omit the actor. A goal's creator can be used for the
  // original submission only, never for a later pause or completion.
  return (
    e.author ??
    state.goals.find((g) => e.text === `目标 #${g.id} · ${g.title}`)?.author
  );
}
function bubble(e, key) {
  const node = document.createElement("div");
  node.className = "bubble";
  node.dataset.key = key;
  const author = e.kind === "goal" ? goalAuthor(e) : null;
  let label = agent(e.agent)?.name || e.agent;
  if (e.kind === "feedback" || author === "human") {
    const own = !state.user || e.delivery || e.account === state.user.username;
    if (own) node.classList.add("mine");
    label = own ? t("你") : e.account || t("人类");
  } else if (e.kind === "error") {
    node.classList.add("system", "error");
    label = t("错误");
  } else if (e.kind === "goal" && author !== "root") {
    node.classList.add("system");
    label = t("目标");
  } else if (e.kind === "contact") node.classList.add("contact");
  const meta = document.createElement("small");
  const speaker = document.createElement("strong");
  speaker.textContent = label;
  meta.append(speaker, " · " + fmt(e.ts));
  if (e.delivery) {
    node.dataset.delivery = e.delivery;
    meta.append(
      " · " + (e.delivery === "sending" ? t("发送中…") : t("未确认送达")),
    );
    if (e.delivery === "unconfirmed")
      meta.insertAdjacentHTML(
        "beforeend",
        btn(t("重新编辑"), "edit-message:" + e.key, "ghost tiny"),
      );
  }
  const body = document.createElement("div");
  if (e.kind === "answer" || e.kind === "contact") {
    body.className = "markdown";
    body.innerHTML = renderMarkdown(e.text);
  } else body.textContent = eventText(e);
  node.append(meta, body);
  appendImages(node, e, modal);
  return node;
}

function updateConversation(scroll = false) {
  const home = route === "home";
  const log = home ? $("#transcript") : route === "chat" && $("#talk");
  if (!log) return;
  const recipient = home ? "root" : chatAgent;
  const atEnd =
    scroll ||
    (home
      ? log.scrollHeight - log.scrollTop - log.clientHeight < 36
      : window.innerHeight + scrollY >= document.body.scrollHeight - 80);
  const events = state.events
    .filter(
      (e) =>
        ["feedback", "goal", "answer", "contact", "error"].includes(e.kind) &&
        e.agent === recipient,
    )
    .reverse();
  const contact = state.contact;
  if (
    contact &&
    recipient === "root" &&
    !events.some((e) => e.id === contact.id)
  )
    events.unshift({ ...contact, kind: "contact" });
  events.push(
    ...outbox.visible(state.events).filter((m) => m.agent === recipient),
  );
  if (recipient === "root")
    for (const connection of pendingConnections(state))
      events.push({ connection });
  if (!events.length) {
    watchPreviews();
    if (!log.querySelector(".empty"))
      log.innerHTML = empty(
        "chat",
        t("开始对话"),
        t("无需选择反馈类型，智能体会直接收到你的原话。"),
      );
    return;
  }
  // Retain existing bubbles, including selection and table scroll positions,
  // when polling only changes the agent status or appends another message.
  const previous = new Map(Array.from(log.children, (n) => [n.dataset.key, n]));
  events.forEach((e, index) => {
    const key = e.connection
      ? "connection-" + e.connection.name + "-" + e.connection.revision
      : e.key
        ? "local-" + e.key + "-" + e.delivery
        : String(e.id);
    let node = previous.get(key);
    if (!node && e.connection) {
      node = document.createElement("div");
      node.dataset.key = key;
      node.innerHTML = connectionCard(e.connection, { btn, esc, ic }, true);
    }
    node ||= bubble(e, key);
    if (node !== log.children[index])
      log.insertBefore(node, log.children[index] || null);
  });
  while (log.childElementCount > events.length) log.lastElementChild.remove();
  watchPreviews(log);
  if (atEnd) {
    if (home) log.scrollTop = log.scrollHeight;
    else window.scrollTo(0, document.body.scrollHeight);
  }
}
function chat() {
  return (
    tabs(personOptions(), chatAgent, "chat") +
    `<div id="talk" class="list" role="log"></div>
 <form id="msg" class="bottom">${planButton()}<div class="image-tray" hidden></div><textarea maxlength="16000" name="text" placeholder="${t("告诉 Mimico 你的观察、问题或建议…")}" required></textarea>
 <div class="between">${badge(agent(chatAgent)?.status || "idle")}<div class="send-actions">${connectionsButton()}${attachmentButton(ic)}<button class="primary">${ic("feedback")}${t("发送")}</button></div></div></form>`
  );
}

// Some phones overlay the keyboard instead of resizing the layout viewport.
let followChat = true;
function fitChat() {
  const viewport = window.visualViewport;
  const chat = $("#island-chat");
  const height =
    viewport && viewport.scale === 1 ? viewport.height : innerHeight;
  const inset = Math.max(0, innerHeight - height - (viewport?.offsetTop || 0));
  const style = document.documentElement.style;
  style.setProperty("--keyboard-inset", inset + "px");
  style.setProperty("--visible-height", height + "px");
  chat?.classList.toggle("compact", height <= 540);
  if (openChat && followChat && chat) {
    const log = $("#transcript");
    log.scrollTop = log.scrollHeight;
  }
}
window.visualViewport?.addEventListener("resize", fitChat);
window.visualViewport?.addEventListener("scroll", fitChat);
fitChat();

function templateSettings() {
  return `<details class="fold"><summary>${t("初始模板 · Template")}</summary>
 <p class="sub pad">${t("初始模板决定新智能体从哪里开始。创建后，它可以继续改写自己的运行方式。")}</p>
 ${Object.entries(state.templates)
   .map(
     ([k, v]) =>
       `<div class="row"><div class="grow"><h3>${esc(v.name)}</h3><p class="sub">${esc(t(v.description))}</p></div>${mono(root.template === k ? t("主脑使用中") : k)}</div>`,
   )
   .join("")}</details>`;
}
function settings() {
  const dsh = root.runtime === "dsh";
  const modelHelp = state.connections
    ? t(
        "在连接服务中填写 API 根地址、模型 ID 和密钥。由服务器管理的模型需在服务器上修改。",
      )
    : dsh
      ? t(
          "在服务器上设置 MIMICO_MODEL、OPENAI_BASE_URL 和 OPENAI_API_KEY，然后重启服务。",
        )
      : t(
          "在服务器上设置 MIMICO_MODEL、OPENAI_BASE_URL、OPENAI_API_KEY，或用 MIMICO_GGUF 指定本地 Qwen3 文件。修改后重启服务即可生效。",
        );
  const info = (items) =>
    items
      .map(([k, v]) => `<div class="row between">${esc(k)}${mono(v)}</div>`)
      .join("");
  return (
    `<div class="list"><div class="card">${info([
      [t("模型"), state.model || t("未配置")],
      [t("运行状态"), statusNow()],
    ])}
 ${state.connections ? `<div class="row">${btn(connectionTitle(lang), "connections", "tiny", "key")}</div>` : ""}
 ${startLink()}<details class="fold"><summary>${t("模型接入说明")}</summary>
 <p class="pad sub">${modelHelp}</p></details>
 <div class="row">${btn(t("连接外部设备"), "devices", "tiny", "device")}</div></div>
 <details id="advanced-settings" class="card fold"><summary>${t("高级设置")}</summary>
 ${info([
   [
     t("代码隔离"),
     dsh
       ? "Docker · DSH"
       : state.sandbox
         ? t("Bubblewrap · 就绪")
         : t("不可用"),
   ],
   ...(dsh
     ? []
     : [["DeepSeek Harness", state.harness ? t("可用") : t("未启用")]]),
   [t("设备接入"), state.relay.enabled ? t("已配置") : t("未配置")],
   [t("单次活动轮数上限"), state.max_turns],
   [t("智能体数量上限"), state.max_agents],
   [
     t("已用 Tokens"),
     state.agents.reduce((v, a) => v + a.cost, 0).toLocaleString(locale),
   ],
 ])}
 ${dsh ? dshDetails() : templateSettings()}</details>
 <p class="sub">An Agent That Builds Itself. &nbsp; How far can an agent go if it can continuously rewrite itself?</p></div>`
  );
}

let more = [];
function render() {
  if (!canOpen(route)) {
    location.replace("#home");
    return;
  }
  nav();
  if (route === "board" && boardId()) {
    if (frameVersion !== boardId()) showBoard(boardId());
    return;
  }
  const pages = {
    home,
    activity,
    schedule: () => `<div class="plan-page">
      <div class="card pad">${schedulePanel()}</div>
      <div class="between">${link(t("最近进展"), "activity")}${link(t("时间线"), "log")}</div>
    </div>`,
    agents,
    board: () => applications(),
    examples: () => applications(true),
    goals: () =>
      toolbar(
        tabs({
          "": t("全部"),
          active: t("进行中"),
          paused: t("已暂停"),
          done: t("已完成"),
        }, filter),
        newGoal,
      ) +
      '<div class="card">' +
      goalRows(state.goals.filter((x) => !filter || x.status === filter)) +
      "</div>",
    tools,
    brain,
    log: () =>
      tabs(
        {
          "": t("全部"),
          wake: t("唤醒"),
          feedback: t("人类反馈"),
          answer: t("回复"),
          call: t("调用"),
          tool: t("回执"),
          release: t("版本"),
          error: t("异常"),
        },
        filter,
      ) +
      '<div class="card">' +
      eventList(
        [...state.events, ...more].filter((e) => !filter || e.kind === filter),
      ) +
      "</div>" +
      (state.events.length === 120
        ? '<div class="spaced">' + btn(t("加载更早记录"), "more") + "</div>"
        : ""),
    chat,
    settings,
  };
  const open = [...document.querySelectorAll("#view details[open]")].map(
    (el) => el.querySelector("summary").textContent,
  );
  $("#view").innerHTML = pages[route]();
  if (route === "home") bindHome();
  if (route === "activity" && player) showFrame();
  if (route === "chat" && chatAgent === "root" && !document.hidden) markRead();
  document.querySelectorAll("#view details").forEach((el) => {
    if (open.includes(el.querySelector("summary").textContent)) el.open = true;
  });
  document.title = titles[route] + " · Mimico";
  if (route === "chat") {
    bindComposer($("#msg textarea"), chatDraft(chatAgent), chatAgent);
    $("#msg").onsubmit = (e) => {
      e.preventDefault();
      sendChat($("#msg textarea"), chatAgent);
    };
    updatePlanButton();
    updateConversation(true);
  }
}
let seq = 0,
  applied = 0;
async function refresh(force = false) {
  const id = ++seq;
  let s;
  try {
    s = await api("state");
  } catch (e) {
    if (id !== seq) return;
    $("#network").textContent = t("已断开");
    fingerprint = "";
    return;
  }
  // A slow successful request still counts until a newer response arrives.
  if (id <= applied) return;
  applied = id;
  if (state && (state.user?.id !== s.user?.id || state.user?.role !== s.user?.role)) {
    location.reload();
    return;
  }
  const f = JSON.stringify({ ...s, time: null });
  // Even if the rest of the snapshot is unchanged, an alarm may just be due.
  if (!force && f === fingerprint &&
      !plan?.upcoming.some((item) => !item.ready && item.due <= s.time)) return;
  const watching = $("[data-follow]")?.dataset.follow;
  const watched = (x) =>
    watching?.startsWith("agent:")
      ? x.agents.find((a) => "agent:" + a.id === watching)
      : x.goals.find((g) => "goalitem:" + g.id === watching);
  const changed =
    watching && JSON.stringify(watched(state)) !== JSON.stringify(watched(s));
  $("#network").textContent = "";
  fingerprint = f;
  if (
    !state &&
    s.start_page &&
    !location.hash &&
    !s.goals.length &&
    !s.agents[0].wakes
  ) {
    try {
      if (!localStorage.getItem("mimico.visited")) {
        location.replace(s.start_page);
        return;
      }
    } catch {
      /* No storage: the menu always offers the guide. */
    }
  }
  state = localizedState(s);
  const previousStatus = root?.status;
  root = s.agents[0];
  plan = schedule(state);
  if ($("#live-plan")) {
    $("#live-plan").innerHTML = schedulePanel();
    if (previousStatus !== root.status) $("#lead-controls").innerHTML = leadControls();
  }
  assets = s.assets.filter((a) => a.active);
  const directory = $("[data-island]");
  if (directory) {
    const content = islandDirectory(s, directory.dataset.island, {
      esc,
      badge,
      btn,
      ic,
      boardLink,
    });
    if (directory.innerHTML !== content) {
      const focus = document.activeElement?.dataset.cmd;
      const expanded = [...directory.querySelectorAll("details")].map(
        (el) => el.open,
      );
      const top = dlg.scrollTop;
      directory.innerHTML = content;
      directory
        .querySelectorAll("details")
        .forEach((el, i) => (el.open = expanded[i]));
      if (focus)
        directory
          .querySelector(`[data-cmd="${CSS.escape(focus)}"]`)
          ?.focus({ preventScroll: true });
      dlg.scrollTop = top;
    }
  }
  watchBoard();
  if (changed && !force) {
    const scroll = dlg.scrollTop;
    execute(watching).catch((err) => toast(err.message));
    dlg.scrollTop = scroll;
  }
  if (route === "home" && $("#island-chat")) {
    nav();
    updateHome();
    return;
  }
  if (route === "chat" && $("#talk") && !force) {
    if (chatAgent === "root" && !document.hidden) markRead();
    updatePlanButton();
    updateConversation();
    $("#msg .badge").outerHTML = badge(agent(chatAgent)?.status || "idle");
  } else if (route === "activity" && player && !force) {
    activities = stories(state);
    $("#progress").innerHTML = recent();
  } else render();
}
const openService = (initial) =>
  openConnections(
    lang,
    async (message) => {
      await refresh();
      if (message) toast(message);
    },
    { initial },
  );
async function navigate() {
  watchPreviews();
  navigation.dismiss();
  close();
  openChat = false;
  frameVersion = null;
  const authorization = oauthReturn();
  const service = /^#connect\/([a-z][a-z0-9_-]{0,47})$/.exec(location.hash);
  route = service ? "settings" : current();
  $("#bar").hidden = !!boardId();
  filter = "";
  more = [];
  window.scrollTo(0, 0);
  pauseReplay();
  player = null;
  if (state) render();
  else await refresh(true);
  if (authorization && route === "tools") toast(authorization);
  if (service && state?.connections && location.hash === service[0]) {
    window.history.replaceState(null, "", "#settings");
    openService(service[1] === "model" ? "model" : "service/" + service[1]);
  }
}
function localizedState(s) {
  const specs = new Map(s.examples.map((a) => [a.id, a]));
  const primary = s.agents.find((a) => a.id === "root");
  if (
    primary?.task ===
    "Follow human goals and feedback. Report outcomes truthfully."
  )
    primary.task = t("遵循人类的目标和反馈，如实汇报结果。");
  for (const a of s.assets) {
    const spec = specs.get(a.example_id);
    const local = spec && exampleText(spec.id, lang, spec);
    if (local && a.title === spec.title) a.title = local.title;
    if (a.kind === "runtime" && a.title.endsWith(" · 运行程序"))
      a.title = a.title.slice(0, -" · 运行程序".length) + " · " + t("运行程序");
  }
  for (const a of s.agents) {
    if (!a.sample) continue;
    const app = s.assets.find((v) => v.id === a.example_version);
    const spec = specs.get(app?.example_id);
    const local =
      spec && a.task === spec.goal && exampleText(spec.id, lang, spec);
    if (local) {
      a.task = local.goal;
      a.name = local.title + " · " + t("示例");
    }
  }
  s.examples = s.examples.map((item) => ({
    ...item,
    ...exampleText(item.id, lang, item),
  }));
  return s;
}
function json(v) {
  return JSON.stringify(v, null, 2);
}
function program(kind, a = {}) {
  form(
    t("发布") +
      " " +
      { app: t("业务看板"), tool: t("工具"), runtime: t("运行程序") }[kind],
    `<div class="split">${field("name", t("标识符"), a.name, "weather_tool") + field("title", t("显示名称"), a.title)}</div>` +
      field("description", t("功能与调用说明"), a.description) +
      field(
        "code",
        t("Python 后端 · stdin JSON → stdout JSON"),
        a.code ||
          'import json, sys\nreq = json.load(sys.stdin)\nprint(json.dumps({"value": 42}))',
        "",
        true,
        "code",
      ) +
      (kind === "app"
        ? field(
            "html",
            t("HTML · 可调用 await window.mimico.call({})"),
            a.html ||
              '<pre id="value"></pre><script>window.mimico.call({}).then(x=>document.getElementById("value").textContent=x.value)</script>',
            "",
            true,
            "code",
          )
        : "") +
      (kind === "runtime" ? "" : field("probe", t("试运行输入 · JSON"), "{}")) +
      `<small>${t("先在临时目录试运行，通过后切换当前版本，旧版本可恢复。")}</small>`,
    t("验证并发布"),
    (d) =>
      act(
        "install",
        { payload: { ...d, kind, probe: JSON.parse(d.probe || "{}") } },
        t("版本已发布"),
      ),
    true,
  );
}
let frameVersion;
async function showBoard(id) {
  frameVersion = id;
  const asset = state.assets.find((a) => a.id === id && a.kind === "app");
  const heading = asset?.title || t("业务看板");
  document.title = heading + " · Mimico";
  $("#view").innerHTML = `<section id="dashboard" aria-label="${esc(heading)}"><div class="loading" role="status"></div></section>`;
  const container = $("#dashboard");
  try {
    if (!asset?.active) throw Error(t("版本已变更，请重新打开看板"));
    const a = await api("version/" + id);
    if (!container.isConnected) return;
    if (!a.active || a.kind !== "app" || a.id !== id)
      throw Error(t("版本已变更，请重新打开看板"));
    launch(a, container, heading);
  } catch (err) {
    const latest = assets.find((a) => a.kind === "app" && a.name === asset?.name);
    const open = latest && latest.id !== id
      ? boardLink(latest.id, t("打开新版看板"))
      : link(t("业务看板"), "board");
    container.innerHTML = empty("board", esc(heading), esc(err.message), open);
  }
}
function launch(a, container, heading) {
  const bridge = `<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:; base-uri 'none'; form-action 'none'"><script>
 let counter=0;const pending=new Map();
 window.mimico={call(payload={}){const id=++counter;return new Promise((resolve,reject)=>{pending.set(id,{resolve,reject});parent.postMessage({id,payload},'*')})}};
 addEventListener('message',e=>{if(e.source!==parent)return;const p=pending.get(e.data.id);if(!p)return;pending.delete(e.data.id);if(e.data.error)p.reject(Error(e.data.error));else p.resolve(e.data.output)});
 // An opaque-origin iframe cannot expose its selection to the host directly.
 document.addEventListener('selectionchange',()=>{
    if(document.activeElement?.matches('input,textarea,[contenteditable]'))return;
    const selected=window.getSelection()?.toString().trim().slice(0,250);
    if(selected)parent.postMessage({selected},'*');
 });
 </script>`;
  container.innerHTML = `<iframe title="${esc(heading)}" sandbox="allow-scripts"></iframe><form id="board-note"><div class="citation" hidden><button class="tiny" type="button" data-cite><span>${t("引用到反馈")}</span><span class="cut"></span></button><button type="button" class="tiny" data-dismiss aria-label="${t("忽略选文")}">${ic("x", 15)}</button></div><div class="updates" role="status"></div>
    <div class="note-row">
    <a href="#board" class="btn ghost" aria-label="${t("业务看板")}" title="${t("业务看板")}">${ic("prev", 16)}<img src="art/avatar.svg" width="28" alt=""></a>
    <h1 class="cut" title="${esc(heading)}">${esc(heading)}</h1>
    <input required maxlength="8000" aria-label="${t("对当前看板反馈")}" placeholder="${t("写下反馈，或选中文字引用…")}"><button class="primary send" aria-label="${t("发送反馈")}">${ic("feedback", 17)}</button>
    <button type="button" data-cmd="version:${a.id}" class="ghost" aria-label="${t("看板源代码")}" title="${t("看板源代码")}">${ic("code", 18)}</button></div></form>`;
  if (member()) container.querySelector('[data-cmd^="version:"]').remove();
  bindBoard(a);
  container.querySelector("iframe").srcdoc =
    "<!doctype html>" +
    bridge +
    (a.example_id
      ? localizedExampleHtml(a.example_id, a.html, lang)
      : a.html
    ).replace(/<!doctype[^>]*>/i, "");
}
window.addEventListener("message", async (e) => {
  const target = $("#dashboard iframe")?.contentWindow;
  if (!target || target !== e.source) return;
  if (typeof e.data?.selected === "string") {
    // A frame can only suggest text. Rendering it must not send a message,
    // execute a tool, or change the draft without a host-side user action.
    const citation = $("#board-note .citation");
    const snippet = e.data.selected.slice(0, 250).replace(/\s+/g, " ").trim();
    if (!citation || !snippet) return;
    citation.querySelector(".cut").textContent = "「" + snippet + "」";
    citation.hidden = false;
    citation.querySelector("[data-dismiss]").onclick = () => {
      citation.hidden = true;
    };
    citation.querySelector("[data-cite]").onclick = () => {
      const input = $("#board-note input");
      const value = input.value + "「" + snippet + "」 ";
      if (value.length > input.maxLength)
        return toast(t("反馈太长，请先缩短文字"));
      input.value = value;
      citation.hidden = true;
      input.focus();
      input.setSelectionRange(value.length, value.length);
    };
    return;
  }
  if (!Number.isInteger(e.data?.id)) return;
  const a = assets.find((a) => a.id === frameVersion),
    id = e.data.id;
  try {
    if (!a) throw Error(t("版本已变更，请重新打开看板"));
    const r = await api("action/invoke", {
      id: a.id,
      name: a.name,
      payload: e.data.payload,
    });
    target.postMessage({ id, output: r.output }, "*");
  } catch (err) {
    target.postMessage({ id, error: err.message }, "*");
  }
});

async function execute(cmd) {
  const [k, id, extra] = cmd.split(":"),
    i = Number(id),
    a = agent(id || "root");
  if (k === "edit-message") {
    if (route === "home" && composing !== "chat") mode("chat");
    const field = route === "home" ? $("#direction") : $("#msg textarea");
    const recipient = route === "home" ? "root" : chatAgent;
    const draft = chatDraft(recipient);
    if (field.value || draft.files.length) return toast(t("请先处理当前草稿"));
    const message = outbox.edit(i);
    if (!message) return;
    draft.text = message.text;
    draft.files = message.files || [];
    draft.client_id = message.client_id;
    bindComposer(field, draft, recipient);
    field.focus();
    return updateConversation();
  }
  if (k === "connections") return openService(state.model ? "" : "model");
  if (["tool-connect", "tool-revoke", "tool-decline"].includes(k)) {
    const connection = state.tool_connections?.find((c) => c.name === id);
    return editConnection(connection, k, {
      modal,
      close,
      btn,
      esc,
      api,
      refresh,
      toast,
    });
  }
  if (k === "language") return languageMenu();
  if (k === "locale" && Object.hasOwn(languages, id)) {
    if (id === lang) return close();
    const unsent = [drafts.goal, ...agentDrafts.values()].some((d) => d.files.length)
      || outbox.visible(state.events).some((m) => m.delivery && m.files?.length);
    if (unsent && !confirm(t("切换语言会清除尚未发送的图片。继续吗？"))) return;
    try {
      if (route === "home" && (openChat || drafts.chat.text || drafts.goal.text)) {
        sessionStorage.setItem(
          pendingDraft(),
          JSON.stringify({
            chat: looksSensitive(drafts.chat.text) ? "" : drafts.chat.text,
            goal: looksSensitive(drafts.goal.text) ? "" : drafts.goal.text,
            open: openChat,
            mode: composing,
          }),
        );
      }
      localStorage.setItem(preference, id);
    } catch {
      return toast(t("语言设置无法保存"));
    }
    location.reload();
    return;
  }
  if (k === "talk") return toggleChat();
  if (k === "compose") {
    mode(id);
    $("#direction").focus();
    return;
  }
  if (k === "island") {
    return modal(
      locations[id],
      `<div data-island="${id}">${islandDirectory(state, id, { esc, badge, btn, ic, boardLink })}</div>`,
    );
  }
  if (k === "statusmenu") return rootMenu();

  if (k === "buildboard")
    return form(
      t("让 Mimico 搭建看板"),
      field(
        "text",
        t("希望通过看板看到什么？"),
        "",
        t("例如，按天展示用电量，并标出变化最大的时间段…"),
        true,
      ) +
        `<small>${t("将作为目标交给 Mimico，需要配置支持编程的模型。")}</small>`,
      t("添加目标"),
      async (d) => {
        if (!d.text.trim()) throw Error(t("请描述看板"));
        await act(
          "goal",
          { text: t("请创建并发布一张业务看板。") + d.text },
          t("已添加看板目标"),
        );
        location.hash = "goals";
      },
    );
  if (k === "remark") {
    const step = await api("events/" + i);
    const excerpt = String(stepText(step, JSON.parse(step.detail || "null"))).slice(
      0,
      400,
    );
    return form(
      t("针对这一步反馈"),
      `<div class="quote">${esc(excerpt)}</div>` +
        field(
          "text",
          t("你的想法"),
          "",
          t("写下建议，Mimico 会收到这一步的上下文。"),
          true,
        ),
      t("发送反馈"),
      (d) => {
        if (!d.text.trim()) throw Error(t("请输入反馈"));
        return act(
          "feedback",
          {
            text: t("针对「{0}」（事件 #{1}），{2}", excerpt, i, d.text),
          },
          t("已送达 Mimico"),
        );
      },
    );
  }
  if (k === "replay") {
    const run = activities.find((r) => r.id === i);
    if (run) return goReplay(run);
    return toast(t("这条记录已移出近期活动，请在时间线里查看"));
  }
  if (k === "exitplay") {
    pauseReplay();
    player = null;
    return render();
  }
  if (k === "playpause") {
    if (!player.playing && player.step === player.run.steps.length - 1)
      player.step = 0;
    player.playing = !player.playing;
    return showFrame();
  }
  if (k === "seek") {
    pauseReplay();
    player.step = Math.max(
      0,
      Math.min(player.run.steps.length - 1, player.step + i),
    );
    return showFrame();
  }
  if (k === "close") return close();
  if (k === "page") {
    location.hash = id;
    return;
  }
  if (k === "filter") {
    filter = id;
    return render();
  }
  if (k === "chat") {
    chatAgent = id;
    return render();
  }
  if (k === "brain") {
    tabAgent = id;
    return render();
  }
  if (k === "more") {
    const batch = await api(
      "events?before=" + (more.at(-1) || state.events.at(-1)).id,
    );
    if (!batch.length) return toast(t("已到最早记录"));
    more.push(...batch);
    return render();
  }
  if (k === "goal") {
    const spec = state.examples.find((x) => x.id === id);
    const suggest = !spec && firstGoal();
    form(
      t("新建目标"),
      (suggest
        ? `<small>${goalIdeas[lang].hint}</small>${ideaCards(lang)}`
        : "") +
        field(
          "text",
          t("希望 Mimico 做什么？"),
          spec?.goal,
          t("描述你的长期目标或想探索的问题…"),
          true,
        ) +
        `<small>${spec && !assets.some((j) => j.example_id === id) ? t("提交后将自动安装对应的模拟看板。") : root.status === "paused" ? t("主脑已暂停，目标将保留至继续运行。") : t("目标将添加到主脑，并触发一次唤醒。")}</small>`,
      t("添加目标"),
      async (d) => {
        await act("goal", spec ? { ...d, name: spec.id } : d, t("目标已添加"));
        location.hash = "goals";
      },
    );
    if (suggest) bindIdeas($("#editor"), $("#editor textarea"), lang);
    return;
  }
  if (k === "goalitem") {
    const g = state.goals.find((g) => g.id === i);
    return modal(
      t("目标 #") + i,
      `<div data-follow="goalitem:${i}" class="pad list"><div class="between">${badge(g.status)}<small>${fmt(g.ts)}</small></div><div class="pre">${esc(g.title)}</div>
  ${g.result ? `<small>${t("最近结果")}</small><pre>` + esc(g.result) + "</pre>" : g.status === "active" ? `<small>${t("主脑还没有提交本目标的结果。可在运行动态中查看进度。")}</small>` : ""}
  <div class="actions">${btn(t("反馈"), "feedback:root:" + t("目标 #") + i, "ghost", "feedback")}${g.status === "active" ? btn(t("暂停目标"), "status:" + i + ":paused") : btn(t("重新启用"), "status:" + i + ":active")}${g.status !== "done" ? btn(t("标为完成"), "status:" + i + ":done", "primary", "check") : ""}</div></div>`,
    );
  }
  if (k === "status") {
    await act("goal", { id: i, status: extra });
    return close();
  }
  if (k === "feedback") {
    return form(
      t("给 {0} 反馈", a.id === "root" ? "Mimico" : a.name),
      field(
        "text",
        t("反馈内容"),
        extra ? t("关于 {0}，", extra) : "",
        t("输入你的想法、建议或新的信息…"),
        true,
      ) +
        "<small>" +
        (a.status === "paused"
          ? t("已暂停，消息会在继续后送达。")
          : t("休息时会立即唤醒，工作中会在下一步读取。")) +
        "</small>",
      t("发送反馈"),
      (d) => act("feedback", { agent: a.id, ...d }, t("反馈已送入队列")),
    );
  }
  if (k === "spawn") {
    form(
      t("创建智能体"),
      field("name", t("名称"), "", t("例如 资料分析员")) +
        field("text", t("任务"), "", t("描述任务、权限边界和预期产出…"), true) +
        `<details class="fold"><summary>${t("高级选项")}</summary><div class="list">` +
        select(
          "runtime",
          t("在哪里执行"),
          runtimeOptions(root, state.harness),
        ) +
        (root.runtime === "dsh"
          ? ""
          : select(
              "template",
              t("初始模板 · Template"),
              Object.fromEntries(
                Object.entries(state.templates).map(([k, v]) => [k, v.name]),
              ),
              "default",
            )) +
        `<small id="device-info" hidden>${t("外部任务将在设备上线后领取，离线时不会自动改派。")}</small></div></details>`,
      t("创建并启动"),
      (d) => act("spawn", d, t("智能体已创建")),
    );
    const runtime = $('select[name="runtime"]'),
      template = $('select[name="template"]');
    runtime.onchange = () => {
      if (template)
        template.disabled = template.parentElement.hidden =
          runtime.value !== "native";
      $("#device-info").hidden = !["codex", "claude"].includes(runtime.value);
    };
    return;
  }
  if (k === "agent") {
    return modal(
      a.name,
      `<div data-follow="agent:${a.id}" class="pad list"><div class="between">${badge(a.status)}${a.runtime === "native" ? "" : mono(runtimeLabel(a.runtime))}</div>
  <small>${t("任务")}</small><div class="pre">${esc(a.task)}</div><small>${t("最近结果")}</small><pre>${esc(a.result || (["queued", "running"].includes(a.status) ? t("正在运行，结果会自动显示在这里…") : t("暂无")))}</pre>
  <div class="actions">${state.grants
    .filter((g) => g.agent === a.id)
    .map((g) => assets.find((v) => v.kind === "app" && v.name === g.name))
    .filter(Boolean)
    .map((v) =>
      boardLink(v.id, t("打开") + " " + v.title),
    )
    .join(
      "",
    )}${root.runtime !== "dsh" && a.runtime === "native" ? btn(t("上下文"), "context:" + id) : ""}${!a.job && a.status !== "stopped" ? btn(t("发消息"), "feedback:" + id) : ""}${controls(a)}</div></div>`,
    );
  }
  if (k === "stop")
    return form(
      t("停止智能体"),
      `<p>${t("已执行的操作不会撤销。外部任务需要等待设备确认，停止后不能重新唤醒。")}</p>`,
      t("确认停止"),
      () => act(k, { agent: id }),
    );
  if (["pause", "resume", "wake"].includes(k)) {
    await act(
      k,
      { agent: id },
      k === "pause" ? t("在当前操作结束后暂停") : t("已请求唤醒"),
    );
    return close();
  }
  if (k === "devices")
    return modal(
      t("连接外部 Agent"),
      `<div class="list pad"><p>${t("在可信的 Linux 或 macOS 设备登录 Codex 或 Claude Code，并为控制台和设备配置同一个至少 24 位的 MIMICO_RELAY_TOKEN。密钥只通过环境变量传入。")}</p><pre>python -m connector.worker --url https://your-host --device laptop --runtime codex --workspace /path/to/repo</pre><p>${t("使用设备可访问的 HTTPS 地址。默认只读，电脑离线时任务将标为结果未知，等待原设备恢复。详见 docs/connectors.md。")}</p></div>`,
    );
  if (k === "event") {
    const v = await api("events/" + id);
    return modal(
      kinds[v.kind]?.[0] || v.kind,
      `<div class="pad list"><small>${esc(v.account || agent(v.agent)?.name)} · ${fmt(v.ts)}</small><div class="pre">${esc(eventText(v))}</div>${v.detail ? `<details class=fold><summary>${t("技术详情")}</summary><pre>` + esc(json(JSON.parse(v.detail || "null"))) + "</pre></details>" : ""}<div class="actions">${btn(t("反馈"), "remark:" + id, "", "feedback")}</div></div>`,
      true,
    );
  }
  if (k === "context") {
    const x = await api("context/" + id);
    return modal(
      a.name + t(" · 上下文"),
      `<div class="pad list">${(x.messages || []).map((m, n) => `<small>${esc(m.role)} · ${n < x.protected ? t("受保护") : state.templates[a.template]?.clm ? t("可编辑") : t("历史记录")}</small><pre>${esc(m.tool_calls ? json(m.tool_calls) : m.content)}</pre>`).join("") || t("尚未唤醒")}</div>`,
      true,
    );
  }
  if (k === "workflow") {
    const x = state.examples.find((v) => v.id === id);
    return form(
      t("运行示例流程"),
      "<p>" +
        esc(x.goal) +
        `</p><small>${t("使用模拟数据运行预设流程，无需模型。产生的记录会保存在本地。")}</small>`,
      t("运行流程"),
      async () => {
        const result = await act("workflow", { name: id }, t("正在运行示例"));
        await execute("agent:" + result.agent);
      },
    );
  }
  if (k === "example")
    return act("example", { name: id }, t("已安装，打开看板开始体验"));
  if (k === "newapp" || k === "newtool") return program(k.slice(3));
  if (k === "edit") {
    const v = await api("version/" + i);
    return program(v.kind, v);
  }
  if (k === "restore")
    return form(
      t("切换版本"),
      "<p>" + t("将切换到 v{0}。已有业务数据不会回滚。", i) + "</p>",
      t("切换版本"),
      () => act("restore", { id: i }),
    );
  if (k === "version") {
    const v = await api("version/" + i);
    const manage = v.kind !== "runtime" && v.active && !v.example_id;
    return modal(
      v.title + " · v" + v.id,
      `<div class="pad list"><p>${esc(t(v.description))}</p><div class="actions">
  ${manage ? btn(t("使用权"), "grant:" + v.id) + btn(t("试调用"), "invoke:" + v.id) : ""}
  ${v.active ? btn(t("编辑新版本"), "edit:" + i, "primary", "code") : btn(t("恢复此版本"), "restore:" + i, "primary", "clock")}</div>
  <pre>${esc(v.code)}</pre>${v.html ? "<pre>" + esc(v.html) + "</pre>" : ""}
  <h3>${t("版本记录")}</h3>${state.assets
    .filter((a) => a.name === v.name)
    .map(assetRow)
    .join("")}</div>`,
      true,
    );
  }
  if (k === "invoke") {
    const v = assets.find((a) => a.id === i);
    return form(
      t("调用") + " " + v.title,
      field("input", t("JSON 输入"), "{}", "", true),
      t("运行"),
      async (d) => {
        const r = await act(
          "invoke",
          { name: v.name, id: i, payload: JSON.parse(d.input) },
          "",
        );
        modal(
          t("执行回执"),
          '<div class="pad"><pre>' + esc(json(r.output)) + "</pre></div>",
        );
      },
    );
  }
  if (k === "grant") {
    const v = assets.find((a) => a.id === i);
    return form(
      t("能力分配"),
      select("agent", t("智能体"), { "*": t("全体"), ...personOptions() }) +
        select("grant", t("操作"), { yes: t("授权"), no: t("撤销") }) +
        `<small>${t("主脑与创建者始终可用。现有授权：")}${
          state.grants
            .filter((g) => g.name === v.name)
            .map((g) => esc(agent(g.agent)?.name || g.agent))
            .join("、") || t("无")
        }</small>`,
      t("保存"),
      (d) =>
        act("share", {
          name: v.name,
          agent: d.agent,
          grant: d.grant === "yes",
        }),
    );
  }
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-cmd]");
  if (e.target.closest("#connections, #menu-anchor")) return;
  if (e.target.closest('a:not([target="_blank"])') && dlg.open) close();
  if (
    player &&
    ["event", "remark", "feedback", "island", "agent"].includes(
      b?.dataset.cmd.split(":")[0],
    )
  ) {
    pauseReplay();
    showFrame();
  }
  if (!b || b.disabled) return;
  if (b.tagName === "BUTTON") b.disabled = true;
  execute(b.dataset.cmd)
    .catch((err) => toast(err.message))
    .finally(() => (b.disabled = false));
});
document.addEventListener("keydown", (e) => {
  if ($("#connections")) return;
  if (e.key === "Escape" && navigation.escape()) return;
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k" && !dlg.open && !$("#bar").hidden) {
    e.preventDefault();
    navigation.shortcut();
    return;
  }
  if (!dlg.open && openChat && e.key === "Escape") toggleChat(false);
  if (!dlg.open && player && e.key === "Escape") execute("exitplay");
  if (e.key === "Enter" && e.target.matches('[role="button"]'))
    e.target.click();
});
guardMessages(
  () => lang,
  () => state?.connections,
  () => refresh(),
);
document.documentElement.lang = locale;
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) {
    if (openChat || (route === "chat" && chatAgent === "root")) markRead();
    refresh();
  }
});
window.addEventListener("pageshow", (event) => {
  if (event.persisted) location.reload();
});
window.addEventListener("hashchange", navigate);
navigate();
setInterval(() => {
  if (!document.hidden) refresh();
}, 2500);
