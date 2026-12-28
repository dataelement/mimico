import { lang, t } from "./i18n.js";
import { bindCopy, oauthFields, oauthText, visitProvider } from "./oauth.js";

// Only connection requests published by the server can open this form.
// Agent messages, tool names and descriptions are never interpreted as HTML.
const column = ["en", "zh", "ja", "es", "fr"].indexOf(lang);
const copy = {
  rejected: [
    "The service rejected these credentials. Check the token and its permissions.",
    "服务未接受这组凭据，请核对令牌及其权限。",
    "サービスが認証情報を拒否しました。トークンと権限を確認してください。",
    "El servicio rechazó las credenciales. Comprueba el token y sus permisos.",
    "Le service a refusé ces identifiants. Vérifiez le jeton et ses autorisations.",
  ],
  request: [
    "Tool access requested",
    "工具需要授权",
    "ツールの接続リクエスト",
    "Solicitud de acceso",
    "Demande d’accès",
  ],
  connect: [
    "Connect {0}",
    "连接 {0}",
    "{0} を接続",
    "Conectar {0}",
    "Connecter {0}",
  ],
  decline: ["Decline", "拒绝", "拒否", "Rechazar", "Refuser"],
  replace: [
    "Replace credentials",
    "更换凭据",
    "認証情報を変更",
    "Cambiar credenciales",
    "Remplacer les identifiants",
  ],
  revoke: [
    "Revoke access to {0}",
    "撤销对 {0} 的授权",
    "{0} の接続を解除",
    "Revocar acceso a {0}",
    "Révoquer l’accès à {0}",
  ],
  effect: [
    "Mimico will lose access through this connection. This won’t undo previous requests or invalidate the key at the provider.",
    "Mimico 将无法再通过此连接调用接口。已发出的请求不会撤回，服务商处的密钥仍然有效。",
    "この接続は使えなくなります。送信済みのリクエストは取り消されず、サービス側のキーは有効なままです。",
    "Mimico perderá el acceso por esta conexión. No se anulan las solicitudes anteriores ni la clave del proveedor.",
    "Mimico perdra cet accès. Les requêtes précédentes ne seront pas annulées et la clé restera valide chez le fournisseur.",
  ],
  access: [
    "Check the domain. Once connected, Mimico can send requests to this endpoint automatically, choosing the parameters and request body.",
    "请核对域名。连接后，Mimico 可自行决定请求参数和内容，自动调用此接口。",
    "ドメインを確認してください。接続すると、Mimico はパラメーターや本文を決めてこの宛先に自動でリクエストを送れます。",
    "Revisa el dominio. Al conectarse, Mimico podrá enviar solicitudes automáticamente a este destino y elegir sus parámetros y contenido.",
    "Vérifiez le domaine. Après connexion, Mimico pourra envoyer automatiquement des requêtes à cette adresse et en choisir les paramètres et le contenu.",
  ],
  token: [
    "Access token",
    "访问令牌",
    "アクセストークン",
    "Token de acceso",
    "Jeton d’accès",
  ],
  apiKey: ["API key", "API 密钥", "API キー", "Clave de API", "Clé API"],
  secret: [
    "API secret",
    "API 密钥（Secret）",
    "API シークレット",
    "Secreto de API",
    "Secret API",
  ],
  bearer: [
    "Omit the Bearer prefix.",
    "无需填写 Bearer 前缀。",
    "Bearer は不要です。",
    "Omite el prefijo Bearer.",
    "Omettez le préfixe Bearer.",
  ],
  persistent: [
    "Credentials are encrypted on the server and kept out of chat.",
    "凭据由服务器加密保存，不会进入对话。",
    "認証情報はサーバーに暗号化して保存され、チャットには送信されません。",
    "Las credenciales se guardan cifradas en el servidor y no aparecen en el chat.",
    "Les identifiants sont chiffrés sur le serveur et restent hors du chat.",
  ],
  temporary: [
    "Credentials stay out of chat and are cleared when the server restarts.",
    "凭据不会进入对话，服务重启后需重新填写。",
    "認証情報はチャットには送信されず、サーバーの再起動時に消去されます。",
    "Las credenciales no llegan al chat y se borran al reiniciar el servidor.",
    "Les identifiants restent hors du chat et sont effacés au redémarrage du serveur.",
  ],
  failure: [
    "Couldn’t update the connection. Close this window and check the latest request.",
    "连接更新失败。请关闭弹窗并核对最新的授权请求。",
    "接続を更新できませんでした。閉じて最新のリクエストを確認してください。",
    "No se pudo actualizar la conexión. Cierra la ventana y revisa la última solicitud.",
    "Mise à jour impossible. Fermez cette fenêtre et vérifiez la dernière demande.",
  ],
};
const tr = (key, value) => copy[key][column].replace("{0}", () => value);

export const pendingLabel = tr("request");
export function pendingConnections(state) {
  return (state.tool_connections || []).filter(
    (c) => c.requested && !c.connected,
  );
}

function endpoint(c, esc) {
  const url = new URL(c.url);
  if (
    url.protocol !== "https:" ||
    url.username ||
    url.password ||
    url.search ||
    url.hash
  )
    throw Error(tr("failure"));
  return `<div class="tool-endpoint" dir="ltr"><b>${esc(c.method)}</b><span>https://<strong>${esc(url.host)}</strong><wbr>${esc(url.pathname)}</span></div>`;
}

