// Under every page: the numbers that matter, and the road through the acts. The act chosen here is the one every page shows.
const hud = {
  shown: {}, turn: 0,
  NUMBERS: [["CombinedDPS", "damage per second", "damage"], ["TotalEHP", "effective hit pool", "hit pool"], ["EnergyShield", "shield"]],
  act: () => goal.act ?? goal.mine(),
  acts: () => app.over.acts.length ? [...app.over.acts.map(a => a.act), 0] : [],

  html() {
    const level = a => a ? app.over.acts.find(x => x.act === a).levels[1] : null;
    const stop = a => `<button class="stop" role="radio" data-act="hud-act" data-v="${a}" aria-label="${a ? `Act ${a}, level ${level(a)}` : "Complete build"}"><span>${a || "F"}</span><small>${a ? `<i>level </i>${level(a)}` : "final"}</small></button>`;
    return `<footer class="hud" aria-label="Numbers and acts"><dl class="figures">
      <div class="line">${this.NUMBERS.map(([k], i) => `<div class="${["big", "", "extra"][i]}"><dt data-of="${k}"></dt><dd data-n="${k}">–</dd></div>`).join("")}</div>
      <div class="line">${["Fire", "Cold", "Lightning", "Chaos"].map(e => `<div class="res ${e.toLowerCase()}"><dt>${e.toLowerCase()}</dt><dd data-n="${e}Resist" data-end="%">–</dd></div>`).join("")}</div></dl>
      ${this.acts().length ? `<div class="stops" role="radiogroup" aria-label="Act">${this.acts().map(stop).join("")}</div>` : ""}</footer>`;
  },

  // The numbers run to their new value, unless Windows asks for less motion
  count(cell, key, to) {
    const end = cell.dataset.end ?? "", from = this.shown[key] ?? to, still = matchMedia("(prefers-reduced-motion: reduce)").matches, start = performance.now();
    this.shown[key] = to;
    const tick = now => {
      if (this.shown[key] !== to || !cell.isConnected) return;
      const p = still || from === to ? 1 : Math.min(1, Math.max(0, now - start) / 600);
      cell.textContent = fmt(from + (to - from) * (1 - (1 - p) ** 3)) + end;
      if (p < 1) requestAnimationFrame(tick);
    };
    tick(start);
  },

  // have: the numbers of the character. want: those of the build at this act, once known
  fill(have, want) {
    const box = document.querySelector(".hud");
    if (!box) return;
    for (const cell of box.querySelectorAll("[data-n]")) {
      const v = have?.[cell.dataset.n] ?? 0;
      if (have && (v || cell.dataset.n !== "CombinedDPS")) this.count(cell, cell.dataset.n, v);
      else { delete this.shown[cell.dataset.n]; cell.textContent = "–"; }
    }
    for (const [key, long, short = long] of this.NUMBERS) box.querySelector(`[data-of="${key}"]`).textContent = want && key !== "EnergyShield" ? `of ${fmt(want[key] ?? 0)} ${short}` : long;
  },

  // After each action: the act may have changed on the page itself
  async sync() {
    if (alone()) return;
    goal.reset();
    const act = this.act(), acts = this.acts(), at = acts.indexOf(act), plan = app.me.plan, turn = ++this.turn;
    document.querySelectorAll(".stop").forEach((b, i) => { b.setAttribute("aria-checked", i === at); b.tabIndex = i === at ? 0 : -1; b.classList.toggle("done", i <= at); });
    document.querySelector(".stops")?.style.setProperty("--at", at / (acts.length - 1));
    if (!plan) this.fill(app.me.stage.stats, goal.follows() && goal.data.get(act)?.stage.stats);
    if (!goal.follows()) return;
    try {
      const g = await goal.load();
      if (g && turn === this.turn) plan ? this.fill(g.stage.stats) : this.fill(app.me.stage.stats, g.stage.stats);
    } catch { /* the page itself says what went wrong */ }
  },

  // What stands in the middle of a page stops above the footer, whatever its height
  measure: new ResizeObserver(([e]) => document.documentElement.style.setProperty("--hud", `${e.target.offsetHeight}px`)),
  start() { const box = document.querySelector(".hud"); this.measure.disconnect(); if (box) this.measure.observe(box); this.sync(); },
};
actions["hud-act"] = act => {
  const done = app.view === "campaign" && road.data ? actions["road-act"](act) : actions["goal-act"](act);
  hud.sync(); // the stop lights up at once, the numbers follow when they are ready
  return done;
};
document.addEventListener("keydown", e => {
  const step = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1 }[e.key], stop = step && e.target.closest?.(".stop");
  if (!stop) return;
  e.preventDefault();
  const next = step < 0 ? stop.previousElementSibling : stop.nextElementSibling;
  if (next) { next.focus(); next.click(); }
});
