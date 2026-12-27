import { stories, stepText, stepName } from "./story.js";
import { islandDirectory, islandMarkers, locations } from "./world.js";
const $ = (q) => document.querySelector(q),
  dlg = $("dialog");
const paths = {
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
  solar:
    "M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 1v2m0 18v2M1 12h2m18 0h2M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2",
  media: "M3 4h18v16H3zM7 8h5v5H7zM15 8h2m-2 4h2M7 16h10",
  portfolio: "M3 3v18h18M6 16l5-6 4 3 6-8m-4 0h4v4",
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
  new Date(t * 1000).toLocaleString("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
const mono = (t) => `<span class="tag">${esc(t)}</span>`;
const box = (i, color = "purple") =>
  `<span class="ic ${color}">${ic(i, 19)}</span>`;
const btn = (text, cmd, cls = "", icon = "") =>
  `<button type="button" data-cmd="${esc(cmd)}" class="${cls}">${icon ? ic(icon, 16) : ""}${esc(text)}</button>`;
const link = (text, key) =>
  `<a class="btn tiny" href="#${key}">${text} ${ic("next", 14)}</a>`;
const titles = {
  home: "此刻",
  board: "业务看板",
  goals: "目标",
  agents: "智能体",
  tools: "工具与环境",
  brain: "主脑与记忆",
  log: "时间线",
  chat: "对话",
  examples: "示例库",
  settings: "设置",
};
const statuses = {
  running: "运行中",
  active: "进行中",
  idle: "待命",
  paused: "已暂停",
  unknown: "结果未知",
  sleeping: "休眠中",
  queued: "等待中",
  error: "异常",
  failed: "失败",
  succeeded: "成功",
  done: "已完成",
  stopped: "已停止",
  cancelled: "已取消",
  cancelling: "等待取消确认",
  online: "在线",
  offline: "离线",
};
const kinds = {
  answer: ["回复", "chat", "cyan"],
  goal: ["目标", "goals", "lime"],
  control: ["运行控制", "settings"],
  tool: ["工具回执", "tools"],
  call: ["调用工具", "code"],
  spawn: ["创建智能体", "agents"],
  wake: ["唤醒", "zap", "lime"],
  feedback: ["人类反馈", "feedback", "cyan"],
  message: ["智能体消息", "chat"],
  error: ["错误", "alert", "danger"],
  app: ["看板操作", "board"],
  release: ["发布版本", "examples"],
  restore: ["切换版本", "clock"],
  warning: ["调用异常", "alert", "orange"],
  edit: ["上下文编辑", "brain"],
  relay: ["外部任务", "device"],
  share: ["能力分配", "agents"],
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
const title = (h, p, b = "") =>
  `<div class="title"><div><h1>${h}</h1><p class="sub">${p}</p></div><div class="actions">${b}</div></div>`;
const head = (k, right = "", text = titles[k]) =>
  `<div class="sectionHead"><h2>${ic(k)}${esc(text)}</h2>${right}</div>`;
const empty = (icon, h, p, action = "") =>
  `<div class="empty">${box(icon)}<b>${h}</b><small>${p}</small>${action}</div>`;
const newGoal = btn("新建目标", "goal", "primary", "plus");
let state,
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
  if (!r.ok) {
    const obj = await r.json().catch(() => ({}));
    throw Error(
      typeof obj.detail == "string" ? obj.detail : "请求失败 " + r.status,
    );
  }
  return r.json();
}
async function act(name, data = {}, label = "操作成功") {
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
    `<div class="sectionHead"><h2 id="dialog-title">${esc(h)}</h2><button class="ghost" type="button" aria-label="关闭" data-cmd="close">${ic("x")}</button></div>${body}`;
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
    `<form id="editor" class="pad list">${body}<div class="actions">${btn("取消", "close", "ghost")}<button class="primary">${submit}</button></div></form>`,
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
const current = () =>
  Object.hasOwn(titles, location.hash.slice(1))
    ? location.hash.slice(1)
    : "home";

function nav() {
  document.body.dataset.page = route;
  document.querySelectorAll("#bar a").forEach((el) => {
    const on = el.hash === "#" + route;
    el.classList.toggle("active", on);
    if (on) el.setAttribute("aria-current", "page");
    else el.removeAttribute("aria-current");
  });
  const more = $("#right button");
  more.classList.toggle(
    "active",
    !["home", "goals", "board", "chat"].includes(route),
  );
  if (!more.firstElementChild) {
    more.innerHTML = ic("menu", 21);
    $("#right a").innerHTML = ic("chat", 19);
  }
}
function menu() {
  const links = (keys) =>
    keys
      .map(
        (key) =>
          `<a class="row ${key === route ? "here" : ""}" href="#${key}">${ic(key)}<span class="grow">${titles[key]}</span>${ic("next", 15)}</a>`,
      )
      .join("");
  modal(
    "更多",
    `<div class="menu-list">${links(["examples", "chat", "log"])}<h3>管理</h3>${links(["agents", "brain", "tools", "settings"])}</div>`,
  );
}
function rootMenu() {
  modal(
    "Mimico",
    `<div class="pad list"><div class="between"><img alt="" src="art/avatar.svg" width="55">${badge(root.status)}</div>
 <p>${esc(statusText())}</p><div class="actions">${controls(root)}${btn("给我反馈", "feedback", "primary", "feedback")}</div></div>
 <a href="#brain" class="row">${ic("brain")}<span class="grow">主脑与记忆</span>${ic("next")}</a>`,
  );
}
function statusText() {
  if (root.status === "paused")
    return "已经暂停。收到的目标和留言会在继续后处理。";
  if (root.status === "error")
    return root.result || "上次工作中断，请先查看详情。";
  if (root.status === "sleeping")
    return "下次唤醒时间为 " + fmt(root.due) + "。有新消息时我会提前醒来。";
  if (["running", "queued"].includes(root.status))
    return "我正在工作。现在发送的反馈，会在下一步决策前读到。";
  return "有了新目标或反馈，我就会醒来。";
}
function artwork() {
  return `<div class="scenery" aria-hidden="true"><div class="stars">${Array.from({ length: 18 }, (_, i) => `<i style="--i:${i};left:${(i * 37 + 4) % 96}%;top:${(i * 23 + 6) % 62}%"></i>`).join("")}</div><div class="meteor"></div></div>
 <div class="island" role="group" aria-label="浮岛">${islandMarkers(state, { esc, statuses })}</div>
 <button class="spirit" data-cmd="feedback" aria-label="给 Mimico 反馈" title="给 Mimico 反馈">
 <span class="sprite"><img class="wing w1" src="art/wing.svg" alt=""><img class="wing w2" src="art/wing.svg" alt=""><img src="art/${["sleeping", "paused"].includes(root.status) ? "rest" : "avatar"}.svg" alt="" class="bean"></span>
 <span class="state-glyph" aria-hidden="true">${{ sleeping: "z ᶻ", paused: "Ⅱ", running: "•••", queued: "•••", error: "!" }[root.status] || ""}</span></button>`;
}
function covers(a) {
  const file = state.examples.some((t) => t.id === a.name) ? a.name : "custom";
  return `<img alt="" class="landscape" src="art/${esc(file)}.svg">`;
}
const statusNow = () =>
  ({
    idle: "待命中",
    sleeping: "休息中",
    paused: "已暂停",
    running: "工作中",
    queued: "准备中",
    error: "需要关注",
  })[root.status];
function stageForm() {
  const busy = ["running", "queued"].includes(root.status);
  const heading = !state.model
    ? "先从示例开始吧"
    : root.status === "error"
      ? "上次工作中断了"
      : root.status === "paused"
        ? "我暂停了一会儿"
        : busy
          ? "我正在处理任务"
          : root.status === "sleeping"
            ? "我在等下一次唤醒"
            : "接下来，想做什么？";
  const caption =
    root.status === "error"
      ? btn("查看原因", "statusmenu", "glass", "alert")
      : busy
        ? btn("查看进展", "progress", "glass", "log")
        : root.status === "paused"
          ? btn("继续工作", "resume:root", "glass", "play")
          : root.status === "sleeping"
            ? `<span>下次唤醒 · ${fmt(root.due)}</span>`
            : "";
  return `<button class="pulse-status ${color(root.status)}" data-cmd="statusmenu"><i class="dot"></i>Mimico · ${statusNow()}${ic("chevron", 15)}</button>
 <h1>${heading}</h1>
 ${state.model ? `<form id="intention"><textarea required rows="1" maxlength="3000" id="direction" aria-label="新目标" placeholder="${busy ? "再给我一个目标…" : "告诉我一个你想实现的目标…"}"></textarea><button class="primary send" aria-label="提交目标" title="提交目标">${ic("arrow", 22)}</button></form>` : `<div class="actions">${btn("查看示例", "page:examples", "primary", "play")}${link("配置模型", "settings")}</div>`}
 <div class="hints">${caption}${state.model ? btn("试试示例", "page:examples", "glass", "examples") : ""}${btn("给我反馈", "feedback", "glass", "feedback")}</div>`;
}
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
    { unknown: "设备失联，结果待核对", cancelling: "等待设备确认取消" }[
      a.status
    ] || "上次任务中断";
  return `<button class="notice" data-cmd="agent:${a.id}">${ic("alert", 16)}<span class="cut grow">${esc(a.name)} · ${reason}</span>${ic("next", 15)}</button>`;
}
let draft = "",
  activities = [],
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
          ? "中断"
          : r.superseded
            ? "已转入下一轮"
            : r.entry?.status === "stopped" && !ended
              ? "已停止"
              : goal?.status === "paused"
                ? "已暂停"
                : ended
                  ? goal?.status === "done"
                    ? "已完成"
                    : "有新结果"
                  : r.entry?.status === "paused"
                    ? "已暂停"
                    : e.kind === "tool"
                      ? "收到结果"
                      : "进行中";
        const action = goal ? "goalitem:" + goal.id : "event:" + e.id;
        return `<article class="entry">
   <div class="meta"><span class="${failed ? "danger" : ended ? "lime" : "purple"}">${ic(failed ? "alert" : ended ? "check" : "clock", 15)}${status}</span><time>${fmt(e.ts)}</time></div>
   <button data-cmd="${action}" class="story-link"><h3 class="clamp">${esc(goal?.title || r.title)}</h3>
   <p class="clamp">${esc(ended || failed ? e.text : stepName(e))}</p></button>
   <div class="quick">${btn("回放过程", "replay:" + r.id, "watch", "play")}
   ${r.app ? btn("打开看板", "open:" + r.app.id, "tiny", "goto") : ""}
   ${btn("反馈", "remark:" + e.id, "tiny", "feedback")}</div>
  </article>`;
      })
      .join("") ||
      (!active.length
        ? `<div class="intro">${ic("log", 23)}<div><h3>还没有工作记录</h3><p class="sub">给我一个目标，或先运行一个示例。这里可以回看每一步。</p>${link("选择示例", "examples")}</div></div>`
        : ""))
  );
}
function home() {
  activities = stories(state);
  const apps = assets.filter((a) => a.kind === "app");
  return `<section class="hero" data-mode="${root.status}">${artwork()}
 <div class="stage"><div class="focus" id="focus">${player ? playerShell() : stageForm()}</div></div></section>
 <div class="digest">
 <section id="progress"><div class="section-title"><h2>最近进展</h2>${link("全部记录", "log")}</div>${recent()}</section>
 <section><div class="section-title"><h2>业务看板</h2>${link("全部看板", "board")}</div>
 <div class="shelf">${
   apps
     .slice(0, 4)
     .map(
       (a) =>
         `<button data-cmd="open:${a.id}" class="shelf-item">${covers(a)}<span class="grow"><strong class="cut">${esc(a.title)}</strong><small>${state.examples.some((x) => x.id === a.name) ? "模拟数据" : esc(agent(a.owner)?.name || "Mimico")}</small></span>${ic("goto", 17)}</button>`,
     )
     .join("") ||
   `<div class="intro">${ic("board", 24)}<div><h3>想跟踪什么变化？</h3><p class="sub">告诉我想看的数据，我可以为你搭建看板。</p>${btn("描述看板", "buildboard", "tiny", "plus")}</div></div>`
 }</div></section>
 </div>`;
}

