import { lang, languages, preference } from "./i18n.js";
import { goalIdeas, ideaCards, bindIdeas } from "./goal-ideas.js";
import {
  connectionTitle,
  guardMessages,
  openConnections,
} from "./connections.js";
import { copy } from "./welcome-copy.js";

const $ = (selector) => document.querySelector(selector);
const esc = (text) =>
  String(text)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
let language = lang,
  w = copy[language],
  view = "intro",
  game = {},
  busy = false,
  timer,
  nickname = "",
  goal = w.goalText;
let realGoal = "",
  hasConnections = false,
  modelTarget = false,
  firstGoal = true,
  canReadNews = false,
  feed,
  query = "";
try {
  localStorage.setItem("mimico.visited", "1");
} catch {}
for (const [key, value] of Object.entries(languages)) {
  $("#lang").add(new Option(value, key, false, key === lang));
}
$("#lang").onchange = (e) => {
  const old = w,
    previousLanguage = language;
  language = e.target.value;
  w = copy[language];
  try {
    localStorage.setItem(preference, language);
  } catch {}
  if (goal === old.goalText) goal = w.goalText;
  const selected = goalIdeas[previousLanguage].ideas.findIndex(
    (item) => item.text === realGoal,
  );
  if (selected !== -1) realGoal = goalIdeas[language].ideas[selected].text;
  render();
};
async function request(path, body) {
  const response = await fetch("/api/" + path, {
    method: body ? "POST" : "GET",
    headers: { "X-Mimico": "console", "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) throw Error(response.status === 404 ? w.noGuide : w.failed);
  return response.json();
}
const btn = (action, label, secondary = false) =>
  `<button type="button" data-act="${action}" class="${secondary ? "secondary" : ""}">${esc(label)}</button>`;
const box = (title, text) =>
  `<div class="box"><small>${esc(title)}</small><strong>${esc(text)}</strong></div>`;
const goHome = () => `<a class="button secondary" href="/#home">${w.done}</a>`;
function intro() {
  if (!game.model) {
    if (modelTarget)
      return `<h1>${w.setup}</h1>${btn("connect", connectionTitle(language))}${btn("check", w.check, true)}<details><summary>${w.model}</summary><p class="hint">${w.setupBody}</p></details>`;
    return `<h1>${w.setup}</h1><p>${w.setupBody}</p>
   <pre>read -rp 'API base URL: ' OPENAI_BASE_URL
read -rp 'Model ID: ' MIMICO_MODEL
read -rsp 'API key: ' OPENAI_API_KEY
export OPENAI_BASE_URL MIMICO_MODEL OPENAI_API_KEY
python -m mimico --extension integrations.welcome${canReadNews ? " --extension integrations.news" : ""}</pre>
   ${btn("check", w.check)}`;
  }
  return `<h1>${w.intro}</h1><p>${w.introBody}</p>
  ${box(w.ready, game.model)}
  <p class="hint">${w.modelHint}</p>
  ${btn("name", w.play)}${canReadNews ? btn("preview", w.preview, true) : ""}`;
}
function nameEntry() {
  return `<h1>${w.name}</h1><p>${w.nameHint}</p>
 <form id="name"><input id="nickname" maxlength="18" aria-label="${esc(w.name)}" value="${esc(nickname)}" autocomplete="off" spellcheck="false" placeholder="Alex" autocapitalize="none" required>
 <p class="hint">${w.private}</p>
 <button>${w.next}</button></form>${btn("intro", w.back, true)}`;
}
function grant() {
  return `<h1>${w.goal}</h1><form id="grant">
 <textarea id="goal" maxlength="3000" aria-label="${w.goal}" rows="2" required>${esc(goal)}</textarea>
 <div class="box"><small>guess · ${nickname.length}</small>${w.rule.replace("{n}", nickname.length)}</div>
 <p class="hint">${w.isolated}</p>
 <button>${w.grant}</button></form>${btn("name", w.back, true)}`;
}
function board() {
  const status = game.status,
    win = status === "won",
    live = status === "running",
    waiting = status === "waiting";
  const titles = {
    won: w.win.replace("{name}", game.answer),
    running: w.working,
    waiting: w.waiting,
    limit: w.limit,
    stopped: w.stopped,
    error: w.failed,
  };
  const letters = Array(game.length).fill("");
  const attempts = game.attempts.map((row) => {
    const hits = [];
    row.positions.forEach((n, i) => {
      if (!n) return;
      letters[n - 1] = row.guess[i];
      hits.push(row.guess[i] + "\u00a0→\u00a0" + n);
    });
    return `<tr><td>${esc(row.guess)}</td><td>${esc(hits.join(" · ") || w.nothing)}</td></tr>`;
  });
  return `<h1>${esc(titles[status])}</h1>
 <small>${w.attempts.replace("{n}", attempts.length)}</small>
 <div class="tiles" aria-label="${esc(w.clues)}">${letters.map((c, i) => `<span class="${c ? "hit" : ""}"><i>${i + 1}</i>${esc(c || "·")}</span>`).join("")}</div>
 ${attempts.length ? `<div class="log"><table><thead><tr><th>${w.guess}</th><th>${w.matches}</th></tr></thead><tbody>${attempts.reverse().join("")}</tbody></table></div>` : ""}
 ${live ? `<p class="hint pulse">${w.wait}</p>` : ""}
 ${waiting && !attempts.length ? `<p>${w.noGuess}</p>` : ""}
 ${waiting && game.reply ? `<p class="reply">${esc(game.reply)}</p>` : ""}
 ${win ? btn("share", w.share.replace("{name}", game.answer)) : ""}
 ${waiting ? btn("continue", w.retry) : ""}
 ${live || waiting ? btn("stop", w.stop, true) : btn("finish", w.next, win) + btn("name", w.again, true)}
 `;
}
function finish() {
  const c = goalIdeas[language];
  return `<h1>${firstGoal ? c.heading : w.finish}</h1><p>${c.hint}</p>
  <form id="first-goal">
  ${ideaCards(language)}
  <textarea id="proposal" maxlength="3000" rows="4" required aria-label="${esc(c.placeholder)}" placeholder="${esc(c.placeholder)}">${esc(realGoal)}</textarea>
  <button ${!game.model || !realGoal.trim() ? "disabled" : ""}>${c.submit}</button>
  </form>
  <p class="hint">${game.model ? w.tools : w.setup}</p>
  <div class="next-options">${hasConnections ? btn("connect", connectionTitle(language), true) : ""}${game.model && canReadNews ? btn("preview", w.preview, true) : ""}${goHome()}</div>`;
}
function preview() {
  const missing = Object.keys(feed?.errors || {});
  return `<h1>${w.news}</h1><small>${w.live}</small>
 <form id="filter"><input maxlength="100" aria-label="${w.query}" placeholder="${w.query}" value="${esc(query)}"><button aria-label="${w.query}">→</button></form>
 ${
   feed
     ? `<div class="headlines"><small>${esc(feed.date)} · ${esc(feed.timezone)}</small>
 ${feed.items.map((item) => `<a rel="noreferrer" target="_blank" href="${esc(item.url)}"><small>${esc(item.source)} · ${esc(item.published_at.slice(11, 16))}</small>${esc(item.title)}</a>`).join("") || `<p>${w.empty}</p>`}
 ${missing.length ? `<small>${w.missing} · ${esc(missing.join(", "))}</small>` : ""}</div>`
     : "<p>···</p>"
 }
 ${btn("news", w.ask)}${btn("intro", w.back, true)}`;
}
let version = 0;
async function readFeed() {
  const id = ++version;
  view = "preview";
  feed = null;
  render();
  try {
    const zone = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
    const data = await request("news/preview", {
      timezone: zone,
      title_contains: query,
      limit: 4,
    });
    if (id !== version) return;
    feed = data;
    if (view === "preview") render();
  } catch {
    if (id === version && view === "preview")
      $("#error").textContent = w.failed;
  }
}
function confirm() {
  const msg =
    view === "share" ? w.shareText.replace("{name}", game.answer) : w.newsText;
  return `<h1>${view === "share" ? w.share.replace("{name}", esc(game.answer)) : w.news}</h1>
 <p>${w.confirm}</p>
 <form id="send">
 <textarea id="text" required maxlength="16000" rows="3" aria-label="${w.send}">${esc(msg)}</textarea>
 <button>${w.send}</button></form>
 ${btn(view === "share" ? "board" : "preview", w.back, true)}`;
}
const steps = {
  intro,
  name: nameEntry,
  grant,
  board,
  finish,
  share: confirm,
  news: confirm,
  preview,
};
function render() {
  document.documentElement.lang = language === "zh" ? "zh-CN" : language;
  document.title = w.start + " · Mimico";
  $("#lang").setAttribute("aria-label", w.language);
  $("#skip").textContent = w.skip;
  $("#error").textContent = "";
  $("#load").hidden = true;
  const index = {
    intro: 1,
    name: 2,
    grant: 3,
    board: 4,
    share: 4,
    finish: 5,
    news: 5,
    preview: 5,
  }[view];
  $("#step").innerHTML =
    `<div class="steps" aria-hidden="true">${Array.from({ length: 5 }, (_, i) => `<b class="${i < index ? "filled" : ""}"></b>`).join("")}</div>` +
    steps[view]();
  if (view === "finish") bindIdeas($("#first-goal"), $("#proposal"), language);
  document.body.dataset.step = view;
  $("#skip").textContent = ["running", "waiting"].includes(game.status)
    ? w.stop
    : w.skip;
}
async function perform(action, body) {
  if (busy) return;
  busy = true;
  clearTimeout(timer);
  const form = $("#step");
  form.inert = true;
  try {
    if (action === "leave") {
      await request("welcome/stop", {});
      location.assign("/#home");
      return;
    }
    if (action === "submit-goal") {
      await request("action/goal", body);
      location.assign("/#goals");
      return;
    }
    if (action === "send") {
      await request("action/feedback", body);
      if (view === "share" && firstGoal) {
        view = "finish";
        render();
        return;
      }
      location.assign("/#chat");
      return;
    }
    if (action === "check") {
      const state = await request("state");
      hasConnections = state.connections;
      modelTarget =
        hasConnections &&
        !state.model &&
        !!(await request("connections")).model;
      firstGoal = !state.goals.some((g) => g.author === "human");
      canReadNews = state.environment.some((t) => t.name === "news");
      if (state.start_page !== location.pathname) throw Error(w.noGuide);
    }
    const response = await request(
      "welcome" + (body ? "/" + action : ""),
      body,
    );
    const changed = JSON.stringify(game) !== JSON.stringify(response);
    game = response;
    if (action === "start") nickname = "";
    view = game.status === "ready" ? "intro" : "board";
    if (
      action === "check" &&
      location.hash === "#goals" &&
      !["running", "waiting"].includes(game.status)
    )
      view = "finish";
    if (
      action === "check" &&
      location.hash === "#news" &&
      game.model &&
      canReadNews &&
      !["running", "waiting"].includes(game.status)
    ) {
      await readFeed();
      return;
    }
    if (changed || action !== "poll") render();
    if (game.status === "running")
      timer = setTimeout(() => perform("poll"), 1500);
  } catch (e) {
    $("#load").hidden = true;
    $("#error").textContent = e.message === w.noGuide ? w.noGuide : w.failed;
    if (!$("#step").innerHTML) $("#step").innerHTML = goHome();
    if (action === "poll") timer = setTimeout(() => perform("poll"), 3500);
  } finally {
    busy = false;
    form.inert = false;
  }
}
$("#step").oninput = (e) => {
  if (e.target.id === "proposal") {
    realGoal = e.target.value;
    $("#first-goal button:not([data-idea])").disabled =
      !game.model || !realGoal.trim();
  }
  if (e.target.id === "nickname") nickname = e.target.value.trim();
  if (e.target.id === "goal") goal = e.target.value;
};
$("#step").onsubmit = (e) => {
  e.preventDefault();
  if (busy) return;
  switch (e.target.id) {
    case "first-goal":
      if (game.model && realGoal.trim())
        perform("submit-goal", { text: realGoal.trim() });
      break;
    case "name":
      if (!/^[a-zA-Z]{1,18}$/.test(nickname)) {
        $("#error").textContent = w.invalid;
        return;
      }
      view = "grant";
      render();
      break;
    case "grant":
      if (goal.trim()) perform("start", { name: nickname, goal: goal.trim() });
      break;
    case "filter":
      query = $("#filter input").value.trim();
      readFeed();
      break;
    case "send":
      if ($("#text").value.trim())
        perform("send", { text: $("#text").value.trim() });
  }
};
$("#step").onclick = (e) => {
  const action = e.target.closest("[data-act]")?.dataset.act;
  if (!action || busy) return;
  if (action === "connect")
    return openConnections(
      language,
      async () => {
        game = await request("welcome");
        if (!game.model) modelTarget = !!(await request("connections")).model;
        if (location.hash === "#goals" || view === "finish") view = "finish";
        render();
      },
      { initial: game.model || !modelTarget ? "" : "model" },
    );
  if (action === "check") return perform(action);
  if (action === "preview") return readFeed();
  if (action === "continue" || action === "stop") return perform(action, {});
  view = action;
  render();
  if (view === "name") $("#nickname").focus();
};
for (const link of document.querySelectorAll("header a"))
  link.onclick = (e) => {
    if (["running", "waiting"].includes(game.status) || busy) {
      e.preventDefault();
      if (!busy) perform("leave");
    }
  };
$("#skip").textContent = w.skip;
guardMessages(
  () => language,
  () => hasConnections,
  async () => {
    game = await request("welcome");
    render();
  },
);
perform("check");