export function connectionCard(c, { btn, esc, ic }, inChat = false) {
  const linked = c.oauth2?.connection;
  const connect = c.oauth2 ? oauthText("review") : tr("connect", c.name);
  const status = c.connected
    ? t("已配置")
    : c.requested
      ? pendingLabel
      : t("未配置");
  return `<section class="tool-connection ${inChat ? "tool-request" : "row"}">
    <div class="grow">
      <small>${ic("key", 15)} ${c.rejected ? tr("rejected") : status}${c.oauth2 ? " · OAuth 2.0" : ""}</small>
      <h3><bdi>${esc(c.title)}</bdi>${inChat ? "" : ` <small>${esc(c.name)}</small>`}</h3>
      ${endpoint(c, esc)}
    </div>
    <div class="tool-actions">${
      c.connected
        ? btn(t("撤销"), "tool-revoke:" + c.name, "ghost tiny")
        : c.requested
          ? btn(tr("decline"), "tool-decline:" + c.name, "ghost tiny")
          : ""
    }
      ${linked && c.connected ? "" : btn(c.connected && !c.oauth2 ? tr("replace") : connect, "tool-connect:" + c.name, c.connected ? "tiny" : "primary tiny")}
    </div>
  </section>`;
}

function credentialField(field, esc) {
  const bearer = field.scheme === "bearer";
  let label = esc(field.header);
  if (bearer) label = tr("token");
  else if (/key$/i.test(field.header)) label = tr("apiKey") + " · " + label;
  else if (/secret$/i.test(field.header)) label = tr("secret") + " · " + label;
  else if (/token$/i.test(field.header)) label = tr("token") + " · " + label;
  return `<label>${label}
    <input type="password" required maxlength="8192" autocomplete="off" autocapitalize="off" spellcheck="false" pattern="[!-~]+">
    ${bearer ? `<small>${tr("bearer")}</small>` : ""}
  </label>`;
}

export async function editConnection(
  c,
  action,
  { modal, close, btn, esc, api, refresh, toast },
) {
  if (!c || !c.revision) return toast(tr("failure"));
  const route = "tool-connections/" + encodeURIComponent(c.name);
  if (action === "tool-decline") {
    try {
      await api(route, { revision: c.revision, clear: true });
      await refresh();
      toast(t("操作成功"));
    } catch {
      toast(tr("failure"));
    }
    return;
  }
  const revoke = action === "tool-revoke";
  const linked = !revoke && c.oauth2?.connection;
  const start = !revoke && c.oauth2 && !linked;
  let submit = c.connected ? tr("replace") : tr("connect", c.name);
  if (revoke) submit = t("撤销");
  else if (linked) submit = oauthText("approve");
  else if (start) submit = oauthText("signIn");
  modal(
    tr(revoke ? "revoke" : "connect", c.name),
    `<form id="tool-credentials" class="pad list" autocomplete="off">
      <div><h3><bdi>${esc(c.title)}</bdi></h3><p class="sub"><bdi>${esc(c.description)}</bdi></p></div>
      ${endpoint(c, esc)}
      ${start ? "" : `<p>${tr(revoke ? "effect" : "access")}</p>`}
      ${oauthFields(c, revoke, esc)}
      ${
        revoke
          ? ""
          : (c.oauth2
              ? ""
              : c.fields.map((f) => credentialField(f, esc)).join("")) +
            `<small>${tr(c.persistent ? "persistent" : "temporary")}</small>`
      }
      <div role="alert" class="danger" hidden></div>
      <div class="actions">${btn(t("取消"), "close", "ghost")}
        <button type="submit" class="${revoke ? "danger" : "primary"}">${esc(submit)}</button>
      </div>
    </form>`,
  );
  const form = document.querySelector("#tool-credentials");
  const button = form.querySelector("[type=submit]");
  const error = form.querySelector("[role=alert]");
  const inputs = [...form.querySelectorAll("input")];
  if ((linked && !c.source_connected) || (start && !inputs.length)) {
    button.hidden = true;
    button.disabled = true;
    return;
  }
  if (start) bindCopy(form);
  form.onsubmit = async (event) => {
    event.preventDefault();
    if (button.disabled) return;
    button.disabled = true;
    error.hidden = true;
    const data = { revision: c.revision };
    if (revoke) data.clear = true;
    else if (linked) data.approve = true;
    else if (start) {
      data.client_id = inputs[0].value;
      data.client_secret = inputs[1]?.value || "";
    } else {
      data.fields = Object.fromEntries(
        inputs.map((input, i) => [c.fields[i].header, input.value]),
      );
    }
    for (const input of inputs) {
      input.value = "";
      input.disabled = true;
    }
    try {
      const result = await api(start ? route + "/oauth/start" : route, data);
      if (start) {
        // Never navigate if the user cancelled while the server prepared the flow.
        if (form.isConnected) {
          visitProvider(c, result.authorization_url);
          close();
        }
        return;
      }
      if (form.isConnected) close();
      await refresh();
      toast(t("操作成功"));
    } catch {
      // Provider errors can reflect a credential. Show only a local message.
      error.textContent = start ? oauthText("error") : tr("failure");
      error.hidden = false;
      for (const input of inputs) input.disabled = false;
      button.disabled = false;
    }
  };
}
