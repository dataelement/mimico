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
  menu: "M3 5h18M3 12h18M3 19h18",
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
  home: "总览",
  board: "业务看板",
  goals: "目标",
  agents: "智能体",
  tools: "工具与环境",
  brain: "主脑与记忆",
  log: "时间线",
  chat: "对话",
  examples: "示例库",
  settings: "运行配置",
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
    `<div class="sectionHead"><h2>${esc(h)}</h2><button class="ghost" type="button" aria-label="关闭" data-cmd="close">${ic("x")}</button></div>${body}`;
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
  const navLink = (k) =>
    `<a href="#${k}" class="${route === k ? "active" : ""}">${ic(k)}${titles[k]}</a>`;
  $("nav").innerHTML = [
    ["工作台", "home", "board", "goals"],
    ["运行与演化", "brain", "agents", "tools", "log"],
    ["交互", "chat", "examples"],
  ]
    .map(
      ([h, ...keys]) =>
        `<div class="navTitle">${h}</div>` + keys.map(navLink).join(""),
    )
    .join("");
  $("#sidefoot").innerHTML =
    navLink("settings").replace('class="', 'class="footlink ') +
    `<div class="footnote">MIMICO / v0.1.0</div>`;
  $("#crumb").innerHTML =
    `<button id="menu" data-cmd="menu" class="ghost" aria-label="导航">${ic("menu")}</button><span>Mimico</span>${ic("next", 13)}<b>${titles[route]}</b>`;
  $("#right").innerHTML =
    `<a href="#settings" class="connection"><i class="dot ${state.model ? "lime" : "orange"}"></i>${esc(state.model || "未配置模型")}</a>` +
    btn("向主脑反馈", "feedback", "", "feedback");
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
function home() {
  const active = state.goals.filter((g) => g.status === "active"),
    apps = assets.filter((a) => a.kind === "app");
  const total = state.agents.reduce((v, a) => v + a.cost, 0);
  const stats = [
    ["goals", "进行中目标", active.length, "lime"],
    [
      "agents",
      "智能体",
      state.agents.filter((a) => a.status !== "stopped").length,
      "purple",
    ],
    ["board", "业务看板", apps.length, "cyan"],
    ["tokens", "已用 Tokens", total.toLocaleString(), "orange"],
  ];
  return `<div class="hero">${badge(root.status, "主脑 · " + statuses[root.status])}<h1>${{ idle: "Mimico 已就绪", sleeping: "主脑休眠中", running: "Mimico 正在工作", error: "主脑需要关注", paused: "主脑已暂停", queued: "任务已入队" }[root.status] || "Mimico"}</h1><p>${root.due ? "下次唤醒 · " + fmt(root.due) : "An Agent That Builds Itself."}</p><div class="heroActions">${newGoal}${controls(root)}</div></div>
 <div class="stats">${stats.map(([key, text, n, c]) => `<div role="button" tabindex="0" data-cmd="page:${key === "tokens" ? "settings" : key}">${box(key, c)}<div><small>${text}</small><strong class="num">${n}</strong></div><span class="statgo">${ic("goto", 15)}</span></div>`).join("")}</div>
 <div class="columns"><div class="list">
 ${root.result ? `<div class="card pad"><div class="between"><h2 class="cardTitle"><img width="27" src="art/avatar.svg">主脑最新回复</h2>${link("查看对话", "chat")}</div><p class="spaced clamp">${esc(root.result)}</p></div>` : ""}
 <div class="card">${head("goals", link("全部目标", "goals"), "近期目标")}${goalRows(state.goals.slice(0, 3))}</div>
 <div class="card">${head("board", link("查看全部", "board"))}${
   apps
     .slice(0, 3)
     .map(
       (a) =>
         `<div role="button" tabindex="0" class="row" data-cmd="open:${a.id}">${box(a.name, theme(a.name))}<div class="grow">${esc(a.title)}</div>${ic("goto", 16)}</div>`,
     )
     .join("") ||
   empty(
     "board",
     "还没有业务看板",
     "让主脑编写应用，或从示例库安装。",
     link("查看示例", "examples"),
   )
 }</div></div>
 <div class="card">${head("log", link("全部事件", "log"), "运行动态")}${eventList(state.events.slice(0, 7))}</div></div>`;
}
const theme = (n) =>
  ({ media: "purple", portfolio: "cyan", solar: "orange" })[n] || "lime";
