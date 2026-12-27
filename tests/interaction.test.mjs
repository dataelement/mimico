import { test } from "node:test";
import assert from "node:assert/strict";
import { localHistory } from "../local/history.mjs";
import {
  stories,
  stepName,
  stepText,
  systemText,
  wakeText,
} from "../web/story.js";
import { extra } from "../web/extra-locales.js";
import { islandMarkers } from "../web/world.js";

const wake = (message, active_goals = []) => ({
  role: "user",
  content: "WAKE " + JSON.stringify({ message, active_goals }),
});
function alarm(id, reason = "clock: Wake requested") {
  return [
    wake("clock: Wake requested"),
    {
      role: "assistant",
      content: "",
      tool_calls: [
        {
          id,
          function: {
            name: "set_wakeup",
            arguments: JSON.stringify({ reason, seconds: 600 }),
          },
        },
      ],
    },
    {
      role: "tool",
      tool_call_id: id,
      content: JSON.stringify({ due: 1700000000 }),
    },
    { role: "assistant", content: "时钟已设置" },
  ];
}
test("collapse housekeeping only in the local prompt, preserving goals and distinct alarms", () => {
  const note = wake("human: Wait for news.");
  const incomplete = alarm(5).slice(0, 3);
  const busy = alarm(6);
  busy[0] = wake("clock: Wake requested", [{ title: "read reports" }]);
  const rest = [
    note,
    ...alarm(3, "Trade summary"),
    ...alarm(4),
    ...busy,
    ...incomplete,
  ];
  const input = [...alarm(1), ...alarm(2), ...rest];
  const saved = structuredClone(input);
  const out = localHistory(input);
  assert.equal(out.length, rest.length + 1);
  assert.deepEqual(out.slice(1), rest);
  assert.deepEqual(input, saved);
});
test("interleaved actors get independent read-only replays", () => {
  const state = {
    assets: [],
    agents: [{ id: "root" }, { id: "a", name: "Worker", parent: "root" }],
    events: [
      { agent: "root", kind: "wake", id: 1, text: "目标 #14 · 读取目录" },
      { agent: "a", kind: "wake", id: 2, text: "另一任务" },
      { agent: "root", kind: "call", id: 3, text: "bash" },
      { agent: "a", kind: "answer", id: 4, text: "OK" },
      { agent: "root", kind: "tool", id: 5, text: "bash" },
      { agent: "root", kind: "answer", id: 6, text: "/work" },
      { agent: "root", kind: "wake", id: 7, text: "clock: Wake requested" },
    ].reverse(),
  };
  const [timer, root, child] = stories(state);
  assert.equal(timer.timer, true);
  assert.equal(root.goalId, 14);
  assert.deepEqual(
    root.steps.map((x) => x.id),
    [1, 3, 5, 6],
  );
  assert.deepEqual(
    child.steps.map((x) => x.id),
    [2, 4],
  );
  assert.equal(stepText(root.steps[1], { command: "pwd" }), "pwd");
  assert.equal(
    stepText(root.steps[2], JSON.stringify({ stdout: "/work\n" })),
    "/work",
  );
  assert.equal(state.events[0].id, 7);
});

test("localization preserves user titles, commands, names and tool output", () => {
  for (const [key, row] of Object.entries(extra)) {
    assert.equal(row.length, 4, key);
    const params = (s) => (s.match(/\{\d+\}/g) || []).sort();
    for (const text of row) {
      assert.ok(text.trim().length, key);
      assert.deepEqual(params(text), params(key), key);
    }
  }
  const literal = "记录不存在";
  assert.equal(systemText(literal), "Record not found");
  assert.equal(
    systemText("执行失败 " + literal),
    "Execution failed " + literal,
  );
  assert.equal(wakeText("human: 目标 #4 · " + literal), "Goal #4 · " + literal);
  assert.equal(stepText({ kind: "answer", text: literal }), literal);
  assert.equal(
    stepText({ kind: "call", text: "bash" }, { command: literal }),
    literal,
  );
  assert.equal(
    stepText({ kind: "tool", text: "bash" }, { stdout: literal }),
    literal,
  );
  const html = islandMarkers(
    {
      agents: [{ id: "a", name: literal, status: "idle" }],
      assets: [],
      examples: [],
      environment: [],
    },
    { esc: String, statuses: { idle: "Idle" } },
  );
  assert.match(html, /Explore the island/);
  assert.match(html, /记录不存在 · Idle/);
  assert.match(html, /data-cmd="agent:a"/);
});

test("replay shows public expressions and contacts once, without hiding failures", () => {
  const events = [
    ["wake", "clock: Wake requested"],
    ["call", "express"],
    ["expression", "检查待办"],
    ["tool", "express"],
    ["call", "contact_human"],
    ["contact", "发送消息"],
    ["tool", "contact_human"],
    ["call", "express"],
    ["warning", "express"],
  ]
    .map(([kind, text], id) => ({ agent: "root", kind, text, id }))
    .reverse();
  const [run] = stories({ events, agents: [{ id: "root" }] });
  assert.deepEqual(
    run.steps.map((e) => e.id),
    [0, 2, 5, 7, 8],
  );
  assert.equal(stepText(run.steps[1]), "检查待办");
  assert.equal(stepText(run.steps[2]), "发送消息");
  assert.equal(stepName(run.steps[3]), "Share a thought");
  assert.equal(events.length, 9);
});

test("a delayed model retry is visible in activity and replay", () => {
  const events = [
    { id: 2, agent: "root", kind: "retry", text: "DSH · HTTP 503" },
    { id: 1, agent: "root", kind: "wake", text: "Report progress" },
  ];
  const [run] = stories({ events, agents: [{ id: "root" }] });
  assert.equal(run.latest.kind, "retry");
  assert.equal(stepName(run.latest), "Automatic retry scheduled");
  assert.match(stepText(run.latest, { due: 123 }), /1970/);
  const reason = "DSH · resume the interrupted model step";
  assert.equal(wakeText(reason), "Resume model request");
  assert.equal(stepText({ kind: "answer", text: reason }), reason);
});
