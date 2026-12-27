import { icons, suggestions } from "../examples/ui/goal-ideas.config.js";
export * from "../examples/ui/goal-ideas.config.js";

export function ideaCards(language) {
  const buttons = suggestions(language).map(
    ({ id, title }, index) =>
      `<button type="button" data-idea="${index}"${id ? ` data-idea-id="${id}"` : ""} aria-pressed="false">
        <svg viewBox="0 0 16 16" width="32" height="32" shape-rendering="crispEdges" aria-hidden="true" focusable="false">${icons[id] ?? ""}</svg>
        <span>${title}</span>
      </button>`,
  );
  return `<div class="goal-ideas">${buttons.join("")}</div>`;
}

export function bindIdeas(container, field, language) {
  const ideas = suggestions(language);
  const buttons = container.querySelectorAll(".goal-ideas > button[data-idea]");
  const drafts = new Map();
  // -1 is the user's original free-form draft, before selecting a suggestion.
  let active = ideas.findIndex(({ text }) => text === field.value);

  function highlight() {
    for (const button of buttons)
      button.setAttribute(
        "aria-pressed",
        String(Number(button.dataset.idea) === active),
      );
  }
  highlight();
  for (const button of buttons) {
    const index = Number(button.dataset.idea);
    button.onclick = () => {
      if (field.disabled || field.readOnly) return;
      drafts.set(active, field.value);
      // Pressing the selected card again can restore a pre-existing custom goal.
      active = active === index && drafts.get(-1) ? -1 : index;
      field.value = drafts.get(active) ?? ideas[active].text;
      highlight();
      field.dispatchEvent(new Event("input", { bubbles: true }));
      field.focus();
      field.setSelectionRange(0, 0);
      field.scrollTop = 0;
    };
  }
}
