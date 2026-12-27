import { t } from "./i18n.js";

export function runtimeLabel(runtime) {
  return runtime === "dsh" ? "DSH" : runtime;
}

// "native" is the wire value for an internal agent on both host types.
// The optional Docker worker is separate from the persistent DSH profile.
export function runtimeOptions(root, harness) {
  const dsh = root.runtime === "dsh";
  return {
    native: dsh ? "DSH · Docker" : t("本机"),
    codex: t("Codex · 外部设备"),
    claude: t("Claude Code · 外部设备"),
    ...(harness && !dsh
      ? { "deepseek-harness": "DeepSeek Harness · Docker" }
      : {}),
  };
}

export function dshDetails() {
  return `<details class="fold"><summary>${t("DSH 配置与插件")}</summary>
  <div class="row"><div class="grow"><small>${t("运行配置")}</small>
    <h3>sdk-minimal + mimico</h3></div></div>
  <div class="row"><div class="grow"><small>${t("内置插件")}</small>
    <p>console · live-context · revisions</p></div></div>
  <div class="row"><div class="grow"><small>${t("工作区插件入口")}</small>
    <pre>/work/mimico-plugin.mjs</pre>
    <p class="sub">${t("智能体可在自己的工作区编辑此模块并导出 apply(ctx)。更改在下次唤醒时生效。")}</p></div></div>
  </details>`;
}
