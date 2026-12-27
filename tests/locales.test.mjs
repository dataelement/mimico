import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";
import { languages, lang, t } from "../web/i18n.js";
import { extra } from "../web/extra-locales.js";
import { strings } from "../web/locales.js";
import { stepText } from "../web/story.js";

test("the console starts in English and keeps free-form messages verbatim", () => {
  assert.equal(lang, "en");
  assert.equal(t("和 Mimico 对话"), "Chat with Mimico");
  assert.deepEqual(Object.keys(languages), ["en", "zh", "ja", "es", "fr"]);
  const text = "Mimico · 运行程序 · v1";
  for (const kind of ["answer", "contact", "feedback"])
    assert.equal(stepText({ kind, text }), text);
  assert.equal(
    stepText({ kind: "release", text }),
    "Mimico · " + t("运行程序") + " · v1",
  );
  assert.equal(t("custom instrument"), "custom instrument");
});

test("all static interface labels have translations and preserve placeholders", () => {
  const all = { ...extra, ...strings };
  const slots = (s) => (s.match(/\{\d+\}/g) || []).sort();
  for (const [key, values] of Object.entries(all)) {
    assert.equal(values.length, Object.keys(languages).length - 1, key);
    for (const value of values) {
      assert.ok(value.trim().length, key);
      assert.deepEqual(slots(value), slots(key), key);
    }
  }
  for (const page of ["app", "world", "story"]) {
    const source = readFileSync(
      new URL(`../web/${page}.js`, import.meta.url),
      "utf8",
    );
    for (const [, label] of source.matchAll(/\bt\(\s*"([^"]+)"/g)) {
      assert.ok(Object.hasOwn(all, label), page + ": " + label);
    }
  }
});
