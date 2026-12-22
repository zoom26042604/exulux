// Panels that scroll by themselves. They are written again after each change: the scroll and the focus stay where they were.
// A panel is an element with data-keep="name": same name, same scroll.
const panels = {
  tops: new Map(),
  // The same button in new HTML: same action and value, else the button that took its place ("I have it" becomes "Take out")
  find(root, { act, v, id }) {
    if (id) return document.getElementById(id);
    const all = [...root.querySelectorAll("[data-act]")];
    return all.find(e => e.dataset.act === act && e.dataset.v === v) ?? (v?.length > 3 ? all.find(e => e.dataset.v === v) : undefined);
  },
  settle(root) { for (const e of root.querySelectorAll("[data-keep]")) e.scrollTop = this.tops.get(e.dataset.keep) ?? 0; },
  write(box, html) {
    const on = document.activeElement, had = box.contains(on) && on !== box && { act: on.dataset.act, v: on.dataset.v, id: on.id }, at = had && on.matches("textarea, input[type=search]") ? [on.selectionStart, on.selectionEnd] : null;
    box.innerHTML = html;
    this.settle(box);
    const next = had ? this.find(box, had) : null;
    next?.focus({ preventScroll: true });
    if (at && next) next.setSelectionRange(...at); // the player goes on typing at the same place
  },
};
document.addEventListener("scroll", e => { const key = e.target.dataset?.keep; if (key) panels.tops.set(key, e.target.scrollTop); }, true);
addEventListener("hashchange", () => panels.tops.clear());
