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
      assert.match(id, /^[a-z][a-z0-9-]*$/);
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

test("all five languages offer six editable suggestions and a connection dialog", () => {
  for (const lang of Object.keys(languages)) {
    assert.ok(connectionTitle(lang));
    const { ideas, heading, hint, submit, placeholder } = goalIdeas[lang];
    assert.ok(heading && hint && submit && placeholder);
    assert.equal(ideas.length, 6);
    assert.equal(new Set(ideas.map((i) => i.title)).size, 6);
    const html = ideaCards(lang);
    assert.equal(html.match(/type="button"/g).length, 6);
    assert.equal(html.match(/<svg /g).length, 6);
    assert.equal(html.match(/<svg [^>]*><path /g).length, 6);
    ideas.forEach(({ title, text }, i) => {
      assert.ok(html.includes(title));
      assert.ok(html.includes('data-idea="' + i + '"'));
      assert.ok(text.length > 25 && text.length < 3000);
      assert.ok(!looksSensitive(text));
    });
  }
});

test("the fifth card consistently identifies the US paper-only goal", () => {
  const noLiveOrders = {
    en: /Never trade live/,
    zh: /禁止实盘交易/,
    ja: /実取引.*禁止/,
    es: /No operes con dinero real/,
    fr: /N’envoie aucun ordre réel/,
  };
  for (const lang of Object.keys(languages)) {
    const paper = goalIdeas[lang].ideas[4];
    assert.equal(paper.id, "paper");
    assert.equal(paperGoal(lang), paper.text);
    assert.equal(ideaCards(lang).match(/data-idea-id="paper"/g).length, 1);
    for (const token of ["Alpaca Paper Trading", "IEX", "SPY"])
      assert.ok(paper.text.includes(token));
    assert.match(paper.text, /10\s*%/);
    assert.match(paper.text, noLiveOrders[lang]);
    assert.deepEqual(paper.text.match(/https?:\/\/[a-z0-9.-]+/g), [
      "https://paper-api.alpaca.markets",
    ]);
  }
  assert.equal(paperGoal("unknown"), paperGoal("en"));
});

test("X operations is an editable draft requiring approval before posting", () => {
  const approval = {
    en: /only after I approve/,
    zh: /经我确认后才能发布/,
    ja: /私の承認を得てから公開/,
    es: /mi aprobación previa/,
    fr: /mon accord avant de publier/,
  };
  for (const lang of Object.keys(languages)) {
    const x = goalIdeas[lang].ideas[5];
    assert.equal(x.id, "x");
    assert.equal(goalForHash(lang, "#x"), x.text);
    assert.match(x.text, /Twitter/);
    assert.match(x.text, approval[lang]);
    assert.equal(goalForHash(lang, "#x?submit=1"), "");
  }
});

test("switching between paper trading and X preserves per-card drafts", () => {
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
  const [paper, x] = buttons.slice(4);
  paper.onclick();
  assert.equal(field.value, paperGoal("zh"));
  assert.equal(paper["aria-pressed"], "true");
  const edited = field.value.replace("10%", "8%");
  field.value = edited;
  x.onclick();
  assert.equal(paper["aria-pressed"], "false");
  assert.equal(field.value, goalForHash("zh", "#x"));
  field.value = "My edited X goal";
  paper.onclick();
  assert.equal(field.value, edited);
  x.onclick();
  assert.equal(field.value, "My edited X goal");
  x.onclick();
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
