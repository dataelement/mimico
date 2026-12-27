import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { Script, runInNewContext } from "node:vm";
import {
  exampleText,
  isOriginalExample,
  localizedExampleHtml,
} from "../web/example-locales.js";

const source = (name, file = "index.html") =>
  readFileSync(new URL(`../examples/${name}/${file}`, import.meta.url), "utf8");
const names = ["media", "portfolio", "solar"];

for (const name of names) {
  const page = source(name);
  const metadata = JSON.parse(source(name, "meta.json"));
  const spec = Object.freeze({ ...metadata, id: name });
  test(`${name} only localizes the unchanged built-in revision`, () => {
    assert.equal(isOriginalExample(name, page), true);
    assert.equal(localizedExampleHtml(name, page, "zh"), page);
    assert.deepEqual(exampleText(name, "zh", metadata), metadata);
    assert.equal(
      localizedExampleHtml(name, page),
      localizedExampleHtml(name, page, "en"),
    );
    const userPage = page.replace("window.mimico", "window.custom");
    assert.equal(userPage.length, page.length);
    assert.equal(localizedExampleHtml(name, userPage, "es"), userPage);
    assert.equal(localizedExampleHtml("custom", page, "es"), page);
    assert.equal(
      localizedExampleHtml(name, page + "<script></script>"),
      page + "<script></script>",
    );
    assert.equal(exampleText("__proto__", "fr", metadata), null);
    assert.equal(
      localizedExampleHtml(name, page, '"><script>'),
      localizedExampleHtml(name, page),
    );
  });

  test(`${name} keeps edited source metadata intact across all locales`, () => {
    const variants = [
      null,
      undefined,
      { id: name },
      { ...spec, id: "other" },
      ...Object.keys(metadata).map((key) => ({ ...spec, [key]: spec[key] + "!" })),
    ];
    for (const lang of ["en", "ja", "es", "fr", "zh"]) {
      for (const changed of variants)
        assert.equal(exampleText(name, lang, changed), null);
    }
  });

  for (const lang of ["en", "ja", "es", "fr", "zh"]) {
    test(`${name}: ${lang} labels, metadata and executable script`, () => {
      const text = exampleText(name, lang, spec);
      const html = localizedExampleHtml(name, page, lang);
      for (const key of ["title", "description", "goal", "api"])
        assert.ok(text[key]);
      assert.ok(
        html.includes(`<h1>${text.title.replaceAll("&", "&amp;")}</h1>`),
      );
      assert.ok(html.includes(`lang="${lang === "zh" ? "zh-CN" : lang}"`));
      assert.equal(html.split("<script>").length, 2);
      const [markup, script] = html.split("<script>");
      const code = script.split("</script>")[0];
      assert.doesNotThrow(() => new Script(code));
      assert.ok(code.includes("await window.mimico.call(payload)"));
      if (lang !== "zh" && lang !== "ja") {
        // Only the maps of original backend errors and samples may contain Han characters.
        assert.doesNotMatch(
          markup + code.slice(code.indexOf("const $")),
          /\p{Script=Han}/u,
        );
        assert.doesNotMatch(JSON.stringify(text), /\p{Script=Han}/u);
      }
    });
  }
}

test("media display translates only the matching immutable sample, without editing data", () => {
  const html = localizedExampleHtml("media", source("media"), "fr");
  const helpers = html.split("<script>")[1].split("const $")[0];
  const { displayPost, sample, workflow, localizedError } = runInNewContext(
    helpers +
      "\n({displayPost,sample:originals[0][0],workflow:originals[4][0],localizedError})",
    {},
    { timeout: 1000 },
  );
  const article = Object.freeze({ id: 1, title: sample[0], body: sample[1] });
  assert.notEqual(displayPost(article).title, article.title);
  assert.notEqual(displayPost(article).body, article.body);
  for (const changed of [
    { ...article, title: "<img src=x>" },
    { ...article, body: "Une autre histoire" },
    { ...article, key: "published-copy" },
    { ...article, id: 5 },
  ])
    assert.equal(displayPost(changed), changed);
  const demo = {
    id: 11,
    key: "demo-screen-v1",
    title: workflow[0],
    body: workflow[1],
  };
  assert.notEqual(displayPost(demo).title, demo.title);
  for (const changed of [
    { ...demo, key: "new" },
    { ...demo, body: "edited" },
  ])
    assert.equal(displayPost(changed), changed);
  assert.equal(localizedError("custom message"), "custom message");
  assert.match(localizedError("示例最多保存 64 篇作品"), /64 articles/);
});

test("legacy media boards publish without allowing iframe form navigation", () => {
  const page = source("media");
  const installed = page
    .replace('<button type="button" id="publish">', "<button>")
    .replace(
      /\$\("title"\)\.onkeydown = [\s\S]*?if \(!\$\("form"\)\.reportValidity\(\)\) return;/,
      '$("form").onsubmit = async (e) => {\n      e.preventDefault();',
    );
  assert.notEqual(installed, page);
  assert.equal(isOriginalExample("media", installed), true);
  for (const lang of ["zh", "en", "es", "fr", "ja"]) {
    const adapted = localizedExampleHtml("media", installed, lang);
    assert.equal(adapted, localizedExampleHtml("media", page, lang));
    assert.ok(adapted.includes('<button type="button" id="publish">'));
    assert.ok(adapted.includes('if (!$("form").reportValidity()) return;'));
  }
});
