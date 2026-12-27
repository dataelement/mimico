import { extra } from "./extra-locales.js";
import { strings } from "./locales.js";

export const languages = {
  en: "English",
  zh: "简体中文",
  ja: "日本語",
  es: "Español",
  fr: "Français",
};
export const preference = "mimico.language";
function selected() {
  try {
    const choice = globalThis.localStorage?.getItem(preference);
    if (Object.hasOwn(languages, choice)) return choice;
  } catch {
    /* Private browsing may block storage. */
  }
  return "en";
}
export const lang = selected();
export const locale = lang === "zh" ? "zh-CN" : lang;
const column = ["en", "ja", "es", "fr"].indexOf(lang);
export function t(key, ...args) {
  const row = Object.hasOwn(strings, key)
    ? strings[key]
    : Object.hasOwn(extra, key)
      ? extra[key]
      : undefined;
  const value = row?.[column] ?? key;
  return args.length
    ? value.replace(/\{(\d+)\}/g, (placeholder, n) => args[n] ?? placeholder)
    : value;
}
