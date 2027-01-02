import { lang, languages, preference } from "./i18n.js";
import { authCopy } from "./auth-copy.js";

const $ = (selector) => document.querySelector(selector);
const screen = $("#screen");
const w = authCopy(lang);
const esc = (s) => String(s).replaceAll("&", "&amp;").replaceAll("<", "&lt;")
  .replaceAll(">", "&gt;").replaceAll('"', "&quot;");
let me = null;
let busy = false;

document.documentElement.lang = lang === "zh" ? "zh-CN" : lang;
$("#lang").setAttribute("aria-label", w.language);
for (const [id, label] of Object.entries(languages)) {
  $("#lang").add(new Option(label, id, false, id === lang));
}
$("#lang").onchange = () => {
  try {
    localStorage.setItem(preference, $("#lang").value);
    location.reload();
  } catch {
    $("#lang").value = lang;
  }
};
// A page restored from browser history may belong to a signed-out account.
window.addEventListener("pageshow", (event) => {
  if (event.persisted) location.reload();
});

async function request(path, body) {
  const res = await fetch("/api/auth/" + path, {
    method: body ? "POST" : "GET",
    credentials: "same-origin",
    cache: "no-store",
    redirect: "error",
    headers: { "X-Mimico": "console", "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (res.status === 204) return null;
  const data = await res.json();
  if (!res.ok) {
    const code = res.status === 429 ? "rate_limited" : data?.detail;
    throw new Error(typeof code === "string" && Object.hasOwn(w, code) ? code : "invalid_request");
  }
  return data;
}

function alertUser(message) {
  $("#error").textContent = message;
  $("#error").scrollIntoView({ block: "nearest" });
}

async function run(task) {
  if (busy) return;
  busy = true;
  $("#notice").textContent = "";
  $("#error").textContent = "";
  const controls = [...screen.querySelectorAll("button"), $("#lang")];
  controls.forEach((b) => (b.disabled = true));
  screen.setAttribute("aria-busy", "true");
  try {
    await task();
  } catch (e) {
    if (me && e.message === "unauthorized") signIn(false);
    if (!screen.children.length) {
      screen.innerHTML = button("retry", w.retry);
    }
    alertUser(Object.hasOwn(w, e.message) ? w[e.message] : w.failure);
  } finally {
    screen.removeAttribute("aria-busy");
    controls.forEach((b) => (b.disabled = false));
    busy = false;
  }
}

function render(title, content, notice = "") {
  document.title = title + " · Mimico";
  $("section").toggleAttribute("data-account", Boolean(me));
  $("#title").textContent = title;
  $("#notice").textContent = notice;
  $("#error").textContent = "";
  screen.innerHTML = content;
  $("#title").focus({ preventScroll: true });
  window.scrollTo(0, 0);
}

const button = (action, label, cls = "") =>
  `<button type="button" data-action="${action}" class="${cls}">${label}</button>`;
const back = (action) => button(action, w.back, "secondary");
const username = (creating) =>
  `<label class="auth-field">${w.username}
    <input name="username" type="text" autocomplete="username" maxlength="40"
      required spellcheck="false" autocapitalize="none" dir="ltr">
    ${creating ? `<small>${w.invalid_username}</small>` : ""}
  </label>`;
const password = (key, label, isNew = false) =>
  `<label class="auth-field">${label}
    <input name="${key}" type="password" required autocomplete="${isNew ? "new" : "current"}-password">
    ${isNew && key === "password" ? `<small>${w.invalid_password}</small>` : ""}
  </label>`;
const newPassword = (label) =>
  password("password", label, true) + password("confirm", w.repeat, true);
const roles = (current = "member") =>
  `<label class="auth-field">${w.role}
    <select name="role">
      ${["member", "admin"].map((role) =>
        `<option value="${role}" ${role === current ? "selected" : ""}>${w[role]}</option>`,
      ).join("")}
    </select>
    <small>${w.access} ${w.full}</small>
  </label>`;
const setupHelp = () =>
  `<label class="auth-field">${w.setupCode}
    <input name="code" type="password" required autocomplete="one-time-code" spellcheck="false" dir="ltr">
  </label>
  <details>
    <summary>${w.instructions}</summary>
    <p class="hint">${w.codeHint}</p>
    <small>Docker Compose</small>
    <pre>docker compose exec <span>-u</span> 1000 <span>-w</span> /opt/app console python <span>-m</span> mimico.accounts setup</pre>
    <small>${w.native}</small>
    <pre>python -m mimico.accounts setup</pre>
  </details>`;

function signIn(setup, notice = "") {
  me = null;
  render(setup ? w.setup : w.welcome,
    `<form id="${setup ? "setup" : "login"}" method="post">
      ${setup ? setupHelp() : ""}
      ${username(setup)}
      ${setup ? newPassword(w.password) : password("password", w.password)}
      <label class="remember"><input type="checkbox" name="remember" checked>${w.remember}</label>
      <button type="submit">${setup ? w.setup : w.login}</button>
    </form>`, notice);
}

function account() {
  render(w.account, `
    <div class="account-row">
      <strong>${esc(me.username)}</strong><span class="auth-role">${w[me.role]}</span>
    </div>
    <div class="auth-actions">
      ${button("change", w.change)}
      ${me.role === "admin" ? button("users", w.users) : ""}
    </div>
    <a href="/#home" class="button auth-back">${w.home}</a>
    ${button("logout", w.logout, "secondary")}`);
}

let list = [];
let selected;
async function users(notice) {
  const data = await request("users");
  list = data.users;
  render(w.users, `
    <ul class="auth-users">${list.map((u, i) =>
      `<li class="account-row">
        <div><strong>${esc(u.username)}</strong>
          <small>${w[u.role]}${u.enabled ? "" : " · " + w.disabled}</small>
        </div>
        ${u.id === me.id ? "" : `<button type="button" data-index="${i}"
          aria-label="${w.edit} ${esc(u.username)}">${w.edit}</button>`}
      </li>`,
    ).join("")}</ul>
    ${button("add", w.add)}${back("account")}`, notice);
}

function editUser(user) {
  selected = user;
  render(user.username, `
    <form id="role" method="post">
      ${roles(user.role)}
      <button type="submit">${w.save}</button>
    </form>
    <div class="auth-actions">
      ${button("reset", w.reset)}
      ${button("revoke", w.revoke)}
      ${button("toggle", user.enabled ? w.disable : w.enable, user.enabled ? "caution" : "")}
    </div>
    ${back("users")}`);
}

function passwordForm(own) {
  render(own ? w.change : w.reset, `
    <form id="${own ? "password" : "reset"}" method="post">
      <input type="hidden" autocomplete="username" value="${esc((own ? me : selected).username)}">
      ${own ? password("current_password", w.current) : `<strong>${esc(selected.username)}</strong>`}
      ${newPassword(w.next)}
      ${own ? `<p class="hint">${w.changeHint}</p>` : ""}
      <button type="submit">${own ? w.change : w.reset}</button>
    </form>
    ${back(own ? "account" : "edit")}`);
}

async function update(body) {
  await request("users/" + selected.id, body);
  await users(w.updated);
}

async function load() {
  const status = await request("session");
  me = status.user;
  if (me) account();
  else signIn(status.setup_required);
}

screen.onclick = (event) => {
  const control = event.target.closest("button[type=button]");
  if (!control) return;
  run(async () => {
    const { action, index } = control.dataset;
    if (index !== undefined) return editUser(list[Number(index)]);
    switch (action) {
      case "retry": return load();
      case "logout":
        await request("logout", {});
        return signIn(false);
      case "account": return account();
      case "change": return passwordForm(true);
      case "users": return users();
      case "edit": return editUser(selected);
      case "reset": return passwordForm(false);
      case "add":
        return render(w.add, `
          <form id="create" method="post">
            ${username(true)}${newPassword(w.password)}${roles()}
            <button type="submit">${w.add}</button>
          </form>
          ${back("users")}`);
      case "toggle":
      case "revoke":
        if (!confirm(control.textContent + " · " + selected.username + "?")) return;
        return update(action === "toggle" ? { enabled: !selected.enabled } : { revoke: true });
    }
  });
};

screen.onsubmit = (event) => {
  event.preventDefault();
  const form = event.target;
  const data = Object.fromEntries(new FormData(form));
  if (data.username) data.username = data.username.trim();
  if ("confirm" in data) {
    if ("username" in data && !/^[a-zA-Z0-9][a-zA-Z0-9._-]{1,39}$/.test(data.username)) {
      form.elements.username.focus();
      return alertUser(w.invalid_username);
    }
    const length = [...data.password].length;
    if (length < 12 || length > 128 || !data.password.trim()) {
      form.elements.password.focus();
      return alertUser(w.invalid_password);
    }
    if (data.password !== data.confirm) {
      form.elements.confirm.focus();
      return alertUser(w.mismatch);
    }
    delete data.confirm;
  }
  run(async () => {
    switch (form.id) {
      case "login":
      case "setup":
        data.remember = Boolean(data.remember);
        if (data.code) data.code = data.code.trim();
        await request(form.id, data);
        return location.replace(location.hash === "#welcome" ? "/welcome.html" : "/" + location.hash);
      case "password":
        await request("password", data);
        return signIn(false, w.changed);
      case "reset":
      case "role":
        return update(data);
      case "create":
        await request("users", data);
        return users(w.updated);
    }
  });
};

run(load);
