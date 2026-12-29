// Only the human console opens this dialog. The host decides what is editable.
const strings = {
  title: ["Connections", "连接服务", "接続設定", "Conexiones", "Connexions"],
  empty: [
    "No services can be edited here.",
    "这里没有可编辑的服务。",
    "ここで編集できるサービスはありません。",
    "Aquí no hay servicios que puedas editar.",
    "Aucun service modifiable ici.",
  ],
  pick: [
    "Select a service",
    "选择服务",
    "サービスを選択",
    "Elige un servicio",
    "Choisissez un service",
  ],
  model: ["Model", "模型", "モデル", "Modelo", "Modèle"],
  base: [
    "Base URL",
    "服务地址（Base URL）",
    "ベース URL",
    "URL base",
    "URL de base",
  ],
  modelId: [
    "Model ID",
    "模型 ID",
    "モデル ID",
    "ID del modelo",
    "ID du modèle",
  ],
  modelKey: ["API key", "API 密钥", "API キー", "Clave de API", "Clé API"],
  keepKey: [
    "API key (leave blank to keep it)",
    "API 密钥（留空保留原密钥）",
    "API キー（空欄で現在のキーを保持）",
    "Clave de API (deja en blanco para conservarla)",
    "Clé API (laisser vide pour la conserver)",
  ],
  limits: [
    "Advanced model settings",
    "模型高级设置",
    "モデルの詳細設定",
    "Ajustes avanzados del modelo",
    "Paramètres avancés du modèle",
  ],
  context: [
    "Context window (tokens)",
    "上下文窗口（token）",
    "コンテキスト長（トークン）",
    "Ventana de contexto (tokens)",
    "Fenêtre de contexte (tokens)",
  ],
  output: [
    "Maximum output per reply (tokens)",
    "单次最大输出（token）",
    "1 回の最大出力（トークン）",
    "Salida máxima por respuesta (tokens)",
    "Sortie maximale par réponse (tokens)",
  ],
  limitsHint: [
    "Use the provider’s limits. The window includes input and output. Reserve at most half for the reply. Changes apply on the next wake.",
    "请按服务商实际支持的上限填写。窗口包含输入和输出，单次输出最多占一半。下次唤醒时生效。",
    "提供元の上限に合わせてください。入力と出力を合わせた長さの半分までを出力に割り当てられます。次回の起動時に反映されます。",
    "Usa los límites del proveedor. La ventana incluye entrada y salida. Reserva como máximo la mitad para la respuesta. Se aplica en la próxima activación.",
    "Respectez les limites du fournisseur. La fenêtre inclut l’entrée et la sortie. Réservez au plus la moitié à la réponse. Effet au prochain réveil.",
  ],
  trust: [
    "Only use an OpenAI-compatible provider you trust with your API key and conversation.",
    "请选择可信的 OpenAI 兼容服务，密钥和对话都会发给它。",
    "API キーと会話を送信するため、信頼できる OpenAI 互換サービスを選んでください。",
    "El proveedor recibirá tu clave de API y tu conversación. Elige uno de confianza compatible con OpenAI.",
    "Votre clé API et votre conversation seront transmises au fournisseur. Choisissez un service de confiance compatible avec OpenAI.",
  ],
  invalidBase: [
    "Use an HTTPS base URL without credentials, query, fragment or /chat/completions.",
    "请填写 HTTPS 服务根地址，不含凭据、查询参数、片段或 /chat/completions。",
    "認証情報、クエリ、フラグメント、/chat/completions を除いた HTTPS ベース URL を入力してください。",
    "Usa una URL base HTTPS sin credenciales, consulta, fragmento ni /chat/completions.",
    "Utilisez une URL de base HTTPS sans identifiants, paramètres, fragment ni /chat/completions.",
  ],
  wrongField: [
    "Enter your key only in the API key field.",
    "请只在 API 密钥栏填写密钥。",
    "キーは API キー欄にのみ入力してください。",
    "Introduce la clave solo en el campo de clave de API.",
    "Saisissez votre clé uniquement dans le champ Clé API.",
  ],
  search: [
    "Web search",
    "联网搜索",
    "ウェブ検索",
    "Búsqueda web",
    "Recherche web",
  ],
  useProvider: [
    "Use {provider}",
    "使用 {provider}",
    "{provider} を使う",
    "Usar {provider}",
    "Utiliser {provider}",
  ],
  searchOff: [
    "Off · No key needed",
    "已关闭 · 无需密钥",
    "オフ · キー不要",
    "Desactivado · Sin clave",
    "Désactivé · Sans clé",
  ],
  searchOn: [
    "On · No key needed",
    "已开启 · 无需密钥",
    "オン · キー不要",
    "Activado · Sin clave",
    "Activé · Sans clé",
  ],
  enablePending: [
    "Select Apply to turn it on.",
    "点击「应用」后开启。",
    "「適用」を押すとオンになります。",
    "Pulsa Aplicar para activarlo.",
    "Cliquez sur Appliquer pour l’activer.",
  ],
  disablePending: [
    "Select Apply to turn it off.",
    "点击「应用」后关闭。",
    "「適用」を押すとオフになります。",
    "Pulsa Aplicar para desactivarlo.",
    "Cliquez sur Appliquer pour le désactiver.",
  ],
  keylessQuery: [
    "Search queries go to this provider.",
    "搜索词会发给所选服务商。",
    "検索語はこのサービスに送信されます。",
    "El proveedor recibirá las consultas.",
    "Ce service reçoit les recherches.",
  ],
  dependents: [
    "Replacing or removing these credentials revokes access for {tools}.",
    "更换或移除凭据也会取消 {tools} 的授权。",
    "認証情報を変更または削除すると、{tools} のアクセス許可も取り消されます。",
    "Cambiar o eliminar estas credenciales revocará el acceso de {tools}.",
    "Remplacer ou supprimer ces identifiants révoquera aussi l’accès de {tools}.",
  ],
  removeSearch: [
    "Remove key and turn off search",
    "移除密钥并关闭搜索",
    "キーを削除して検索をオフにする",
    "Borrar clave y desactivar búsqueda",
    "Supprimer la clé et désactiver la recherche",
  ],
  active: ["Configured", "已配置", "設定済み", "Configurado", "Configuré"],
  key: [
    "API key or token",
    "API 密钥或令牌",
    "API キーまたはトークン",
    "Clave de API o token",
    "Clé API ou jeton",
  ],
  info: [
    "Keys stay in server memory until restart and are used only with the chosen service. Your first request tests the connection.",
    "密钥只在服务端内存中保留至重启，仅用于所选服务。首次请求时验证连接。",
    "キーは再起動までサーバーのメモリに保持され、選択したサービスでのみ使われます。最初のリクエストで接続を確認します。",
    "Las claves se guardan en la memoria del servidor hasta que se reinicie. Solo se usan con el servicio elegido. La primera solicitud comprueba la conexión.",
    "Clés gardées en mémoire jusqu’au redémarrage du serveur, uniquement pour le service choisi. La première requête teste la connexion.",
  ],
  persistent: [
    "This server encrypts your keys and restores them after a restart. You can remove them here. The first request tests the connection.",
    "密钥会在服务器上加密保存，重启后自动恢复。你可以在这里移除密钥。首次请求时验证连接。",
    "キーはサーバーで暗号化して保存され、再起動後に復元されます。ここで削除できます。最初のリクエストで接続を確認します。",
    "El servidor cifra las claves y las recupera al reiniciarse. Puedes borrarlas aquí. La primera solicitud comprueba la conexión.",
    "Le serveur chiffre les clés et les restaure au redémarrage. Vous pouvez les supprimer ici. La première requête teste la connexion.",
  ],
  query: [
    "Queries go to this provider. Switching providers or turning off search removes the current search key.",
    "搜索词会发给所选服务商。切换服务商或关闭搜索会移除当前搜索密钥。",
    "検索語はこのサービスに送信されます。サービスを切り替えるか検索をオフにすると、現在の検索キーは削除されます。",
    "El proveedor recibirá las consultas. Cambiar de proveedor o desactivar la búsqueda borra la clave actual.",
    "Ce service reçoit les recherches. Changer de fournisseur ou désactiver la recherche supprime la clé actuelle.",
  ],
  terms: [
    "Low-volume, noncommercial use only. Limited coverage. See terms.",
    "仅供低频、非商业使用，覆盖有限。查看条款。",
    "低頻度・非商用限定。検索範囲に限りがあります。利用規約",
    "Solo para uso ocasional y no comercial. Cobertura limitada. Condiciones",
    "Usage occasionnel non commercial. Couverture limitée. Conditions",
  ],
  warn: [
    "Possible secret detected. Nothing sent. Remove it from your message and enter it separately for a trusted service.",
    "检测到疑似密钥，已拦截发送。请从消息中删除，选择可信服务后单独输入。",
    "秘密情報の可能性があるため送信を止めました。メッセージから削除し、信頼できるサービスに別途入力してください。",
    "Posible secreto. No se envió. Bórralo del mensaje e introdúcelo por separado en un servicio de confianza.",
    "Secret possible. Envoi bloqué. Retirez-le du message et saisissez-le à part pour un service de confiance.",
  ],
  saving: ["Applying…", "应用中…", "適用中…", "Aplicando…", "Application…"],
  saved: [
    "Connection settings updated",
    "连接设置已更新",
    "接続設定を更新しました",
    "Conexión actualizada",
    "Paramètres de connexion mis à jour",
  ],
  save: ["Apply", "应用", "適用", "Aplicar", "Appliquer"],
  clear: [
    "Remove key",
    "移除密钥",
    "キーを削除",
    "Borrar clave",
    "Supprimer la clé",
  ],
  clearFields: [
    "Remove credentials",
    "移除全部凭据",
    "認証情報を削除",
    "Borrar credenciales",
    "Supprimer les identifiants",
  ],
  close: ["Close", "关闭", "閉じる", "Cerrar", "Fermer"],
  searchError: [
    "Couldn’t update search. Try again.",
    "更新搜索设置失败，请重试。",
    "検索設定を更新できませんでした。もう一度お試しください。",
    "No se pudo actualizar la búsqueda. Inténtalo de nuevo.",
    "Échec de la mise à jour de la recherche. Réessayez.",
  ],
  error: [
    "Unable to save. Check the service and key.",
    "保存失败，请检查服务和密钥。",
    "保存できません。サービスとキーをご確認ください。",
    "No se pudo guardar. Revisa el servicio y la clave.",
    "Échec de l’enregistrement. Vérifiez le service et la clé.",
  ],
};
function label(language, name) {
  return strings[name][["en", "zh", "ja", "es", "fr"].indexOf(language)];
}
export const connectionTitle = (language) => label(language, "title");