function bindHome() {
  if (player) {
    showFrame();
    return;
  }
  const form = $("#intention");
  if (!form) return;
  const field = $("#direction");
  const fit = () => {
    field.style.height = "auto";
    field.style.height = Math.min(115, field.scrollHeight) + "px";
  };
  field.addEventListener("input", fit);
  field.addEventListener("keydown", (e) => {
    if (
      e.key === "Enter" &&
      !e.shiftKey &&
      !e.isComposing &&
      e.keyCode !== 229
    ) {
      e.preventDefault();
      form.requestSubmit();
    }
  });
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (field.readOnly || !field.value.trim()) return;
    field.readOnly = true;
    try {
      await api("action/goal", { text: field.value });
      field.value = "";
      draft = "";
      toast(
        root.status === "paused"
          ? "目标已保存，继续工作后会处理"
          : "目标已交给 Mimico",
      );
      await refresh(true);
      if (route === "home")
        $("#progress")?.scrollIntoView({ block: "nearest" });
    } catch (err) {
      toast(err.message);
    } finally {
      field.readOnly = false;
    }
  });
}

function playerShell() {
  const { run, step } = player;
  return `<div class="player">
 <div class="between"><strong>${ic("clock", 16)} 过程回放</strong>${btn("回到此刻", "exitplay", "glass", "x")}</div>
 <div id="frame"></div>
 <div class="playbar"><button class="ghost" data-cmd="playpause" aria-label="播放或暂停"></button>
 <input aria-label="回放进度" type="range" min="0" max="${run.steps.length - 1}" value="${step}">
 <span id="fraction"></span><button class="ghost" aria-label="上一步" data-cmd="seek:-1">${ic("prev", 16)}</button><button class="ghost" aria-label="下一步" data-cmd="seek:1">${ic("next", 16)}</button></div>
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
  $(".hero").dataset.mode = last ? "idle" : "running";
  const frame = $("#frame");
  frame.innerHTML = `<div class="meta"><span>${fmt(item.ts)}</span><span>${esc(run.entry?.name)}</span></div>
 <h2>${esc(stepName(item))}</h2><p></p><div class="quick">${btn("详情", "event:" + item.id, "glass", "goto")}${btn("针对这一步反馈", "remark:" + item.id, "glass", "feedback")}</div>`;
  const copy = frame.querySelector("p");
  copy.textContent = stepText(item);
  if (["call", "tool", "warning"].includes(item.kind))
    api("events/" + item.id)
      .then((v) => {
        copy.textContent = stepText(item, JSON.parse(v.detail));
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

function eventList(rows) {
  return `<div class="timeline">${
    rows
      .map((e) => {
        const [name, icon, tone] = kinds[e.kind] || [e.kind, "log"];
        return `<div class="event" role="button" tabindex="0" data-cmd="event:${e.id}">${box(icon, tone)}<div class="grow"><div class="between"><strong>${esc(name)} · ${esc(agent(e.agent)?.name || e.agent)}</strong><small>${fmt(e.ts)}</small></div><p class="cut">${esc(e.text)}</p></div></div>`;
      })
      .join("") || empty("log", "暂无事件", "运行记录会显示在这里")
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
          `<div class="row" role="button" tabindex="0" data-cmd="goalitem:${g.id}">${box(g.status === "done" ? "check" : "goals", color(g.status))}<div class="grow"><div class="clamp">${esc(g.title)}</div><small>${g.author === "human" ? "人类" : "Mimico"} · ${fmt(g.ts)}</small></div>${badge(g.status)}</div>`,
      )
      .join("") ||
    empty(
      "goals",
      "暂无目标",
      "给主脑一个值得持续探索的问题。",
      '<div class="actions">' +
        btn("新建目标", "goal", "tiny", "plus") +
        btn("运行示例", "page:examples", "tiny", "play") +
        "</div>",
    )
  );
}
function controls(a) {
  if (["stopped", "cancelling"].includes(a.status)) return "";
  return (
    (a.job
      ? ""
      : a.status === "paused"
        ? btn("继续", "resume:" + a.id, "", "play")
        : btn("暂停", "pause:" + a.id, "", "pause") +
          (!["running", "queued"].includes(a.status)
            ? btn("唤醒", "wake:" + a.id, "", "zap")
            : "")) +
    (a.parent ? btn(a.job ? "请求取消" : "停止", "stop:" + a.id, "danger") : "")
  );
}