function applications(example = false) {
  return (
    title(
      example ? "示例库" : "业务看板",
      example
        ? "安装独立的前后端应用。示例均在本地运行，使用模拟数据。"
        : "查看主脑开发的应用，直接操作业务数据并获取反馈。",
      example
        ? ""
        : link("示例库", "examples") +
            btn("新建应用", "newapp", "primary", "plus"),
    ) +
    `<div class="grid">${(example
      ? state.examples
      : assets.filter((i) => i.kind === "app")
    )
      .map((a) => {
        const name = example ? a.id : a.name,
          spec = state.examples.find((r) => r.id === name),
          installed = assets.find((r) => r.name === name);
        return `<div class="card appcard"><div class="cover ${theme(name)}">${ic(spec ? name : "board")}</div><div class="pad"><div class="between"><h2>${esc(a.title)}</h2>${mono(spec ? "模拟数据" : "v" + a.id)}</div><p class="sub clamp">${esc(spec?.description || a.description)}</p><div class="actions">${installed ? btn("打开看板", "open:" + installed.id, "primary", "goto") : btn("安装示例", "example:" + name, "primary", "plus")}${spec ? btn("作为目标", "goal:" + name, "tiny") : btn("源代码", "version:" + a.id, "tiny")}</div>${example ? btn("运行示例流程", "workflow:" + name, "", "play") : ""}</div></div>`;
      })
      .join("")}</div>` +
    (!example && !assets.some((a) => a.kind === "app")
      ? empty(
          "board",
          "还没有业务看板",
          "在示例库里体验第一款应用，或向主脑描述你需要的看板。",
          link("打开示例库", "examples"),
        )
      : "")
  );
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
 <div class="pad list"><div class="between"><div><small>初始模板</small><h3>${esc(state.seed[a.seed].name)}</h3></div><div><small>上下文编辑</small><h3>${a.edits} 次</h3></div><div><small>唤醒次数</small><h3>${a.wakes}</h3></div><div><small>模型调用</small><h3>${a.turns}</h3></div></div>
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
  return (
    title("运行配置", "此控制台对应一个独立的 Mimico 实例。") +
    `<div class="list"><div class="card">${head("settings", "", "宿主环境")}
 ${[
   ["模型", state.model || "未配置"],
   ["代码隔离", "Bubblewrap · " + (state.sandbox ? "就绪" : "不可用")],
   ["运行框架", "Native · Live Context"],
   ["DeepSeek Harness", state.harness ? "可用" : "未启用"],
   ["设备接入", state.relay.enabled ? "已配置" : "未配置"],
   ["单次活动轮数上限", state.max_turns],
   ["智能体数量上限", state.max_agents],
   ["主脑 Seed", root.seed],
 ]
   .map(([k, v]) => `<div class="row between">${k}${mono(v)}</div>`)
   .join("")}
 <div class="pad"><p class="sub">模型与密钥在宿主进程中配置。选择 OpenAI 兼容模型时设置 MIMICO_MODEL、OPENAI_BASE_URL 和 OPENAI_API_KEY。选择本地 Qwen3 时设置 MIMICO_GGUF。更改后重启服务。</p>
 <div class="spaced">${btn("外部设备接入", "devices", "", "device")}</div></div></div>
 <div class="card">${head("examples", "", "可用 Seed")}${Object.entries(
   state.seed,
 )
   .map(
     ([k, v]) =>
       `<div class="row"><div class="grow"><h3>${esc(v.name)}</h3><p class="sub">${esc(v.description)}</p></div>${mono(k)}</div>`,
   )
   .join("")}</div></div>`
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
  $("#view").innerHTML = pages[route]();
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
    $("#right").innerHTML = badge("offline", "服务连接中断");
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
  fingerprint = f;
  state = s;
  root = s.agents[0];
  assets = s.assets.filter((a) => a.active);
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
  } else render();
}
function navigate() {
  close();
  route = current();
  filter = "";
  more = [];
  window.scrollTo(0, 0);
  document.body.classList.remove("open");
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
 </script>`;
  modal(
    a.title,
    `<iframe title="业务看板" sandbox="allow-scripts"></iframe><div class="row between">${mono(a.name + " · v" + a.id)}<div class="actions">${btn("源代码", "version:" + a.id, "tiny", "code")}${btn("向主脑反馈", "feedback:root:" + a.name, "", "feedback")}</div></div>`,
    true,
  );
  frameVersion = a.id;
  $("iframe").srcdoc =
    "<!doctype html>" + bridge + a.html.replace(/<!doctype[^>]*>/i, "");
}
window.addEventListener("message", async (e) => {
  const target = $("iframe")?.contentWindow;
  if (!target || target !== e.source || !Number.isInteger(e.data?.id)) return;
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
  if (k === "menu") {
    document.body.classList.toggle("open");
    return;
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
      "向" + (a.id === "root" ? "主脑" : a.name) + "反馈",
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
          : "休眠中会立即唤醒，执行中会在下一个决策边界读取。") +
        "</small>",
      "发送反馈",
      (d) => act("feedback", { agent: a.id, ...d }, "反馈已送入队列"),
    );
  }
  if (k === "spawn") {
    return form(
      "创建智能体",
      field("name", "名称", "", "例如 资料分析员") +
        select("runtime", "运行环境", {
          native: "Native · 内部智能体",
          codex: "Codex · 外部设备",
          claude: "Claude Code · 外部设备",
          ...(state.harness
            ? { "deepseek-harness": "DeepSeek Harness · Docker" }
            : {}),
        }) +
        select(
          "seed",
          "初始 Seed（仅 Native）",
          Object.fromEntries(
            Object.entries(state.seed).map(([k, v]) => [k, v.name]),
          ),
        ) +
        field("text", "任务", "", "描述任务、权限边界和预期产出…", true) +
        "<small>外部任务需要已连接的设备。离线设备的任务会在队列中等候，不会自动改派。</small>",
      "创建并启动",
      (d) => act("spawn", d, "智能体已创建"),
    );
  }
  if (k === "agent") {
    return modal(
      a.name,
      `<div data-follow="agent:${a.id}" class="pad list"><div class="between">${badge(a.status)}${mono(a.runtime + " / " + a.id)}</div>
  <small>任务</small><div class="pre">${esc(a.task)}</div><small>最近结果</small><pre>${esc(a.result || (["queued", "running"].includes(a.status) ? "正在运行，结果会自动显示在这里…" : "暂无"))}</pre>
  <div class="actions">${a.runtime === "native" ? btn("上下文", "context:" + id) : ""}${!a.job && a.status !== "stopped" ? btn("发消息", "feedback:" + id) : ""}${controls(a)}</div></div>`,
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
      `<div class="pad list"><small>${esc(agent(v.agent)?.name)} · ${fmt(v.ts)}</small><div class="pre">${esc(v.text)}</div>${v.detail ? "<pre>" + esc(json(JSON.parse(v.detail))) + "</pre>" : ""}<div class="actions">${btn("向主脑反馈", "feedback:root:事件 #" + id, "", "feedback")}</div></div>`,
      true,
    );
  }
  if (k === "context") {
    const x = await api("context/" + id);
    return modal(
      a.name + " · 上下文",
      `<div class="pad list">${(x.messages || []).map((m, n) => `<small>${esc(m.role)} · ${n < x.protected ? "受保护" : state.seed[a.seed].clm ? "可编辑" : "历史记录"}</small><pre>${esc(m.tool_calls ? json(m.tool_calls) : m.content)}</pre>`).join("") || "尚未唤醒"}</div>`,
      true,
    );
  }
  if (k === "workflow") {
    const x = state.examples.find((v) => v.id === id);
    return form(
      "运行示例流程",
      "<p>" +
        esc(x.goal) +
        "</p><small>使用可编辑的预设 Python 程序完成模拟任务，无需模型。将创建独立智能体并接入看板，模拟发稿会写入本地示例数据。</small>",
      "运行流程",
      async () => {
        await act("workflow", { name: id }, "已启动，点击智能体查看结果");
        location.hash = "agents";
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
  if (e.target.closest("a")) document.body.classList.remove("open");
  if (!b || b.disabled) return;
  if (b.tagName === "BUTTON") b.disabled = true;
  execute(b.dataset.cmd)
    .catch((err) => toast(err.message))
    .finally(() => (b.disabled = false));
});
document.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && e.target.matches('[role="button"]'))
    e.target.click();
});
window.addEventListener("hashchange", navigate);
navigate();
setInterval(() => {
  if (!document.hidden) refresh();
}, 2500);
