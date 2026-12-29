import { t, lang } from "./i18n.js";
import { runtimeLabel } from "./runtime-ui.js";

// Derive the island from the current inventory. Never count inactive versions
// or replay previous events to invent buildings that no longer exist.
export function islandInventory({ agents, assets, environment }) {
  const agentsHere = agents.filter(
    (a) => a.id !== "root" && !a.sample && a.status !== "stopped",
  );
  const tools = [],
    apps = [],
    versions = new Map();
  for (const asset of assets) {
    if (asset.kind === "runtime" || asset.example_id) continue;
    versions.set(asset.name, (versions.get(asset.name) || 0) + 1);
    if (!asset.active) continue;
    if (asset.kind === "app") apps.push(asset);
    if (asset.kind === "tool") tools.push(asset);
  }
  return { agents: agentsHere, tools, apps, versions, environment };
}

export const locations = {
  all: t("Mimico 的浮岛"),
  agents: t("岛上的伙伴"),
  tools: t("工具工坊"),
  apps: t("看板观测站"),
};

const customTools = (n) =>
  n === 1 ? t("1 件自建工具") : t("{0} 件自建工具", n);
const externalTools = (n) =>
  n === 1 ? t("1 个外部接口") : t("{0} 个外部接口", n);

// Position from the island's centre in the same pixel grid as art/valley.svg.
// Retain a predictable number of hit targets even with a large inventory.
export function islandMarkers(state, { esc, statuses }) {
  const { agents, tools, apps, environment } = islandInventory(state);

  function marker(type, sprite, x, label, command, count = "", status = "") {
    return `<button type="button" class="island-marker ${type}" data-cmd="${esc(command)}"
      style="--x:${x}" aria-label="${esc(label)}" data-status="${esc(status)}">
      <img alt="" src="art/${sprite}.svg">
      ${count ? `<span aria-hidden="true" class="island-count">${count}</span>` : ""}
      <span aria-hidden="true" class="island-label">${esc(label)}</span>
    </button>`;
  }

  let html = marker("waypost", "waypost", -74, t("探索浮岛"), "island:all");
  const total = tools.length + environment.length;
  if (total) {
    const label = [
      tools.length && customTools(tools.length),
      environment.length && externalTools(environment.length),
    ]
      .filter(Boolean)
      .join(["zh", "ja"].includes(lang) ? "、" : ", ");
    html += marker(
      "workshop",
      "workshop",
      -56,
      locations.tools + " · " + label,
      "island:tools",
      total > 1 ? total : "",
    );
  }
  const slots = [-24, 24, 0];
  agents.slice(0, slots.length).forEach((a, index) => {
    const grouped = index === slots.length - 1 && agents.length > slots.length;
    const asleep = ["paused", "sleeping"].includes(a.status);
    html += marker(
      "companion",
      asleep ? "rest" : "avatar",
      slots[index],
      grouped
        ? t("查看全部 {0} 个伙伴", agents.length)
        : a.name + " · " + (statuses[a.status] || a.status),
      grouped ? "island:agents" : "agent:" + a.id,
      grouped ? "+" + (agents.length - slots.length) : "",
      a.status,
    );
  });
  if (apps.length) {
    html += marker(
      "observatory",
      "observatory",
      56,
      locations.apps +
        " · " +
        (apps.length === 1 ? apps[0].title : t("{0} 张看板", apps.length)),
      "island:apps",
      apps.length > 1 ? apps.length : "",
    );
  }
  return html;
}

export function islandDirectory(state, section, { esc, badge, btn, ic, boardLink }) {
  const { agents, tools, apps, environment, versions } = islandInventory(state);

  function entry(command, name, detail, right) {
    return `<button type="button" class="row island-entry" data-cmd="${esc(command)}">
      <span class="grow"><strong class="cut">${esc(name)}</strong><small class="cut">${esc(detail)}</small></span>
      ${right}${ic("next", 15)}</button>`;
  }

  function assetEntry(a) {
    const count = versions.get(a.name);
    const history = count > 1 ? " · " + t("共 {0} 个版本", count) : "";
    const info = a.name + " · " + t("当前 v{0}", a.id) + history;
    if (a.kind === "tool")
      return entry("version:" + a.id, a.title, info, ic("tools"));
    const content = `<span class="grow"><strong class="cut">${esc(a.title)}</strong><small class="cut">${esc(info)}</small></span>${ic("goto")}`;
    return `<div class="island-board">${boardLink(a.id, a.title, "row island-entry", content)}
      ${btn(t("版本"), "version:" + a.id, "tiny", "code")}</div>`;
  }

  function group(key, sprite, explanation, content, action) {
    if (section !== "all" && section !== key) return "";
    return `<section class="island-section">
      <div class="island-header"><img alt="" width="39" src="art/${sprite}.svg">
      <div class="grow"><h3>${locations[key]}</h3><small>${explanation}</small></div>
      ${action}</div>${content}</section>`;
  }

  return (
    group(
      "agents",
      "avatar",
      !agents.length
        ? t("创建智能体，岛上会多一位伙伴。")
        : agents.length === 1
          ? t("1 个伙伴在岛上")
          : t("{0} 个伙伴在岛上", agents.length),
      agents
        .map((a) =>
          entry(
            "agent:" + a.id,
            a.name,
            runtimeLabel(a.runtime),
            badge(a.status),
          ),
        )
        .join(""),
      btn(t("创建"), "spawn", "tiny", "plus"),
    ) +
    group(
      "tools",
      "workshop",
      tools.length || environment.length
        ? customTools(tools.length) + " · " + externalTools(environment.length)
        : t("发布工具或接入外部接口后，工坊会亮起。"),
      tools.map(assetEntry).join("") +
        environment
          .map(
            (a) => `<details class="island-external">
        <summary>${esc(a.name)} <small>${t("外部接口")}</small></summary>
        <p class="sub">${esc(a.description)}</p></details>`,
          )
          .join(""),
      btn(t("新工具"), "newtool", "tiny", "plus"),
    ) +
    group(
      "apps",
      "observatory",
      !apps.length
        ? t("发布自建看板，点亮观测站。")
        : apps.length === 1
          ? t("1 张自建看板")
          : t("{0} 张自建看板", apps.length),
      apps.map(assetEntry).join(""),
      btn(t("新看板"), "newapp", "tiny", "plus"),
    ) +
    `<p class="island-note">${t("浮岛只展示当前成员与能力，示例和已停止的伙伴不计入。")}</p>`
  );
}