function applications(example = false) {
  const apps = example
    ? state.examples
    : assets.filter((a) => a.kind === "app");
  return (
    title(
      example ? "示例库" : "业务看板",
      example
        ? "用模拟数据体验一次完整的任务。"
        : "打开看板查看进展，或告诉 Mimico 你还想看什么。",
      example
        ? link("已添加的看板", "board")
        : link("示例库", "examples") +
            btn("让 Mimico 搭建", "buildboard", "primary", "plus"),
    ) +
    `<div class="grid">${apps
      .map((a) => {
        const name = example ? a.id : a.name,
          spec = state.examples.find((x) => x.id === name),
          installed = assets.find((x) => x.kind === "app" && x.name === name);
        const cmd = installed ? "open:" + installed.id : "example:" + name;
        return `<article class="card appcard"><button class="cover" data-cmd="${cmd}" aria-label="${installed ? "打开" : "添加"}${esc(a.title)}">${covers({ name })}</button><div class="pad"><div class="between"><h2>${esc(a.title)}</h2>${spec ? mono("模拟数据") : ""}</div>
 <p class="sub clamp">${esc(spec?.description || a.description)}</p>
 <div class="actions">${example ? btn("运行示例", "workflow:" + name, "primary", "play") : ""}${btn(installed ? "打开看板" : "添加看板", cmd, example ? "ghost" : "primary", "goto")}${spec ? btn("作为目标", "goal:" + name, "tiny") : ""}</div></div></article>`;
      })
      .join("")}</div>` +
    (!apps.length
      ? empty(
          "board",
          "还没有看板",
          "先通过示例了解看板能做什么。",
          link("打开示例库", "examples"),
        )
      : "") +
    (!example
      ? `<div class="spaced">${btn("手动编写看板", "newapp", "tiny", "code")}</div>`
      : "")
  );
}

