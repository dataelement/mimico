import assert from "node:assert/strict";
import test from "node:test";
import { connectionControls } from "../web/connections.js";
import { languages } from "../web/i18n.js";

const model = { id: "model", requires_key: true };
const service = {
  id: "service/meter",
  fields: { id: "ID", secret: "Secret" },
};

test("disclose encrypted storage only when the host enables it", () => {
  for (const lang of Object.keys(languages)) {
    const temporary = connectionControls(lang, false, model);
    const encrypted = connectionControls(lang, true, model);
    assert.ok(temporary.notice && encrypted.notice, lang);
    assert.notEqual(temporary.notice, encrypted.notice, lang);
    assert.deepEqual(connectionControls(lang, undefined, model), temporary);
    assert.deepEqual(connectionControls(lang, true, service), encrypted);
    assert.ok(!encrypted.removal);
  }
  assert.match(connectionControls("en", true, model).notice, /encrypt/);
  assert.match(connectionControls("zh", true, service).notice, /加密保存/);
  assert.match(connectionControls("en", false, model).notice, /memory/);
});

test("removal targets only the chosen connection and carries no credentials", () => {
  for (const lang of Object.keys(languages)) {
    for (const item of [
      model,
      service,
      { id: "tool/meter", requires_key: true },
    ]) {
      const controls = connectionControls(lang, true, { ...item, active: true });
      assert.ok(controls.removeLabel, lang);
      assert.deepEqual(controls.removal, { provider: item.id, clear: true });
    }
  }
});

test("only the active paid search provider can remove the search key", () => {
  const paid = { id: "brave", search: true, requires_key: true };
  for (const lang of Object.keys(languages)) {
    const controls = connectionControls(lang, true, { ...paid, active: true });
    assert.ok(controls.removeLabel, lang);
    assert.deepEqual(controls.removal, { provider: "off" });
    assert.ok(!connectionControls(lang, true, paid).removal);
    for (const item of [
      undefined,
      { id: "off" },
      { id: "mwmbl", active: true, search: true },
    ]) {
      assert.deepEqual(connectionControls(lang, true, item), { notice: "" });
    }
  }
});
