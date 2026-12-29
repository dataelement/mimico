import assert from "node:assert/strict";
import test from "node:test";
import { dependentWarning, searchSwitch } from "../web/connections.js";
import { languages } from "../web/i18n.js";

test("keyless searches require an explicit change before Apply", () => {
  for (const lang of Object.keys(languages)) {
    for (const id of ["mwmbl", "searxng"]) {
      const item = { id, search: true, requires_key: false };
      const active = { ...item, active: true };
      const off = searchSwitch(lang, item);
      const on = searchSwitch(lang, active);
      assert.equal(off.checked, false);
      assert.equal(on.checked, true);
      assert.equal(off.change, null);
      assert.equal(on.change, null);
      const enable = searchSwitch(lang, item, true);
      const disable = searchSwitch(lang, active, false);
      assert.deepEqual(enable.change, { provider: id });
      assert.deepEqual(disable.change, { provider: "off" });
      assert.deepEqual(searchSwitch(lang, item, false), off);
      assert.deepEqual(searchSwitch(lang, active, true), on);
      const statuses = [on, off, enable, disable].map((s) => s.status);
      assert.ok(statuses.every(Boolean), lang);
      assert.equal(new Set(statuses).size, 4);
    }
  }
});

test("key-based search, services and the model keep their own controls", () => {
  for (const item of [
    undefined,
    { id: "brave", search: true, active: true, requires_key: true },
    { id: "model", requires_key: true },
    { id: "service/test", fields: { key: "Key" } },
  ]) {
    assert.equal(searchSwitch("en", item), null);
  }
});

test("only services with dependent tools show a revocation warning", () => {
  for (const lang of Object.keys(languages)) {
    assert.equal(dependentWarning(lang), "");
    assert.equal(dependentWarning(lang, { dependents: [] }), "");
    const dependents = ["one", "two$&"];
    const warning = dependentWarning(lang, { dependents });
    assert.ok(dependents.every((name) => warning.includes(name)), lang);
    assert.ok(!warning.includes("{tools}"));
  }
});
