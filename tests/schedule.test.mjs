import assert from "node:assert/strict";
import test from "node:test";
import { schedule, summary } from "../web/schedule.js";

const lead = { id: "root", name: "Mimico", status: "sleeping", due: 200, reason: "Review" };
const worker = { id: "a", parent: "root", name: "Scout", status: "running", ts: 5 };

test("the schedule only lists actual wake-ups, by time, with suspended alarms separate", () => {
  const plan = schedule({
    agents: [
      lead,
      { ...worker, due: 120, reason: "DSH · resume the interrupted model step" },
      { ...worker, id: "p", status: "paused", due: 90 },
      { ...worker, id: "e", status: "error", due: 99 },
      { ...worker, id: "ext", job: "remote", due: 123 },
      { ...worker, id: "x", status: "stopped", due: 125 },
      { ...worker, id: "s", sample: 1, due: 127 },
      { ...worker, id: "b", status: "idle", due: null, reason: "Stale" },
    ],
    events: [{ agent: "root", kind: "call", text: "set_wakeup", ts: 1 }],
  });
  assert.deepEqual(plan.upcoming.map((x) => x.due), [120, 200]);
  assert.deepEqual(plan.suspended.map((x) => x.due), [90, 99]);
  assert.deepEqual(plan.current.map((x) => x.agent.id), ["root", "a", "ext"]);
  const lines = summary(plan);
  assert.match(lines[0].label, /Scout/);
  assert.match(lines[1].label, /Automatic retry/);
  assert.doesNotMatch(lines[1].detail, /DSH/);
});

test("sleeping, claimed and paused wake-ups do not imply current work", () => {
  const state = {
    agents: [lead],
    events: [{ agent: "root", ts: 40, kind: "call", text: "bash" }],
    expression: { agent: "root", ts: 41, text: "Earlier work" },
  };
  assert.equal(summary(schedule(state))[0].detail, "Review");
  const paused = { ...state, agents: [{ ...lead, status: "paused" }] };
  assert.equal(summary(schedule(paused))[0].label, "Schedule on hold");
  const idle = { ...state, agents: [{ ...lead, due: null, status: "idle" }] };
  assert.equal(summary(schedule(idle))[0].label, "No wake-ups scheduled");
  const running = { ...state, agents: [{ ...lead, ts: 42, due: null, status: "running" }] };
  const plan = schedule(running);
  assert.equal(plan.upcoming.length, 0);
  assert.equal(plan.current[0].subject, "");
  assert.equal(plan.current[0].event, undefined);
});

test("a receipt replaces the pending action, while the next wake-up stays visible", () => {
  const state = {
    agents: [{ ...lead, status: "running", ts: 20, reason: "Check again" }],
    events: [
      { agent: "a", ts: 23, kind: "call", text: "source" },
      { agent: "root", ts: 22, kind: "call", text: "bash" },
      { agent: "root", ts: 21, kind: "wake", text: "human: Verify the draft" },
    ],
  };
  const before = summary(schedule(state));
  assert.equal(before[0].detail, "Verify the draft");
  assert.equal(before[1].detail, "Check again");
  state.events.unshift({ agent: "root", ts: 24, kind: "tool", text: "bash" });
  state.expression = { agent: "root", ts: 23, text: "Testing" };
  const after = summary(schedule(state));
  assert.match(after[0].label, /Result received/);
  assert.notEqual(before[0].label, after[0].label);
  assert.equal(after[0].detail, "Testing");
  assert.deepEqual(after[1], before[1]);
});

test("due time comes from the server and does not prove work has started", () => {
  const plan = schedule({ time: lead.due, agents: [lead], events: [] });
  assert.equal(plan.current[0].label, undefined);
  assert.match(summary(plan)[0].label, /Due now/);
  assert.equal(plan.upcoming[0].reason, "Review");
});