const boardChecks = new Map();
function watchBoard() {
  const panel = $("#board-note");
  if (!panel) return;
  const board = state.assets.find((a) => a.id === frameVersion);
  if (!board) return;
  const active = assets.find((a) => a.name === board.name);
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
        ? "运行中断"
        : "Mimico 的后续进展"
      : root.status === "paused"
        ? "已收到，继续工作后处理"
        : next.length >= 119
          ? "已送达，可在记录中查看"
          : wake
            ? "Mimico 正在处理"
            : "已送达，等待处理";
    if (result) text = result.text;
  }
  panel.querySelector(".updates").innerHTML =
    `${active && active.id !== frameVersion ? btn("打开新版看板", "open:" + active.id, "primary", "goto") : ""}${label ? `<strong>${label}</strong><span>${esc(text)}</span>` : ""}`;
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
        text: `关于看板「${a.title}」（${a.name}，v${a.id}），${input.value}`,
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
    title(
      "智能体",
      "主脑可自行创建、唤醒和管理子智能体。",
      btn("创建智能体", "spawn", "primary", "plus"),
    ) +
    '<div class="list"><div class="card">' +
    head(
      "agents",
      mono(
        state.agents.filter((a) => a.status !== "stopped").length +
          " / " +
          state.max_agents,
      ),
      "组织与运行状态",
    ) +
    state.agents
      .map(
        (a) =>
          `<div class="row" role="button" tabindex="0" data-cmd="agent:${a.id}">${a.parent ? box(a.runtime === "native" ? "agents" : "device", "cyan") : '<img width="40" src="art/avatar.svg">'}<div class="grow"><h3>${esc(a.name)} <small>${a.parent ? "← " + esc(agent(a.parent)?.name) : "根智能体"}</small></h3><p class="sub cut">${esc(a.parent ? a.task : "自主调度、环境交互与长期记忆")}</p><small>${esc(a.runtime)} · ${a.wakes} 次唤醒 · ${a.turns} 轮推理</small></div>${badge(a.status)}${ic("next", 14)}</div>`,
      )
      .join("") +
    '</div><div class="card">' +
    head(
      "device",
      mono(state.relay.enabled ? "已配置" : "未配置"),
      "外部设备",
    ) +
    (dev
      .map(
        (d) =>
          `<div class="row">${box("device")}<div class="grow">${esc(d.name)}<div class="sub">${esc(d.runtimes.join(" / "))} · 最近心跳 ${fmt(d.last_seen)}</div></div>${badge(d.status)}</div>`,
      )
      .join("") ||
      empty(
        "device",
        "暂无外部设备",
        "连接 Codex 或 Claude Code 执行端后可查看心跳和任务状态。",
        btn("查看接入方法", "devices", "tiny"),
      )) +
    '</div><div class="card">' +
    head("log", "", "外部任务") +
    (state.relay.jobs
      .map(
        (j) =>
          `<div class="row"><div class="grow"><strong>${esc(j.runtime)} · ${esc(j.device_id || "未分配")}</strong><p>${esc(j.task)}</p><small>${esc(j.result || (j.status === "cancelled" ? "取消已确认" : j.cancel_requested ? "已请求取消，等待设备确认" : j.status === "unknown" ? "连接中断，等待原设备对账" : "等待执行回执"))}</small></div>${badge(j.status)}</div>`,
      )
      .join("") || '<div class="pad muted">尚未派发外部任务</div>') +
    "</div></div>"
  );
}
function assetRow(a) {
  return `<div class="row" role="button" tabindex="0" data-cmd="version:${a.id}">${box(a.kind === "runtime" ? "code" : a.kind === "tool" ? "tools" : "board")}<div class="grow"><h3 class="cut">${esc(a.title)}</h3><small>${esc(a.name)} · v${a.id} · ${esc(agent(a.owner)?.name)}</small></div>${mono(a.active ? "当前版本" : "历史版本")}${ic("next", 14)}</div>`;
}
function tools() {
  return (
    title(
      "工具与环境",
      "检查程序源代码、分配使用权，或切换到先前验证过的版本。",
      btn("新建工具", "newtool", "primary", "plus"),
    ) +
    tabs(
      {
        "": "全部",
        tool: "自建工具",
        app: "业务应用",
        runtime: "运行程序",
        history: "历史版本",
      },
      filter,
    ) +
    '<div class="list"><div class="card">' +
    ((filter === "history" ? state.assets : assets)
      .filter((a) => filter === "history" || !filter || a.kind === filter)
      .map(assetRow)
      .join("") ||
      empty(
        "tools",
        "暂无对应版本",
        "工具可以由主脑自行开发，也可以手动添加。",
      )) +
    '</div><div class="card">' +
    head("device", "", "外部环境接口") +
    (state.environment
      .map(
        (a) =>
          `<div class="row"><div>${esc(a.name)}<p class="sub">${esc(a.description)}</p></div></div>`,
      )
      .join("") ||
      '<p class="pad muted">尚未加载外部 API。可在宿主的数据目录中添加 environment.json。内部工具和业务应用仍可直接使用。</p>') +
    "</div></div>"
  );
}
function personOptions() {
  return Object.fromEntries(
    state.agents
      .filter((a) => a.status !== "stopped")
      .map((a) => [a.id, a.name]),
  );
}
function brain() {
  const a = agent(tabAgent) || root,
    version = assets.find((v) => v.name === "runtime-" + a.id);
  return (
    title(
      "主脑与记忆",
      "检查上下文、运行程序和编辑历史。",
      btn("查看上下文", "context:" + a.id, "primary", "brain"),
    ) +
    tabs(
      Object.fromEntries(
        state.agents
          .filter((a) => a.runtime === "native")
          .map((a) => [a.id, a.name]),
      ),
      a.id,
      "brain",
    ) +
    `<div class="list"><div class="card">${head("brain", badge(a.status), a.name)}
 <div class="pad list"><div class="between"><div><small>上下文编辑</small><h3>${a.edits} 次</h3></div><div><small>唤醒次数</small><h3>${a.wakes}</h3></div><div><small>模型调用</small><h3>${a.turns}</h3></div></div>
 <pre>${esc(a.task)}</pre><p class="sub">${a.due ? "下次唤醒 " + fmt(a.due) + " · " + esc(a.reason) : "暂无闹钟，收到人类反馈时立即唤醒。"}</p><div class="actions">${controls(a)}${btn("发送反馈", "feedback:" + a.id, "", "feedback")}</div></div>
 ${version ? assetRow(version) : ""}</div><div class="card">${head("log", "", "演化记录")}${eventList(state.events.filter((v) => v.agent === a.id && ["edit", "release", "restore", "spawn", "share"].includes(v.kind)))}</div></div>`
  );
}
function history(rows) {
  return (
    rows
      .filter(
        (e) =>
          ["feedback", "answer", "error"].includes(e.kind) &&
          e.agent === chatAgent,
      )
      .reverse()
      .map(
        (e) =>
          `<div class="bubble ${e.kind === "feedback" ? "mine" : ""}"><small>${esc(e.kind === "feedback" ? "你" : agent(chatAgent)?.name)} · ${fmt(e.ts)}</small><br>${esc(e.text)}</div>`,
      )
      .join("") ||
    empty("chat", "开始对话", "无需选择反馈类型，智能体会直接收到你的原话。")
  );
}
function chat() {
  return (
    title("对话", "回复会保存在智能体的运行历史中。") +
    tabs(personOptions(), chatAgent, "chat") +
    `<div id="talk" class="list">${history(state.events)}</div>
 <form id="msg" class="bottom"><textarea name="text" placeholder="告诉 Mimico 你的观察、问题或建议…" required></textarea>
 <div class="between">${badge(agent(chatAgent)?.status || "idle")}<button class="primary">${ic("feedback")}发送</button></div></form>`
  );
}

