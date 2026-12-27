import assert from "node:assert/strict";
import test from "node:test";
import { languages } from "../web/i18n.js";
import { connectionTitle, looksSensitive } from "../web/connections.js";
import { goalIdeas, ideaCards } from "../web/goal-ideas.js";

test("all five languages offer four editable suggestions and a connection dialog", () => {
  for (const lang of Object.keys(languages)) {
    assert.ok(connectionTitle(lang));
    const { ideas, heading, hint, submit, placeholder } = goalIdeas[lang];
    assert.ok(heading && hint && submit && placeholder);
    assert.equal(ideas.length, 4);
    assert.equal(new Set(ideas.map((i) => i.title)).size, 4);
    const html = ideaCards(lang);
    assert.equal(html.match(/type="button"/g).length, 4);
    ideas.forEach(({ title, text }, i) => {
      assert.ok(html.includes(title));
      assert.ok(html.includes('data-idea="' + i + '"'));
      assert.ok(text.length > 25 && text.length < 3000);
      assert.ok(!looksSensitive(text));
    });
  }
});

test("warn on recognizable credentials without classifying plain questions as secrets", () => {
  const dummy = "x".repeat(22);
  for (const prefix of [
    "Bearer ",
    "sk-",
    "tvly-",
    "github_pat_",
    "密钥：",
    "api_key=",
    "access_token: ",
  ]) {
    assert.ok(looksSensitive("test " + prefix + dummy));
  }
  assert.ok(!looksSensitive("Where do I configure the API key?"));
  assert.ok(!looksSensitive("估计今天用了多少 token？"));
});
