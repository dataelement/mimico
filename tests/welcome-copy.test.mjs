import assert from "node:assert/strict";
import test from "node:test";
import { languages } from "../web/i18n.js";
import { copy } from "../web/welcome-copy.js";

test("each first-run locale covers the same interface and substitutions", () => {
  assert.deepEqual(Object.keys(copy).sort(), Object.keys(languages).sort());
  const slots = (s) => (s.match(/\{\w+\}/g) || []).sort();
  for (const [lang, text] of Object.entries(copy)) {
    assert.deepEqual(Object.keys(text).sort(), Object.keys(copy.en).sort(), lang);
    for (const [key, value] of Object.entries(text)) {
      assert.ok(value.trim());
      assert.deepEqual(slots(value), slots(copy.en[key]), lang + " " + key);
    }
  }
});