function settings() {
  const info = (items) =>
    items
      .map(([k, v]) => `<div class="row between">${esc(k)}${mono(v)}</div>`)
      .join("");
  return (
    title("设置", "管理这个 Mimico 实例。") +
    `<div class="list"><div class="card">${info([
      ["模型", state.model || "未配置"],
      ["运行状态", statusNow()],
    ])}
 <details class="fold"><summary>模型接入说明</summary>
 <p class="pad sub">在服务器上设置 MIMICO_MODEL、OPENAI_BASE_URL、OPENAI_API_KEY，或用 MIMICO_GGUF 指定本地 Qwen3 文件。修改后重启服务即可生效。</p></details>
 <div class="row">${btn("连接外部设备", "devices", "tiny", "device")}</div></div>
 <details id="advanced-settings" class="card fold"><summary>高级设置</summary>
 ${info([
   ["代码隔离", state.sandbox ? "Bubblewrap · 就绪" : "不可用"],
   ["DeepSeek Harness", state.harness ? "可用" : "未启用"],
   ["设备接入", state.relay.enabled ? "已配置" : "未配置"],
   ["单次活动轮数上限", state.max_turns],
   ["智能体数量上限", state.max_agents],
   [
     "已用 Tokens",
     state.agents.reduce((v, a) => v + a.cost, 0).toLocaleString(),
   ],
 ])}
 <details class="fold"><summary>初始模板 · Template</summary>
 <p class="sub pad">初始模板决定新智能体从哪里开始。创建后，它可以继续改写自己的运行方式。</p>
 ${Object.entries(state.templates)
   .map(
     ([k, v]) =>
       `<div class="row"><div class="grow"><h3>${esc(v.name)}</h3><p class="sub">${esc(v.description)}</p></div>${mono(root.template === k ? "主脑使用中" : k)}</div>`,
   )
   .join("")}</details></details>
 <p class="sub">An Agent That Builds Itself. &nbsp; How far can an agent go if it can continuously rewrite itself?</p></div>`
  );
}

