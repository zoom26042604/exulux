// Animations: the choice made in Windows, until the player makes another one in Settings.
const motion = {
  windows: matchMedia("(prefers-reduced-motion: reduce)"),
  chosen: null, // true or false once the player chose
  still() { return this.chosen === null ? this.windows.matches : !this.chosen; },
  show(chosen = this.chosen) { this.chosen = chosen; document.documentElement.classList.toggle("still", this.still()); },
  html() {
    return `<button class="gr-switch" id="motion" role="switch" aria-checked="${!this.still()}" data-act="motion" data-v="${this.still()}"><span><b>Animations</b><small>Starts with the choice made in Windows.</small></span><i></i></button>`;
  },

  // Fades from the page as it is to what `run` draws. The picture `from`, if given, travels to the one `land` finds in the new page
  change(run, from, land) {
    if (this.still() || !document.startViewTransition) return run();
    const name = (e, to) => { if (e) e.style.viewTransitionName = to; };
    let there;
    name(from, "moved");
    const t = document.startViewTransition(() => { name(from, ""); run(); if (from) name(there = land(), "moved"); });
    t.ready.catch(() => {}); // another change came first, or the window is hidden: the page is drawn all the same
    t.finished.finally(() => name(there, ""));
    return t.updateCallbackDone;
  },
};
motion.windows.addEventListener("change", () => motion.show());
motion.show();
actions.motion = async on => {
  motion.show(on); $("motion").outerHTML = motion.html(); $("motion").focus();
  try { await request("motion", { on }); } catch (e) { say(e.message, true); }
};
