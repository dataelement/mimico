// OAuth credentials go only to the host. The browser visits the reviewed
// authorization endpoint after the host has prepared a one-time PKCE flow.
import { lang } from "./i18n.js";

const column = ["en", "zh", "ja", "es", "fr"].indexOf(lang);
const strings = {
  review: [
    "Review access",
    "查看授权",
    "アクセスを確認",
    "Revisar acceso",
    "Vérifier l’accès",
  ],
  signIn: [
    "Continue to sign in",
    "前往服务商授权",
    "ログインに進む",
    "Iniciar sesión",
    "Se connecter",
  ],
  approve: [
    "Allow access",
    "允许访问",
    "許可する",
    "Permitir acceso",
    "Autoriser l’accès",
  ],
  trust: [
    "Verify all three addresses with the provider. Once approved, Mimico can make repeated requests to this API with parameters and content it chooses.",
    "请对照服务商官方文档核对三个地址。授权后，Mimico 可自行决定请求参数和内容，多次调用此接口。",
    "提供元の資料で 3 つの宛先を確認してください。許可後、Mimico はパラメーターと内容を決めてこの API を繰り返し呼び出せます。",
    "Verifica las tres direcciones con el proveedor. Una vez autorizado, Mimico podrá llamar a esta API varias veces y elegir los parámetros y el contenido.",
    "Vérifiez les trois adresses auprès du fournisseur. Une fois autorisé, Mimico pourra appeler cette API plusieurs fois et choisir les paramètres et le contenu.",
  ],
  authorize: [
    "Sign-in page",
    "登录授权页",
    "ログインページ",
    "Página de acceso",
    "Page de connexion",
  ],
  token: [
    "Token endpoint",
    "令牌接口",
    "トークン発行先",
    "URL del token",
    "Adresse d’échange de jetons",
  ],
  scopes: [
    "Requested permissions",
    "申请的权限",
    "要求する権限",
    "Permisos solicitados",
    "Autorisations demandées",
  ],
  defaults: [
    "Provider defaults",
    "服务商默认权限",
    "提供元の既定の権限",
    "Permisos predeterminados",
    "Autorisations par défaut",
  ],
  callback: [
    "Register this exact callback URL in your app settings with the provider.",
    "在服务商的应用设置中，原样填入以下回调地址（Callback URL），再将应用凭据填到下方。",
    "提供元のアプリ設定にこのコールバック URL をそのまま登録してください。",
    "Registra esta URL de retorno exacta en los ajustes de la aplicación del proveedor.",
    "Enregistrez cette URL de rappel à l’identique dans les paramètres de l’application du fournisseur.",
  ],
  copy: ["Copy URL", "复制地址", "URL をコピー", "Copiar URL", "Copier l’URL"],
  copied: ["Copied", "已复制", "コピーしました", "Copiada", "Copiée"],
  selected: [
    "Select and copy the URL",
    "请选中并复制地址",
    "URL を選択してコピー",
    "Selecciona y copia la URL",
    "Sélectionnez et copiez l’URL",
  ],
  reuse: [
    "Use the account connected to {0} for this operation. Approve only if you trust the destination.",
    "此操作将使用 {0} 已连接的账号。请确认目标地址可信后再授权。",
    "この操作には {0} に接続したアカウントを使います。信頼できる宛先のみ許可してください。",
    "Esta operación usará la cuenta conectada a {0}. Aprueba solo si confías en el destino.",
    "Cette opération utilisera le compte associé à {0}. N’autorisez que les destinations de confiance.",
  ],
  missing: [
    "Connect {0} first, then return to approve this operation.",
    "请先连接 {0}，再回来授权此操作。",
    "先に {0} に接続し、その後でこの操作を許可してください。",
    "Conecta {0} antes de autorizar esta operación.",
    "Connectez d’abord {0}, puis autorisez cette opération.",
  ],
  dependents: [
    "Reconnecting or revoking access will also disconnect these tools",
    "重新连接或撤销授权后，以下工具也将断开连接",
    "再接続または許可の取り消しで、次のツールも切断されます",
    "Si vuelves a conectar o revocas el acceso, también se desconectarán estas herramientas",
    "Une reconnexion ou une révocation déconnectera aussi ces outils",
  ],
  localOnly: [
    "Open this console over HTTPS or on localhost to sign in.",
    "请通过 HTTPS 或本机回环地址打开控制台后再授权。",
    "HTTPS または localhost でコンソールを開いてログインしてください。",
    "Abre esta consola mediante HTTPS o localhost para iniciar sesión.",
    "Ouvrez la console via HTTPS ou localhost pour vous connecter.",
  ],
  success: [
    "Authorization complete. Check your connected tools here.",
    "授权成功，可在这里查看已连接的工具。",
    "認証が完了しました。接続済みのツールをご確認ください。",
    "Autorización completada. Revisa aquí tus herramientas conectadas.",
    "Autorisation terminée. Consultez vos outils connectés ici.",
  ],
  denied: [
    "Access denied. No new access was granted.",
    "你已拒绝授权，未新增权限。",
    "許可を拒否しました。権限は追加されていません。",
    "Acceso denegado. No se concedieron permisos nuevos.",
    "Accès refusé. Aucune autorisation ajoutée.",
  ],
  error: [
    "Authorization failed or expired. Check the app settings and try again.",
    "授权失败或已过期。请核对服务商应用设置后重试。",
    "認証に失敗したか期限が切れました。アプリの設定を確認して再試行してください。",
    "La autorización falló o caducó. Revisa la configuración de la aplicación y vuelve a intentarlo.",
    "L’autorisation a échoué ou a expiré. Vérifiez les paramètres de l’application et réessayez.",
  ],
};
export const oauthText = (key, name) =>
  strings[key][column].replace("{0}", () => name);