let more = [];
function render() {
  nav();
  const pages = {
    home,
    agents,
    board: () => applications(),
    examples: () => applications(true),
    goals: () =>
      title("目标", "多个长期目标共享同一个主脑。", newGoal) +
      tabs(
        { "": "全部", active: "进行中", paused: "已暂停", done: "已完成" },
        filter,
      ) +
      '<div class="card">' +
      goalRows(state.goals.filter((x) => !filter || x.status === filter)) +
      "</div>",
    tools,
    brain,
    log: () =>
      title("时间线", "选择事件查看调用参数、返回值和版本变化。") +
      tabs(
        {
          "": "全部",
          wake: "唤醒",
          feedback: "人类反馈",
          answer: "回复",
          call: "调用",
          tool: "回执",
          release: "版本",
          error: "异常",
        },
        filter,
      ) +
      '<div class="card">' +
      eventList(
        [...state.events, ...more].filter((e) => !filter || e.kind === filter),
      ) +
      "</div>" +
      (state.events.length === 120
        ? '<div class="spaced">' + btn("加载更早记录", "more") + "</div>"
        : ""),
    chat,
    settings,
  };
  const open = [...document.querySelectorAll("#view details[open]")].map(
    (el) => el.querySelector("summary").textContent,
  );
  const field = $("#direction");
  if (field) draft = field.value;
  const focus = field && document.activeElement === field;
  const start = field?.selectionStart,
    end = field?.selectionEnd;
  $("#view").innerHTML = pages[route]();
  if (route === "home") {
    bindHome();
    const next = $("#direction");
    if (next && draft) {
      next.value = draft;
      next.dispatchEvent(new Event("input"));
    }
    if (next && focus) {
      next.focus({ preventScroll: true });
      next.setSelectionRange(start, end);
    }
  }
  document.querySelectorAll("#view details").forEach((el) => {
    if (open.includes(el.querySelector("summary").textContent)) el.open = true;
  });
  document.title = titles[route] + " · Mimico";
  if (route === "chat") {
    $("#msg").onsubmit = async (e) => {
      e.preventDefault();
      const t = $("#msg textarea");
      try {
        await act("feedback", { agent: chatAgent, text: t.value }, "已发送");
        t.value = "";
        window.scrollTo(0, document.body.scrollHeight);
      } catch (err) {
        toast(err.message);
      }
    };
    window.scrollTo(0, document.body.scrollHeight);
  }
}
let seq = 0;
async function refresh(force = false) {
  const id = ++seq;
  let s;
  try {
    s = await api("state");
  } catch (e) {
    $("#network").textContent = "已断开";
    fingerprint = "";
    return;
  }
  if (id !== seq) return;
  const f = JSON.stringify({ ...s, time: null });
  if (!force && f === fingerprint) return;
  const watching = $("[data-follow]")?.dataset.follow;
  const watched = (x) =>
    watching?.startsWith("agent:")
      ? x.agents.find((a) => "agent:" + a.id === watching)
      : x.goals.find((g) => "goalitem:" + g.id === watching);
  const changed =
    watching && JSON.stringify(watched(state)) !== JSON.stringify(watched(s));
  $("#network").textContent = "";
  fingerprint = f;
  state = s;
  root = s.agents[0];
  assets = s.assets.filter((a) => a.active);
  const directory = $("[data-island]");
  if (directory) {
    const content = islandDirectory(s, directory.dataset.island, {
      esc,
      badge,
      btn,
      ic,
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
  if (route === "chat" && $("#talk") && !force) {
    const atEnd =
      window.innerHeight + scrollY >= document.body.scrollHeight - 80;
    $("#talk").innerHTML = history(s.events);
    $("#msg .badge").outerHTML = badge(agent(chatAgent)?.status || "idle");
    if (atEnd) window.scrollTo(0, document.body.scrollHeight);
  } else if (
    !force &&
    route === "home" &&
    (player || document.activeElement === $("#direction"))
  ) {
    // Preserve a composition in progress (including a Chinese IME) and the
    // replay cursor while new events stream into the activity list.
    activities = stories(state);
    $(".island").innerHTML = islandMarkers(state, { esc, statuses });
    $("#progress").innerHTML =
      '<div class="section-title"><h2>最近进展</h2>' +
      link("全部记录", "log") +
      "</div>" +
      recent();
    if (!player) {
      $(".hero").dataset.mode = root.status;
      $("#direction").addEventListener(
        "blur",
        () => {
          if (route === "home") fingerprint = "";
        },
        { once: true },
      );
    }
  } else render();
}
function navigate() {
  close();
  route = current();
  filter = "";
  more = [];
  window.scrollTo(0, 0);
  pauseReplay();
  player = null;
  if (state) render();
  else refresh(true);
}
function json(v) {
  return JSON.stringify(v, null, 2);
}
function program(kind, a = {}) {
  form(
    "发布" + { app: "业务看板", tool: "工具", runtime: "运行程序" }[kind],
    `<div class="split">${field("name", "标识符", a.name, "weather_tool") + field("title", "显示名称", a.title)}</div>` +
      field("description", "功能与调用说明", a.description) +
      field(
        "code",
        "Python 后端 · stdin JSON → stdout JSON",
        a.code ||
          'import json, sys\nreq = json.load(sys.stdin)\nprint(json.dumps({"value": 42}))',
        "",
        true,
        "code",
      ) +
      (kind === "app"
        ? field(
            "html",
            "HTML · 可调用 await window.mimico.call({})",
            a.html ||
              '<pre id="value"></pre><script>window.mimico.call({}).then(x=>document.getElementById("value").textContent=x.value)</script>',
            "",
            true,
            "code",
          )
        : "") +
      (kind === "runtime" ? "" : field("probe", "试运行输入 · JSON", "{}")) +
      "<small>先在临时目录试运行，通过后切换当前版本，旧版本可恢复。</small>",
    "验证并发布",
    (d) =>
      act(
        "install",
        { payload: { ...d, kind, probe: JSON.parse(d.probe || "{}") } },
        "版本已发布",
      ),
    true,
  );
}
let frameVersion;
function launch(a) {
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
  modal(
    a.title,
    `<iframe title="业务看板" sandbox="allow-scripts"></iframe><form id="board-note"><div class="citation" hidden><button class="tiny" type="button" data-cite><span>引用到反馈</span><span class="cut"></span></button><button type="button" class="tiny" data-dismiss aria-label="忽略选文">${ic("x", 15)}</button></div><div class="updates" role="status"></div>
    <div class="note-row"><img src="art/avatar.svg" width="30" alt=""><input required maxlength="8000" aria-label="对当前看板反馈" placeholder="写下反馈，或选中文字引用…"><button class="primary send" aria-label="发送反馈">${ic("feedback", 17)}</button>
    <button type="button" data-cmd="version:${a.id}" class="ghost" aria-label="看板源代码" title="看板源代码">${ic("code", 18)}</button></div></form>`,
    true,
  );
  frameVersion = a.id;
  bindBoard(a);
  $("iframe").srcdoc =
    "<!doctype html>" + bridge + a.html.replace(/<!doctype[^>]*>/i, "");
}
window.addEventListener("message", async (e) => {
  const target = $("iframe")?.contentWindow;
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
        return toast("反馈太长，请先缩短文字");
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
    if (!a) throw Error("版本已变更，请重新打开看板");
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
  if (k === "menu") return menu();
  if (k === "island") {
    return modal(
      locations[id],
      `<div data-island="${id}">${islandDirectory(state, id, { esc, badge, btn, ic })}</div>`,
    );
  }
  if (k === "statusmenu") return rootMenu();
  if (k === "progress")
    return $("#progress").scrollIntoView({ block: "center" });
  if (k === "buildboard")
    return form(
      "让 Mimico 搭建看板",
      field(
        "text",
        "希望通过看板看到什么？",
        "",
        "例如，按天展示用电量，并标出变化最大的时间段…",
        true,
      ) + "<small>将作为目标交给 Mimico，需要配置支持编程的模型。</small>",
      "添加目标",
      async (d) => {
        if (!d.text.trim()) throw Error("请描述看板");
        await act(
          "goal",
          { text: "请创建并发布一张业务看板。" + d.text },
          "已添加看板目标",
        );
        location.hash = "goals";
      },
    );
  if (k === "remark") {
    const step = await api("events/" + i);
    const excerpt = String(stepText(step, JSON.parse(step.detail))).slice(
      0,
      400,
    );
    return form(
      "针对这一步反馈",
      `<div class="quote">${esc(excerpt)}</div>` +
        field(
          "text",
          "你的想法",
          "",
          "写下建议，Mimico 会收到这一步的上下文。",
          true,
        ),
      "发送反馈",
      (d) => {
        if (!d.text.trim()) throw Error("请输入反馈");
        return act(
          "feedback",
          {
            text: "针对「" + excerpt + "」（事件 #" + i + "），" + d.text,
          },
          "已送达 Mimico",
        );
      },
    );
  }
  if (k === "replay") {
    const run = activities.find((r) => r.id === i);
    if (run) return goReplay(run);
    return toast("这条记录已移出近期活动，请在时间线里查看");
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
    if (!batch.length) return toast("已到最早记录");
    more.push(...batch);
    return render();
  }
  if (k === "goal") {
    const spec = state.examples.find((x) => x.id === id);
    return form(
      "新建目标",
      field(
        "text",
        "希望 Mimico 做什么？",
        spec?.goal,
        "描述你的长期目标或想探索的问题…",
        true,
      ) +
        `<small>${spec && !assets.some((j) => j.name === id) ? "提交后将自动安装对应的模拟看板。" : root.status === "paused" ? "主脑已暂停，目标将保留至继续运行。" : "目标将添加到主脑，并触发一次唤醒。"}</small>`,
      "添加目标",
      async (d) => {
        if (spec && !assets.some((j) => j.name === id))
          await act("example", { name: id }, "");
        await act("goal", d, "目标已添加");
        location.hash = "goals";
      },
    );
  }
  if (k === "goalitem") {
    const g = state.goals.find((g) => g.id === i);
    return modal(
      "目标 #" + i,
      `<div data-follow="goalitem:${i}" class="pad list"><div class="between">${badge(g.status)}<small>${fmt(g.ts)}</small></div><div class="pre">${esc(g.title)}</div>
  ${g.result ? "<small>最近结果</small><pre>" + esc(g.result) + "</pre>" : g.status === "active" ? "<small>主脑还没有提交本目标的结果。可在运行动态中查看进度。</small>" : ""}
  <div class="actions">${btn("反馈", "feedback:root:目标 #" + i, "ghost", "feedback")}${g.status === "active" ? btn("暂停目标", "status:" + i + ":paused") : btn("重新启用", "status:" + i + ":active")}${g.status !== "done" ? btn("标为完成", "status:" + i + ":done", "primary", "check") : ""}</div></div>`,
    );
  }
  if (k === "status") {
    await act("goal", { id: i, status: extra });
    return close();
  }
  if (k === "feedback") {
    return form(
      "向" + (a.id === "root" ? " Mimico " : a.name) + "反馈",
      field(
        "text",
        "反馈内容",
        extra ? "关于 " + extra + "，" : "",
        "输入你的想法、建议或新的信息…",
        true,
      ) +
        "<small>" +
        (a.status === "paused"
          ? "已暂停，消息会在继续后送达。"
          : "休息时会立即唤醒，工作中会在下一步读取。") +
        "</small>",
      "发送反馈",
      (d) => act("feedback", { agent: a.id, ...d }, "反馈已送入队列"),
    );
  }
  if (k === "spawn") {
    form(
      "创建智能体",
      field("name", "名称", "", "例如 资料分析员") +
        field("text", "任务", "", "描述任务、权限边界和预期产出…", true) +
        '<details class="fold"><summary>高级选项</summary><div class="list">' +
        select("runtime", "在哪里执行", {
          native: "本机",
          codex: "Codex · 外部设备",
          claude: "Claude Code · 外部设备",
          ...(state.harness
            ? { "deepseek-harness": "DeepSeek Harness · Docker" }
            : {}),
        }) +
        select(
          "template",
          "初始模板 · Template",
          Object.fromEntries(
            Object.entries(state.templates).map(([k, v]) => [k, v.name]),
          ),
          "default",
        ) +
        '<small id="device-info" hidden>外部任务将在设备上线后领取，离线时不会自动改派。</small></div></details>',
      "创建并启动",
      (d) => act("spawn", d, "智能体已创建"),
    );
    const runtime = $('select[name="runtime"]'),
      template = $('select[name="template"]');
    runtime.onchange = () => {
      template.disabled = template.parentElement.hidden =
        runtime.value !== "native";
      $("#device-info").hidden = !["codex", "claude"].includes(runtime.value);
    };
    return;
  }
  if (k === "agent") {
    return modal(
      a.name,
      `<div data-follow="agent:${a.id}" class="pad list"><div class="between">${badge(a.status)}${a.runtime === "native" ? "" : mono(a.runtime)}</div>
  <small>任务</small><div class="pre">${esc(a.task)}</div><small>最近结果</small><pre>${esc(a.result || (["queued", "running"].includes(a.status) ? "正在运行，结果会自动显示在这里…" : "暂无"))}</pre>
  <div class="actions">${state.grants
    .filter((g) => g.agent === a.id)
    .map((g) => assets.find((v) => v.kind === "app" && v.name === g.name))
    .filter(Boolean)
    .map((v) => btn("打开" + v.title, "open:" + v.id, "primary", "goto"))
    .join(
      "",
    )}${a.runtime === "native" ? btn("上下文", "context:" + id) : ""}${!a.job && a.status !== "stopped" ? btn("发消息", "feedback:" + id) : ""}${controls(a)}</div></div>`,
    );
  }
  if (k === "stop")
    return form(
      "停止智能体",
      "<p>已执行的操作不会撤销。外部任务需要等待设备确认，停止后不能重新唤醒。</p>",
      "确认停止",
      () => act(k, { agent: id }),
    );
  if (["pause", "resume", "wake"].includes(k)) {
    await act(
      k,
      { agent: id },
      k === "pause" ? "在当前操作结束后暂停" : "已请求唤醒",
    );
    return close();
  }
  if (k === "devices")
    return modal(
      "连接外部 Agent",
      `<div class="list pad"><p>在可信的 Linux 或 macOS 设备登录 Codex 或 Claude Code，并为控制台和设备配置同一个至少 24 位的 MIMICO_RELAY_TOKEN。密钥只通过环境变量传入。</p><pre>python -m connector.worker --url https://your-host --device laptop --runtime codex --workspace /path/to/repo</pre><p>使用设备可访问的 HTTPS 地址。默认只读，电脑离线时任务将标为结果未知，等待原设备恢复。详见 docs/connectors.md。</p></div>`,
    );
  if (k === "event") {
    const v = await api("events/" + id);
    return modal(
      kinds[v.kind]?.[0] || v.kind,
      `<div class="pad list"><small>${esc(agent(v.agent)?.name)} · ${fmt(v.ts)}</small><div class="pre">${esc(v.text)}</div>${v.detail ? "<details class=fold><summary>技术详情</summary><pre>" + esc(json(JSON.parse(v.detail))) + "</pre></details>" : ""}<div class="actions">${btn("反馈", "remark:" + id, "", "feedback")}</div></div>`,
      true,
    );
  }
  if (k === "context") {
    const x = await api("context/" + id);
    return modal(
      a.name + " · 上下文",
      `<div class="pad list">${(x.messages || []).map((m, n) => `<small>${esc(m.role)} · ${n < x.protected ? "受保护" : state.templates[a.template]?.clm ? "可编辑" : "历史记录"}</small><pre>${esc(m.tool_calls ? json(m.tool_calls) : m.content)}</pre>`).join("") || "尚未唤醒"}</div>`,
      true,
    );
  }
  if (k === "workflow") {
    const x = state.examples.find((v) => v.id === id);
    return form(
      "运行示例流程",
      "<p>" +
        esc(x.goal) +
        "</p><small>使用模拟数据运行预设流程，无需模型。产生的记录会保存在本地。</small>",
      "运行流程",
      async () => {
        const result = await act("workflow", { name: id }, "正在运行示例");
        await execute("agent:" + result.agent);
      },
    );
  }
  if (k === "example")
    return act("example", { name: id }, "已安装，打开看板开始体验");
  if (k === "open") return launch(await api("version/" + i));
  if (k === "newapp" || k === "newtool") return program(k.slice(3));
  if (k === "edit") {
    const v = await api("version/" + i);
    return program(v.kind, v);
  }
  if (k === "restore")
    return form(
      "切换版本",
      "<p>将切换到 v" + i + "。已有业务数据不会回滚。</p>",
      "切换版本",
      () => act("restore", { id: i }),
    );
  if (k === "version") {
    const v = await api("version/" + i);
    const manage = v.kind !== "runtime" && v.active;
    return modal(
      v.title + " · v" + v.id,
      `<div class="pad list"><p>${esc(v.description)}</p><div class="actions">
  ${manage ? btn("使用权", "grant:" + v.id) + btn("试调用", "invoke:" + v.id) : ""}
  ${v.active ? btn("编辑新版本", "edit:" + i, "primary", "code") : btn("恢复此版本", "restore:" + i, "primary", "clock")}</div>
  <pre>${esc(v.code)}</pre>${v.html ? "<pre>" + esc(v.html) + "</pre>" : ""}
  <h3>版本记录</h3>${state.assets
    .filter((a) => a.name === v.name)
    .map(assetRow)
    .join("")}</div>`,
      true,
    );
  }
  if (k === "invoke") {
    const v = assets.find((a) => a.id === i);
    return form(
      "调用 " + v.title,
      field("input", "JSON 输入", "{}", "", true),
      "运行",
      async (d) => {
        const r = await act(
          "invoke",
          { name: v.name, id: i, payload: JSON.parse(d.input) },
          "",
        );
        modal(
          "执行回执",
          '<div class="pad"><pre>' + esc(json(r.output)) + "</pre></div>",
        );
      },
    );
  }
  if (k === "grant") {
    const v = assets.find((a) => a.id === i);
    return form(
      "能力分配",
      select("agent", "智能体", { "*": "全体", ...personOptions() }) +
        select("grant", "操作", { yes: "授权", no: "撤销" }) +
        `<small>主脑与创建者始终可用。现有授权：${
          state.grants
            .filter((g) => g.name === v.name)
            .map((g) => esc(agent(g.agent)?.name || g.agent))
            .join("、") || "无"
        }</small>`,
      "保存",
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
  if (e.target.closest("a") && dlg.open) close();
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
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k" && !dlg.open) {
    e.preventDefault();
    menu();
    return;
  }
  if (!dlg.open && player && e.key === "Escape") execute("exitplay");
  if (e.key === "Enter" && e.target.matches('[role="button"]'))
    e.target.click();
});
window.addEventListener("hashchange", navigate);
navigate();
setInterval(() => {
  if (!document.hidden) refresh();
}, 2500);
