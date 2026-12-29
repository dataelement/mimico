// A disclosure with real links. Hover previews it; a click keeps it open.
export function bindNavigation(anchor) {
  const trigger = anchor.querySelector("button");
  const panel = anchor.querySelector("nav");
  let pinned = false, timer;
  function setOpen(open, pin = false) {
    clearTimeout(timer);
    pinned = open && pin;
    panel.hidden = !open;
    trigger.setAttribute("aria-expanded", String(open));
  }
  function dismiss() {
    setOpen(false);
  }
  function focusLink(last = false) {
    setOpen(true, true);
    const links = panel.querySelectorAll("a");
    links[last ? links.length - 1 : 0]?.focus();
  }
  trigger.addEventListener("pointerenter", (e) => {
    if (e.pointerType === "mouse" && !pinned) setOpen(true);
  });
  anchor.addEventListener("pointerleave", () => {
    if (!pinned) timer = setTimeout(dismiss, 180);
  });
  panel.addEventListener("pointerenter", () => clearTimeout(timer));
  trigger.addEventListener("click", (e) => {
    if (pinned) dismiss();
    else if (!e.detail) focusLink();
    else setOpen(true, true);
  });
  panel.addEventListener("click", (e) => {
    if (e.target.closest("a")) dismiss();
  });
  panel.addEventListener("focusin", () => setOpen(true, true));
  anchor.addEventListener("keydown", (e) => {
    const { key } = e;
    if (!["ArrowDown", "ArrowUp", "Home", "End"].includes(key)) return;
    e.preventDefault();
    if (e.target === trigger || key === "Home" || key === "End")
      return focusLink(key === "ArrowUp" || key === "End");
    const links = [...panel.querySelectorAll("a")];
    const next = links.indexOf(e.target) + (key === "ArrowUp" ? -1 : 1);
    links[(next + links.length) % links.length]?.focus();
  });
  function outside(e) {
    if (!panel.hidden && !anchor.contains(e.target)) dismiss();
  }
  document.addEventListener("pointerdown", outside);
  document.addEventListener("focusin", outside);
  return {
    dismiss,
    shortcut() {
      if (pinned) {
        dismiss();
        trigger.focus({ preventScroll: true });
      } else focusLink();
    },
    escape() {
      if (panel.hidden) return false;
      const restore = anchor.contains(document.activeElement);
      dismiss();
      if (restore) trigger.focus({ preventScroll: true });
      return true;
    },
  };
}
