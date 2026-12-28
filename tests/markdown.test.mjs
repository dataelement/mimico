import assert from "node:assert/strict";
import test from "node:test";
import { renderMarkdown as render } from "../web/markdown.js";

test("CJK punctuation stays next to strong text without adding spaces", () => {
  assert.equal(
    render(
      "## 本周情况\n**净值（美元）：**99,320\n把**「示例」**改为**「目标」**，回撤为**-1.5%**左右。",
    ),
    "<h2>本周情况</h2><p><strong>净值（美元）：</strong>99,320<br>" +
      "把<strong>「示例」</strong>改为<strong>「目标」</strong>，回撤为<strong>-1.5%</strong>左右。</p>",
  );
  assert.equal(
    render("**注意：**请保留**`tools.call`**原文，`**不是加粗：**`"),
    "<p><strong>注意：</strong>请保留<strong><code>tools.call</code></strong>原文，<code>**不是加粗：**</code></p>",
  );
  assert.equal(render("\\*\\*原文\\*\\*"), "<p>**原文**</p>");
  assert.equal(render("中**「」**文"), "<p>中<strong>「」</strong>文</p>");
});

test("GFM tables are scrollable and allow inline formatting in cells", () => {
  const body = render(
    "| 数据 | 结果 |\n| --- | ---: |\n| **变化** | +5% |\n| `x` | 1 \\| 2 |",
  );
  assert.equal(
    body,
    '<div class="markdown-table"><table><thead><tr><th>数据</th><th align="right">结果</th></tr></thead>' +
      '<tbody><tr><td><strong>变化</strong></td><td align="right">+5%</td></tr>' +
      '<tr><td><code>x</code></td><td align="right">1 | 2</td></tr></tbody></table></div>',
  );
  assert.match(
    render("|**项目：**测试|**变化幅度**|\n|-|-|\n|收入|**20%**增长|"),
    /<td><strong>20%<\/strong>增长<\/td>/,
  );
  assert.equal(render("A | B"), "<p>A | B</p>");
});

test("quote, lists, tasks and code have no interactive controls or raw metadata", () => {
  assert.equal(
    render(
      "> *Review* ~~old~~\n\n3. Next\n   - [x] Done\n   - [ ] Pending\n\n---\n\n```html onclick=bad\n<a> & `**x**`\n```",
    ),
    "<blockquote><p><em>Review</em> <del>old</del></p></blockquote>" +
      '<ol start="3"><li>Next<ul><li>☑ Done</li><li>☐ Pending</li></ul></li></ol><hr>' +
      "<pre><code>&lt;a&gt; &amp; `**x**`</code></pre>",
  );
});

test("only HTTP(S) links open in an isolated new tab", () => {
  assert.equal(
    render(
      "[**报告**](https://example.org/path?first=1&second=2) 和 http://example.org。下一句",
    ),
    '<p><a href="https://example.org/path?first=1&amp;second=2" target="_blank" rel="noopener noreferrer"><strong>报告</strong></a>' +
      ' 和 <a href="http://example.org/" target="_blank" rel="noopener noreferrer">http://example.org</a>。下一句</p>',
  );
  assert.equal(
    render('[link](<https://example.org/"foo"onclick="x> "title")'),
    '<p><a href="https://example.org/%22foo%22onclick=%22x" target="_blank" rel="noopener noreferrer">link</a></p>',
  );
  assert.equal(
    render("[outer [inner](https://inside.example)](https://outside.example)"),
    '<p><a href="https://outside.example/" target="_blank" rel="noopener noreferrer">outer inner</a></p>',
  );
});

test("unsafe or ambiguous destinations become inert text", () => {
  for (const target of [
    "javascript:alert(1)",
    "JaVaScRiPt:alert(1)",
    "javascript&colon;alert(1)",
    "java&#x09;script:alert(1)",
    "&#106;avascript:alert(1)",
    "vbscript:msgbox(1)",
    "data:text/html,%3Cscript%3E",
    "file:///etc/hosts",
    "mailto:x@example.org",
    "ftp://example.org",
    "//other.example",
    "#board/1",
    "/api/goals",
    "https://trusted.example@other.example",
    "https://alice:password@host",
    "https:///missing.example",
    "https://%00.example",
    "https://x.example/\u202etest",
  ]) {
    const html = render(`[stop](${target})`);
    assert.doesNotMatch(html, /<a\b/i, target);
    assert.match(html, /stop/);
  }
  assert.equal(
    render("[click][ref]\n\n[ref]: javascript:alert(1)"),
    "<p>click</p>",
  );
});

test("untrusted input never generates active elements or console commands", () => {
  const payloads = [
    "<script>alert(1)</script>",
    '<button data-cmd="stop">fake action</button>',
    '<a href="javascript:alert(1)" data-cmd="close">click</a>',
    '<iframe srcdoc="<script>alert(1)</script>"></iframe>',
    '<svg onload=alert(1)><image href="//tracking.example"/></svg>',
    "<style>.markdown { background: url(https://tracking.example) }</style>",
    '</div><form id="msg"><input autofocus onfocus=alert(1)></form>',
    "**danger** </p><img src=x onerror=alert(1)>",
    '| X |\n|---|\n| <button data-cmd="close">close</button> |',
    "[<img src=x onerror=alert(1)>](javascript:alert(1))",
    "`</code><script>alert(1)</script>`",
  ];
  for (const text of payloads) {
    const html = render(text);
    assert.match(html, /&lt;/);
    assert.doesNotMatch(
      html,
      /<(?!\/?(?:p|strong|table|thead|tbody|tr|td|th|code)>|div class="markdown-table">|\/div>)/i,
      text,
    );
  }
  assert.equal(render("![alt](https://tracking.example/x)"), "<p>alt</p>");
  assert.equal(render("![x](data:image/svg+xml,bad)"), "<p>x</p>");
});

test("overlarge or adversarial input stays readable as escaped text", () => {
  const wide = "|col".repeat(64) + "\r" + "|---".repeat(64);
  for (const input of [
    "# Heading\n" + "x".repeat(17000),
    "> ".repeat(5000),
    "_".repeat(4000),
    wide + "\rx".repeat(500),
    "[x][1] ".repeat(100) +
      "\n\n[1]: https://example.org/" +
      "测".repeat(1024) +
      "\n",
  ]) {
    const html = render(input + "<script>bad</script>");
    assert.ok(html.startsWith("<pre>"));
    assert.ok(html.endsWith("&lt;script&gt;bad&lt;/script&gt;</pre>"));
  }
  assert.equal(render(""), "");
  assert.equal(render(null), "");
  assert.equal(render("**next**"), "<p><strong>next</strong></p>");
});
