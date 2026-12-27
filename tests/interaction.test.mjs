import { test } from "node:test";
import assert from "node:assert/strict";
import { localHistory } from "../local/history.mjs";
import { stories, stepText } from "../web/story.js";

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
