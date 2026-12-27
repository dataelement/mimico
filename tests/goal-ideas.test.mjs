import assert from "node:assert/strict";
import test from "node:test";
import { languages } from "../web/i18n.js";
import { connectionTitle, looksSensitive } from "../web/connections.js";
import {
  bindIdeas,
  goalForHash,
  goalIdeas,
  ideaCards,
  paperGoal,
} from "../web/goal-ideas.js";
import { goalIdeas as examples } from "../examples/ui/goal-ideas.config.js";

test("welcome links resolve only to configured examples in the chosen language", () => {
  assert.equal(goalIdeas, examples);
  const ids = examples.en.ideas.map(({ id }) => id).sort();
  assert.equal(new Set(ids).size, ids.length);
  for (const lang of Object.keys(languages)) {
    const { ideas } = examples[lang];
    assert.deepEqual(ideas.map(({ id }) => id).sort(), ids);
    for (const { id, text } of ideas) {
      assert.match(id, /^[a-z][a-z0-9-]+$/);
      assert.equal(goalForHash(lang, "#" + id), text);
      assert.ok(ideaCards(lang).includes(`data-idea-id="${id}"`));
    }
    for (const hash of [
      "",
      "#goals",
      "#unknown",
      "#paper?submit=1",
      "#__proto__",
    ])
      assert.equal(goalForHash(lang, hash), "");
  }
});

test("all five languages offer five editable suggestions and a connection dialog", () => {
  for (const lang of Object.keys(languages)) {
    assert.ok(connectionTitle(lang));
    const { ideas, heading, hint, submit, placeholder } = goalIdeas[lang];
    assert.ok(heading && hint && submit && placeholder);
    assert.equal(ideas.length, 5);
    assert.equal(new Set(ideas.map((i) => i.title)).size, 5);
    const html = ideaCards(lang);
    assert.equal(html.match(/type="button"/g).length, 5);
    assert.equal(html.match(/<svg /g).length, 5);
    assert.equal(html.match(/<svg [^>]*><path /g).length, 5);
    ideas.forEach(({ title, text }, i) => {
      assert.ok(html.includes(title));
      assert.ok(html.includes('data-idea="' + i + '"'));
      assert.ok(text.length > 25 && text.length < 3000);
      assert.ok(!looksSensitive(text));
    });
  }
});

test("the last card consistently identifies the US paper-only goal", () => {
  const noLiveOrders = {
    en: /Never trade live/,
    zh: /禁止实盘交易/,
    ja: /実取引.*禁止/,
    es: /No operes con dinero real/,
    fr: /N’envoie aucun ordre réel/,
  };
  for (const lang of Object.keys(languages)) {
    const last = goalIdeas[lang].ideas.at(-1);
    assert.equal(last.id, "paper");
    assert.equal(paperGoal(lang), last.text);
    assert.equal(ideaCards(lang).match(/data-idea-id="paper"/g).length, 1);
    for (const token of ["Alpaca Paper Trading", "IEX", "SPY"])
      assert.ok(last.text.includes(token));
    assert.match(last.text, /10\s*%/);
    assert.match(last.text, noLiveOrders[lang]);
    assert.deepEqual(last.text.match(/https?:\/\/[a-z0-9.-]+/g), [
      "https://paper-api.alpaca.markets",
    ]);
  }
  assert.equal(paperGoal("unknown"), paperGoal("en"));
});

test("paper trading is an editable suggestion and preserves per-card drafts", () => {
  const buttons = goalIdeas.zh.ideas.map((_, index) => ({
    dataset: { idea: String(index) },
    setAttribute(key, value) {
      this[key] = value;
    },
  }));
  const field = {
    value: "My own goal",
    focus() {},
    setSelectionRange() {},
    dispatchEvent(event) {
      assert.equal(event.type, "input");
    },
  };
  bindIdeas({ querySelectorAll: () => buttons }, field, "zh");
  const paper = buttons.at(-1);
  paper.onclick();
  assert.equal(field.value, paperGoal("zh"));
  assert.equal(paper["aria-pressed"], "true");
  const edited = field.value.replace("10%", "8%");
  field.value = edited;
  buttons[0].onclick();
  assert.equal(paper["aria-pressed"], "false");
  paper.onclick();
  assert.equal(field.value, edited);
  paper.onclick();
  assert.equal(field.value, "My own goal");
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
