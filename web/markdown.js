// Vendored from marked@17.0.5/lib/marked.esm.js (source map directive removed).
// See vendor/marked.LICENSE.md. Use only its GFM lexer, never its HTML renderer.
import { lexer, Tokenizer } from "./vendor/marked.esm.js";

const cjk = /[\p{sc=Han}\p{sc=Hiragana}\p{sc=Katakana}\p{sc=Hangul}]/u;

// CommonMark assumes a word boundary next to punctuation. In CJK chat,
// 把**「示例」**改为 and **风险：**请注意 have no intervening spaces.
// Change delimiter detection only. Never rewrite the message or code spans.
class ChatTokenizer extends Tokenizer {
  emStrong(src, masked, prev) {
    if (src.startsWith("**") && cjk.test(prev)) prev = "";
    return super.emStrong(src, masked, prev);
  }

  // Keep the next sentence out of bare URLs, e.g. https://example.org。详情
  url(src) {
    const link = super.url(src);
    const stop = link?.raw.search(/[，。；！？、：）】」』》”]/u);
    return stop > 0 ? super.url(link.raw.slice(0, stop)) : link;
  }

  // Repeating a short reference can expand one long URL hundreds of times.
  referenceChars = 0;
  reflink(src, links) {
    const token = super.reflink(src, links);
    if (token?.type === "link") {
      this.referenceChars += token.href.length;
      if (this.referenceChars > 32768) throw new RangeError("Link expansion");
    }
    return token;
  }
}
function emStrongMask(mask) {
  if (!mask.includes("**") || !cjk.test(mask)) return mask;
  return mask.replace(/[\p{P}\p{S}](?=\*\*)/gu, (char) =>
    char === "*" ? char : "x".repeat(char.length),
  );
}

const escape = (text) =>
  text.replaceAll("&", "&amp;").replaceAll("<", "&lt;").replaceAll(">", "&gt;");

function safeURL(value) {
  if (
    !/^https?:\/\/[^/?#]/i.test(value) ||
    /[\\\s\p{Cc}\p{Cf}]/u.test(value) ||
    value.length > 2048
  )
    return "";
  try {
    const url = new URL(value);
    if (!url.hostname || url.username || url.password) return "";
    return escape(url.href).replaceAll('"', "&quot;");
  } catch {
    return "";
  }
}

function tableRow(cells, tag) {
  const columns = cells.map(({ tokens, align }) => {
    const attr = ["left", "right", "center"].includes(align)
      ? ` align="${align}"`
      : "";
    return `<${tag}${attr}>${render(tokens)}</${tag}>`;
  });
  return `<tr>${columns.join("")}</tr>`;
}

function render(tokens, inLink = false) {
  return tokens
    .map((t) => {
      switch (t.type) {
        case "space":
        case "def":
          return "";
        case "br":
        case "hr":
          return `<${t.type}>`;
        case "checkbox":
          return t.checked ? "☑ " : "☐ ";
        case "heading": {
          const level = [1, 2, 3, 4, 5, 6].includes(t.depth) ? t.depth : 2;
          return `<h${level}>${render(t.tokens)}</h${level}>`;
        }
        case "paragraph":
          return `<p>${render(t.tokens)}</p>`;
        case "blockquote":
        case "strong":
        case "em":
        case "del":
          return `<${t.type}>${render(t.tokens, inLink)}</${t.type}>`;
        case "codespan":
          return `<code>${escape(t.text)}</code>`;
        case "code":
          return `<pre><code>${escape(t.text)}</code></pre>`;
        case "list": {
          const tag = t.ordered ? "ol" : "ul";
          const start =
            t.ordered && Number.isSafeInteger(t.start) && t.start !== 1
              ? ` start="${t.start}"`
              : "";
          const items = t.items.map(
            (item) => `<li>${render(item.tokens)}</li>`,
          );
          return `<${tag}${start}>${items.join("")}</${tag}>`;
        }
        case "table": {
          const head = tableRow(t.header, "th");
          const rows = t.rows.map((row) => tableRow(row, "td")).join("");
          return `<div class="markdown-table"><table><thead>${head}</thead><tbody>${rows}</tbody></table></div>`;
        }
        case "link": {
          const label = render(t.tokens, true);
          const href = !inLink && safeURL(t.href);
          return href
            ? `<a href="${href}" target="_blank" rel="noopener noreferrer">${label}</a>`
            : label;
        }
        case "image":
        case "html":
        case "escape":
          return escape(t.text);
        case "text":
          return t.tokens ? render(t.tokens, inLink) : escape(t.text);
        default:
          return escape(t.raw);
      }
    })
    .join("");
}

// Keep parsing bounded on the UI thread. In particular, a wide GFM table
// with many short rows can expand to millions of padded cells.
function tooLarge(text) {
  if (text.length > 16384 || /(?:[!*_~>`\[\]|][ \t]?){128}/.test(text))
    return true;
  if ((text.match(/[!*_~>`\[\]|]/g)?.length || 0) > 2048) return true;
  if (!text.includes("|")) return false;
  const lines = text.split(/\r\n?|\n/);
  return lines.some((line) => line.split("|").length * lines.length > 12000);
}

export function renderMarkdown(text) {
  if (typeof text !== "string" || !text) return "";
  if (tooLarge(text)) return `<pre>${escape(text)}</pre>`;
  try {
    return render(
      lexer(text, {
        tokenizer: new ChatTokenizer(),
        gfm: true,
        breaks: true,
        hooks: { emStrongMask },
      }),
    );
  } catch {
    return `<pre>${escape(text)}</pre>`;
  }
}