export function oauthReturn() {
  const result = /^#oauth\/(success|denied|error)$/.exec(location.hash);
  if (!result) return;
  history.replaceState(null, "", "/#tools");
  return oauthText(result[1]);
}

function callbackURL(c) {
  const url = new URL(c.redirect_path, location.origin);
  if (url.origin !== location.origin || url.pathname !== c.redirect_path)
    throw Error(oauthText("error"));
  return url.href;
}

function providerURL(raw) {
  const url = new URL(raw);
  if (url.protocol !== "https:" || url.username || url.password || url.hash)
    throw Error(oauthText("error"));
  return url;
}

function address(key, raw, esc) {
  const url = providerURL(raw);
  return `<div>${oauthText(key)}<code dir="ltr">https://<strong>${esc(url.host)}</strong>${esc(url.pathname)}</code></div>`;
}

function tags(items, esc) {
  return `<div class="oauth-tags">${items.map((item) => `<code dir="ltr">${esc(item)}</code>`).join("")}</div>`;
}

export function oauthFields(c, revoke, esc) {
  const auth = c.oauth2;
  if (!auth) return "";
  const warning = c.dependents?.length
    ? `<div class="orange">${oauthText("dependents")}${tags(c.dependents, esc)}</div>`
    : "";
  if (revoke) return warning;
  const scopes = auth.scopes ?? c.scopes;
  const permissions = `<div>${oauthText("scopes")}${tags(scopes?.length ? scopes : [oauthText("defaults")], esc)}</div>`;
  if (auth.connection)
    return `<div>${esc(oauthText(c.source_connected ? "reuse" : "missing", auth.connection))}</div>${permissions}`;
  if (
    location.protocol !== "https:" &&
    !["localhost", "127.0.0.1", "[::1]"].includes(location.hostname)
  )
    return `<p class="orange">${oauthText("localOnly")}</p>`;
  return `${warning}
    <div class="oauth-provider">
      <p>${oauthText("trust")}</p>
      ${address("authorize", auth.authorization_url, esc)}
      ${address("token", auth.token_url, esc)}
      ${permissions}
    </div>
    <div>
      <p>${oauthText("callback")}</p>
      <div class="oauth-redirect"><code dir="ltr">${esc(callbackURL(c))}</code>
        <button type="button" class="tiny">${oauthText("copy")}</button>
      </div>
    </div>
    <div class="oauth-app">
      <label>Client ID<input type="text" pattern="[!-~]+" required autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="8192"></label>
      ${auth.client_auth === "none" ? "" : '<label>Client Secret<input type="password" pattern="[!-~]+" required autocomplete="off" autocapitalize="off" spellcheck="false" maxlength="8192"></label>'}
    </div>`;
}

export function bindCopy(form) {
  const button = form.querySelector(".oauth-redirect button");
  if (!button) return;
  const code = form.querySelector(".oauth-redirect code");
  button.onclick = async () => {
    try {
      await navigator.clipboard.writeText(code.textContent);
      button.textContent = oauthText("copied");
    } catch {
      window.getSelection()?.selectAllChildren(code);
      button.textContent = oauthText("selected");
    }
  };
}

export function visitProvider(c, raw) {
  const approved = providerURL(c.oauth2.authorization_url);
  const url = providerURL(raw);
  const redirect = url.searchParams.getAll("redirect_uri");
  if (
    url.origin !== approved.origin ||
    url.pathname !== approved.pathname ||
    redirect.length !== 1 ||
    redirect[0] !== callbackURL(c)
  )
    throw Error(oauthText("error"));
  location.assign(url.href);
}
