// Derive the island from the current inventory. Never count inactive versions
// or replay previous events to invent buildings that no longer exist.
export function islandInventory({ agents, assets, examples, environment }) {
  const demos = new Set(examples.map((item) => item.id));
  const agentsHere = agents.filter(
    (a) => a.id !== "root" && !a.sample && a.status !== "stopped",
  );
  const tools = [],
    apps = [],
    versions = new Map();
  for (const asset of assets) {
    if (
      asset.kind === "runtime" ||
      (asset.kind === "app" && demos.has(asset.name))
    )
      continue;
    versions.set(asset.name, (versions.get(asset.name) || 0) + 1);
    if (!asset.active) continue;
    if (asset.kind === "app") apps.push(asset);
    if (asset.kind === "tool") tools.push(asset);
  }
  return { agents: agentsHere, tools, apps, versions, environment };
}

export const locations = {
  all: "Mimico 的浮岛",
  agents: "岛上的伙伴",
  tools: "工具工坊",
  apps: "看板观测站",
};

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

  let html = marker("waypost", "waypost", -74, "探索浮岛", "island:all");
  const total = tools.length + environment.length;
  if (total) {
    const label = [
      tools.length && `${tools.length} 件自建工具`,
      environment.length && `${environment.length} 个外部接口`,
    ]
      .filter(Boolean)
      .join("、");
    html += marker(
      "workshop",
      "workshop",
      -56,
      "工具工坊 · " + label,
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
        ? `查看全部 ${agents.length} 个伙伴`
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
      "看板观测站 · " +
        (apps.length === 1 ? apps[0].title : apps.length + " 张看板"),
      "island:apps",
      apps.length > 1 ? apps.length : "",
    );
  }
  return html;
}

export function islandDirectory(state, section, { esc, badge, btn, ic }) {
  const { agents, tools, apps, environment, versions } = islandInventory(state);

  function entry(command, name, detail, right) {
    return `<button type="button" class="row island-entry" data-cmd="${esc(command)}">
      <span class="grow"><strong class="cut">${esc(name)}</strong><small class="cut">${esc(detail)}</small></span>
      ${right}${ic("next", 15)}</button>`;
  }

  function assetEntry(a) {
    const count = versions.get(a.name);
    const history = count > 1 ? " · 共 " + count + " 个版本" : "";
    const info = a.name + " · 当前 v" + a.id + history;
    if (a.kind === "tool")
      return entry("version:" + a.id, a.title, info, ic("tools"));
    return `<div class="island-board">${entry("open:" + a.id, a.title, info, ic("goto"))}
      ${btn("版本", "version:" + a.id, "tiny", "code")}</div>`;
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
      agents.length
        ? agents.length + " 个伙伴在岛上"
        : "创建智能体，岛上会多一位伙伴。",
      agents
        .map((a) => entry("agent:" + a.id, a.name, a.runtime, badge(a.status)))
        .join(""),
      btn("创建", "spawn", "tiny", "plus"),
    ) +
    group(
      "tools",
      "workshop",
      tools.length || environment.length
        ? `${tools.length} 件自建工具 · ${environment.length} 个外部接口`
        : "发布工具或接入环境接口后，工坊会亮起。",
      tools.map(assetEntry).join("") +
        environment
          .map(
            (a) => `<details class="island-external">
        <summary>${esc(a.name)} <small>外部接口</small></summary>
        <p class="sub">${esc(a.description)}</p></details>`,
          )
          .join(""),
      btn("新工具", "newtool", "tiny", "plus"),
    ) +
    group(
      "apps",
      "observatory",
      apps.length ? apps.length + " 张自建看板" : "发布自建看板，点亮观测站。",
      apps.map(assetEntry).join(""),
      btn("新看板", "newapp", "tiny", "plus"),
    ) +
    '<p class="island-note">浮岛只展示当前成员与能力，示例和已停止的伙伴不计入。</p>'
  );
}