// Selecting a provider only previews it. Leaving a different provider's
// switch off must never revoke the current search key.
export function searchSwitch(language, item, checked = !!item?.active) {
  if (!item?.search || item.requires_key) return null;
  const changed = checked !== !!item.active;
  const state = checked ? "searchOn" : "searchOff";
  const pending = checked ? "enablePending" : "disablePending";
  return {
    checked,
    status: label(language, changed ? pending : state),
    change: changed ? { provider: checked ? item.id : "off" } : null,
  };
}

export function dependentWarning(language, item) {
  if (!Array.isArray(item?.dependents) || !item.dependents.length) return "";
  return label(language, "dependents").replace("{tools}", () =>
    item.dependents.join(language === "zh" || language === "ja" ? "、" : ", "),
  );
}

// The host determines the storage mode. Never infer it from the deployment URL.
export function connectionControls(language, persistent, item) {
  if (!(item?.requires_key || item?.fields)) return { notice: "" };
  const notice = label(language, persistent === true ? "persistent" : "info");
  if (!item.active) return { notice };
  return {
    notice,
    removeLabel: label(
      language,
      item.search ? "removeSearch" : item.fields ? "clearFields" : "clear",
    ),
    removal: item.search
      ? { provider: "off" }
      : { provider: item.id, clear: true },
  };
}
export function looksSensitive(text) {
  return /(?:\b(?:sk-|tvly-|gh[pousr]_|github_pat_|xox[baprs]-)[\w-]{14,}|\bBearer\s+[a-z\d._~+\/=-]{10,}|\beyJ[\w-]{8,}\.[\w-]{6,}\.[\w-]{6,}|(?:api[_ -]?key(?:[_ -]?id)?|access[_ -]?token|token|(?:client[_ -]?)?secret(?:[_ -]?key)?|password|密钥|令牌|密码)["']?\s*[:=：]\s*["']?[a-z\d._~+\/=-]{8,}|-----BEGIN (?:[A-Z]+ )?PRIVATE KEY-----)/i.test(
    text,
  );
}

function validBase(base, preset) {
  try {
    const url = new URL(base);
    const local =
      url.protocol === "http:" &&
      ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname) &&
      base === preset;
    const authority = /^https?:\/\/([^/]+)/i.exec(base)?.[1];
    return (
      (url.protocol === "https:" || local) &&
      !!authority &&
      !/[@%]|:$/.test(authority) &&
      url.port !== "0" &&
      !/[\s\\?#]/.test(base) &&
      !/\/chat\/completions\/*$/i.test(decodeURIComponent(url.pathname))
    );
  } catch {
    return false;
  }
}

export function guardMessages(language, enabled, refresh) {
  // Stop common accidental pastes before draft storage or a network request.
  function prevent(event) {
    event.preventDefault();
    event.stopImmediatePropagation();
    openConnections(language(), refresh, { warn: true, enabled: enabled() });
  }
  const selector = "textarea:not(.code), #board-note input:not([type=hidden])";
  document.addEventListener(
    "paste",
    (event) => {
      if (
        event.target.matches(selector) &&
        looksSensitive(event.clipboardData?.getData("text/plain") || "")
      )
        prevent(event);
    },
    true,
  );
  document.addEventListener(
    "submit",
    (event) => {
      if (
        [...event.target.querySelectorAll(selector)].some((field) =>
          looksSensitive(field.value),
        )
      )
        prevent(event);
    },
    true,
  );
}

export async function openConnections(
  language,
  refresh,
  { warn = false, enabled = true, initial = "" } = {},
) {
  if (document.querySelector("#connections")) return;
  const tr = (name) => label(language, name);
  const d = document.createElement("dialog");
  d.id = "connections";
  d.setAttribute("aria-label", tr("title"));
  d.innerHTML = `<form autocomplete="off">
    <div><strong>${tr("title")}</strong><button type="button" aria-label="${tr("close")}" class="dismiss">×</button></div>
    ${warn ? `<p role="alert">${tr("warn")}</p>` : ""}
    <select required hidden aria-label="${tr("pick")}"></select>
    <small class="target"></small>
    <fieldset hidden disabled>
      <label>${tr("base")}<input name="base" type="url" placeholder="https://api.example.com/v1" required maxlength="2048" autocomplete="off" autocapitalize="off" spellcheck="false"></label>
      <label>${tr("modelId")}<input name="model" type="text" required maxlength="256" autocomplete="off" autocapitalize="off" spellcheck="false"></label>
      <details class="model-limits" hidden>
        <summary>${tr("limits")}</summary>
        <small id="limits-hint">${tr("limitsHint")}</small>
        <label>${tr("context")}<input name="context_window" type="number" inputmode="numeric" min="8192" max="2000000" required disabled aria-describedby="limits-hint"></label>
        <label>${tr("output")}<input name="max_tokens" type="number" inputmode="numeric" min="1" required disabled aria-describedby="limits-hint"></label>
      </details>
    </fieldset>
    <small class="service-notice"></small><section class="credentials" hidden></section>
    <label class="single" hidden><span></span><input type="password" aria-describedby="credential-notice" autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="8192"></label>
    <small id="credential-notice" class="privacy"></small>
    <small class="dependent-warning"></small>
    <label class="search-switch" hidden>
      <span><b id="search-label"></b><small id="search-status" role="status"></small></span>
      <input type="checkbox" role="switch" aria-labelledby="search-label" aria-describedby="search-status">
    </label>
    <p hidden class="terms"><span></span> <a hidden href="https://mwmbl.org/terms" target="_blank" rel="noreferrer">${tr("terms")}</a></p>
    <small role="alert"></small>
    <div><button type="button" class="remove" hidden></button><button class="apply" hidden>${tr("save")}</button></div>
  </form>`;
  const el = (s) => d.querySelector(s);
  const select = el("select"),
    modelFields = el("fieldset"),
    base = el("input[name=base]"),
    model = el("input[name=model]"),
    limits = el(".model-limits"),
    windowSize = el("input[name=context_window]"),
    output = el("input[name=max_tokens]"),
    input = el(".single input"),
    toggle = el(".search-switch input"),
    save = el(".apply"),
    clear = el(".remove"),
    error = el("small[role=alert]");
  const credentials = el(".credentials");
  function wipeKeys() {
    for (const field of d.querySelectorAll("input[type=password]"))
      field.value = "";
  }
  document.body.append(d);
  d.onclose = () => {
    wipeKeys();
    d.remove();
  };
  el(".dismiss").onclick = () => d.close();
  d.showModal();
  if (!enabled) return;
  const send = async (body) => {
    const r = await fetch("/api/connections", {
      method: body ? "POST" : "GET",
      headers: { "X-Mimico": "console", "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
    });
    if (!r.ok) throw Error();
    return r.json();
  };
  let data;
  try {
    data = await send();
  } catch {
    error.textContent = tr("error");
    return;
  }
  if (!d.open) return;
  const choices = [];
  if (data.model)
    choices.push({
      id: "model",
      name: [tr("model"), data.model.id].filter(Boolean).join(" · "),
      requires_key: true,
      active: data.connected,
    });
  for (const item of data.tools)
    choices.push({
      id: "tool/" + item.id,
      name: item.id,
      host: item.host,
      requires_key: true,
      active: item.connected,
    });
  for (const item of data.services || []) choices.push(item);
  if (data.search) {
    for (const p of data.search.providers.filter((p) => p.available))
      choices.push({
        ...p,
        providerName: p.name,
        name: tr("search") + " · " + p.name,
        search: true,
        active: p.id === data.search.provider,
      });
  }
  const paidSearch = choices.some((c) => c.search && c.active && c.requires_key);
  if (paidSearch) choices.push({ id: "off", name: tr("removeSearch") });
  if (!choices.length) {
    el(".privacy").textContent = tr("empty");
    return;
  }
  select.hidden = false;
  select.add(new Option(tr("pick"), ""));
  for (const choice of choices)
    select.add(
      new Option(
        choice.name + (choice.active ? " · " + tr("active") : ""),
        choice.id,
      ),
    );
  let removal;
  let limitsEdited;
  let searchDraft;
  function updateSwitch(item, checked) {
    searchDraft = searchSwitch(language, item, checked);
    el(".search-switch").hidden = !searchDraft;
    save.disabled = !!searchDraft && !searchDraft.change;
    if (!searchDraft) return;
    toggle.checked = searchDraft.checked;
    el("#search-label").textContent = tr("useProvider").replace(
      "{provider}",
      item.providerName,
    );
    el("#search-status").textContent = searchDraft.status;
    error.textContent = "";
  }
  function syncModel() {
    const same =
      base.value.trim().replace(/\/+$/, "") === data.model.base &&
      model.value.trim() === data.model.id;
    input.required = !(same && data.connected && !limits.hidden);
    el(".single span").textContent = tr(
      input.required ? "modelKey" : "keepKey",
    );
    if (limits.hidden || limitsEdited) return;
    const initial = same ? data.model : data.model_defaults;
    windowSize.value = initial.context_window;
    output.value = initial.max_tokens;
    output.max = Math.floor(windowSize.valueAsNumber / 2);
  }
  for (const field of [windowSize, output]) {
    field.oninvalid = () => {
      limits.open = true;
    };
    field.oninput = () => {
      limitsEdited = true;
      output.max = Math.floor(windowSize.valueAsNumber / 2);
      error.textContent = "";
    };
  }
  function change() {
    const item = choices.find((c) => c.id === select.value);
    const isModel = item?.id === "model";
    error.textContent = "";
    wipeKeys();
    modelFields.disabled = modelFields.hidden = !isModel;
    base.value = isModel ? data.model.base : "";
    model.value = isModel ? data.model.id : "";
    limitsEdited = limits.open = false;
    limits.hidden =
      windowSize.disabled =
      output.disabled =
        !isModel || !data.model_defaults;
    el(".single span").textContent = tr("key");
    credentials.replaceChildren();
    credentials.hidden = !item?.fields;
    el(".service-notice").textContent =
      item?.notice?.[language] || item?.notice?.en || "";
    for (const [id, title] of Object.entries(item?.fields || {})) {
      const label = document.createElement("label"),
        field = input.cloneNode(false);
      label.textContent = title;
      field.dataset.field = id;
      field.required = true;
      label.append(field);
      credentials.append(label);
    }
    el(".target").textContent = isModel ? tr("trust") : item?.host || "";
    el(".dependent-warning").textContent = dependentWarning(language, item);
    input.required = !!item?.requires_key;
    el(".single").hidden = !input.required;
    if (isModel) syncModel();
    updateSwitch(item);
    toggle.onchange = () => updateSwitch(item, toggle.checked);
    el(".terms").hidden = !item?.search;
    el(".terms span").textContent = tr(
      searchDraft && !paidSearch ? "keylessQuery" : "query",
    );
    el(".terms a").hidden = item?.id !== "mwmbl";
    const controls = connectionControls(language, data.persistent, item);
    el(".privacy").textContent = controls.notice;
    removal = controls.removal;
    clear.hidden = !removal;
    clear.textContent = controls.removeLabel || "";
    save.hidden = !item;
    if (isModel && !base.value) base.focus();
    else if (isModel && !model.value) model.focus();
    else if (input.required) input.focus();
    else credentials.querySelector("input")?.focus();
  }
  select.value = choices.some((c) => c.id === initial) ? initial : "";
  select.onchange = change;
  for (const field of [base, model])
    field.oninput = () => {
      wipeKeys();
      error.textContent = "";
      if (looksSensitive(field.value)) {
        field.value = "";
        error.textContent = tr("wrongField");
      }
      syncModel();
    };
  change();
  async function apply(remove) {
    if (save.disabled || !select.value || (remove && !removal)) return;
    const fields = [...credentials.querySelectorAll("input")];
    const body = { provider: select.value };
    if (remove) Object.assign(body, removal);
    else if (searchDraft) Object.assign(body, searchDraft.change);
    else if (fields.length)
      body.fields = Object.fromEntries(
        fields.map((field) => [field.dataset.field, field.value.trim()]),
      );
    else {
      body.key = el(".single").hidden ? "" : input.value.trim();
      if (input.required && !body.key) {
        input.value = "";
        input.reportValidity();
        return;
      }
      if (body.provider === "model") {
        body.base = base.value.trim();
        body.model = model.value.trim();
        if (!limits.hidden && (limitsEdited || !body.key)) {
          body.context_window = windowSize.valueAsNumber;
          body.max_tokens = output.valueAsNumber;
        }
        if (
          [body.base, body.model].some(
            (text) =>
              looksSensitive(text) ||
              (body.key.length >= 8 && text.includes(body.key)),
          )
        ) {
          wipeKeys();
          error.textContent = tr("wrongField");
          return;
        }
        if (!validBase(body.base, data.model.base)) {
          error.textContent = tr("invalidBase");
          base.focus();
          return;
        }
        if (!body.model) {
          model.value = "";
          model.reportValidity();
          return;
        }
      }
    }
    save.disabled = clear.disabled = select.disabled = toggle.disabled = true;
    for (const field of d.querySelectorAll("input")) field.readOnly = true;
    save.textContent = tr("saving");
    wipeKeys();
    try {
      await send(body);
      d.close();
      await refresh(tr("saved"));
    } catch {
      error.textContent = tr(searchDraft ? "searchError" : "error");
    } finally {
      for (const field of d.querySelectorAll("input")) field.readOnly = false;
      save.disabled = clear.disabled = select.disabled = toggle.disabled = false;
      save.textContent = tr("save");
    }
  }
  el("form").onsubmit = (e) => {
    e.preventDefault();
    apply(false);
  };
  clear.onclick = () => apply(true);
}
