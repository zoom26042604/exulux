// Panel over the passive tree: what to take now, what comes next, and why. The same steps are numbered on the tree.
const plan = {
  data: null, who: null, act: null, road: null, // act: part of the build shown instead of the route (0: all of it). road: passives of every act
  open: true,
  FOCUS: { damage: "mostly damage", balanced: "damage and survival equally", survival: "mostly survival" },

  // "3 Intelligence, 2 Spell Damage": what the path goes through before its goal
  through(path) {
    const names = new Map();
    for (const n of path.slice(0, -1)) { const k = n.attribute ? this.data.attribute : n.name; names.set(k, (names.get(k) ?? 0) + 1); }
    return [...names].map(([name, n]) => n > 1 ? `${n} ${name}` : name).join(", ");
  },

  // Splits the route: what the free points pay for, then the rest
  split() {
    let spent = 0;
    const free = Math.max(0, app.me.points.free), steps = this.data.route.map((s, i) => {
      spent += s.path.length;
      return { ...s, n: i + 1, total: spent, now: spent <= free };
    });
    return { free, now: steps.filter(s => s.now), later: steps.filter(s => !s.now) };
  },

  step(s, action = "") {
    const ids = s.path.map(n => n.id ?? n), through = s.path[0]?.name ? this.through(s.path) : "";
    return `<li class="${s.now ? "paid" : ""}" data-ids="${value(ids)}"><button class="step" data-act="tree-show" data-v="${value(ids)}"><i class="num">${s.n ?? ""}</i>${s.icon ? `<img src="${icon(s.icon)}" alt="" width="64" height="64">` : ""}
      <span><b>${esc(s.name)}</b><small>${plural(ids.length, "point")}${through ? `, through ${esc(through)}` : ""}</small></span></button>
      <div>${s.stats.length ? `<p class="mod">${s.stats.map(esc).join("<br>")}</p>` : ""}${s.dps === undefined ? "" : effect(s.dps, s.ehp)}${action}</div></li>`;
  },

  route() {
    const { free, now, later } = this.split(), name = this.data.target?.name, sids = list => list.flatMap(s => s.path.map(n => n.sid));
    if (!now.length && !later.length) return name ? `<p>You have every passive of ${esc(name)}. Choose what comes next on the <a href="#builds">Builds page</a>.</p>` : "<p>No passive near you brings damage or survival that Path of Building can measure.</p>";
    const order = `<p class="hint">Most gain per point first, for ${this.FOCUS[app.me.focus]}. <a href="#settings">Change</a></p>`;
    return `${now.length ? `<h3>Take now</h3><p>${now.at(-1).total === free ? `This spends your ${plural(free, "point")}.` : `This spends ${now.at(-1).total} of your ${plural(free, "point")}.`}</p>${order}
        <ol class="plan-steps">${now.map((s, i) => this.step(s, `<p>${act("take", i ? `Take 1 to ${s.n}` : "Take it", { nodes: sids(now.slice(0, i + 1)) }, i === now.length - 1 ? "button" : "link")}</p>`)).join("")}</ol>` : ""}
      ${later.length ? `<h3>${now.length ? "Then" : "Take next"}</h3><p>${now.length ? "Keep this order as you earn points."
        : free ? `The first step needs ${later[0].total} points and you have ${free}. ${act("take", "Start its path", { nodes: later[0].path.slice(0, free).map(n => n.sid) }, "link")}`
        : "You have no point to spend. Keep this order as you earn some."}</p>${now.length ? "" : order}
        <ol class="plan-steps">${later.map(s => this.step(s, `<p class="hint">${plural(s.total - free, "more point")} needed</p>`)).join("")}</ol>` : ""}
      <p class="hint wide">Weapon set points come from the Books of Specialisation, up to 24 in the campaign. They are passive points like the others; on the tree, one of them can also go to a different passive in each weapon set. That only helps a build that switches weapons, so Exulux spends them as normal points.</p>`;
  },

  html() {
    const tabs = goal.follows() ? goal.tabs("Now") : "";
    if (this.act !== null) return tabs + this.part();
    const d = this.data, t = d?.target;
    if (!d) return tabs + "<h2>What to take</h2><p class=\"loading\">Calculating every path</p>";
    const list = nodes => nodes.map(n => act("tree-go", esc(n.name), n.id, "link")).join(", ");
    const mine = stage().nodes.filter(n => ["Notable", "Keystone"].includes(T.nodes[n.id]?.[2])).sort((a, b) => a.name.localeCompare(b.name));
    return `${tabs}<h2>What to take</h2><p>${t ? `Aiming for <b>${esc(t.name)}</b>. You have ${d.progress.have} of its ${d.progress.all} passives.`
      : `The notables near you that bring the most. Read each one first: Path of Building does not weigh every drawback. For a full route, <a href="#builds">aim for a build</a>.`}</p>
      ${this.route()}
      ${this.trials()}
      ${t && d.nearby.length ? `<details><summary>Strong passives near you, outside your build</summary><p class="hint">Read the full text before taking one: Path of Building does not weigh every drawback.</p><ol class="plan-steps">${
        d.nearby.map(s => this.step(s, `<p>${act("take", "Take it", { nodes: s.path.map(n => n.sid) }, "link")}</p>`)).join("")}</ol></details>` : ""}
      ${d.extra.length ? `<details><summary>${plural(d.extra.length, "passive")} you have that ${esc(t.name)} does not use</summary><p class="hint">Refund them when you need the points.</p><p class="names">${list(d.extra)}</p></details>` : ""}
      ${mine.length ? `<details><summary>Key passives you have (${mine.length})</summary><p class="names">${list(mine)}</p></details>` : ""}`;
  },

  // Ascendancy passives: each trial gives two points
  trials() {
    const list = this.data.ascendancy, points = app.me.points.ascendancy;
    if (!app.me.ascendancy && !list.length) return `<h3>Ascendancy</h3><p>Each trial gives you 2 ascendancy points. <a href="#settings">Choose your ascendancy</a> to see which passives to take first.</p>`;
    if (!list.length) return "";
    return `<h3>Ascendancy</h3><p>${points ? `You have taken ${plural(points, "point")} of 8. ` : ""}Each trial gives 2. Take them in this order.</p><ol class="plan-steps">${
      list.map((s, i) => this.step({ ...s, n: i + 1, now: true }, i ? "" : `<p>${act("take", "Take it", { nodes: s.path.map(n => n.sid) }, "link")}</p>`)).join("")}</ol>
      ${this.data.target ? "" : `<p class="hint">Only what Path of Building can measure counts here. Read the others on the tree before you choose.</p>`}`;
  },

  // One part of the build: the passives of an act, or everything in order
  parts() { return (this.road?.acts ?? []).filter(a => a.build && (!this.act || a.act <= this.act)); },
  part() {
    if (!this.road) return `<h2>${this.act ? `Act ${this.act}` : "The complete build"}</h2><p class="loading">Spreading the build over the acts</p>`;
    const got = s => s.path.every(i => state.alloc.has(i)) ? "<p class=\"up\">You have it</p>" : "";
    const list = steps => `<ol class="plan-steps">${steps.map((s, i) => this.step({ ...s, n: i + 1, now: true }, got(s) + (s.type === "Socket" ? goal.jewel(s.id, this.act) : ""))).join("")}</ol>`;
    const name = esc(this.road.name);
    if (!this.act) return `<h2>The complete build</h2><p>Every passive of ${name} is marked on the tree. Choose an act to see them in order.</p>`;
    const b = this.parts().at(-1).build, count = b.passives.reduce((n, s) => n + s.cost, 0);
    return `<h2>Act ${this.act}</h2><p>${name} takes ${plural(count, "passive point")} in this act. The numbers are on the tree, and the acts before are marked too.</p>
      ${b.ascendancy.length ? `<h3>Ascendancy, after the trial</h3>${list(b.ascendancy)}` : ""}<h3>Passives, in this order</h3>${b.passives.length ? list(b.passives) : "<p>Nothing new to take here.</p>"}`;
  },
  async showAct(act) {
    this.act = act; this.draw();
    const asked = app.me;
    try { if (!act) await goal.load(); this.road = await read("road"); } catch (e) { return say(e.message, true); }
    if (asked !== app.me || !$("plan")) return;
    this.draw(); tree.home(true);
    // the jewels to put in the sockets of this act come with the gear of the act
    if (act && this.parts().at(-1)?.build.passives.some(s => s.type === "Socket") && !goal.data.has(act)) {
      try { await goal.load(); } catch { return; }
      if (asked === app.me && this.act === act && $("plan")) this.draw();
    }
  },

  // Gives the steps to the tree, which numbers and colours them
  mark() {
    if (this.act === 0) { // everything, without numbers
      const ids = (app.me.plan ? stage().nodes : goal.data.get(0)?.stage.nodes ?? []).map(n => n.id);
      return tree.steps(ids.map(id => ({ now: true, ids: [id] })));
    }
    if (this.act) {
      const all = this.parts(), last = all.at(-1)?.build, steps = all.slice(0, -1).flatMap(a => [...a.build.passives, ...a.build.ascendancy]).map(s => ({ now: false, ids: s.path }));
      if (last) for (const list of [last.passives, last.ascendancy]) list.forEach((s, i) => steps.push({ n: i + 1, now: true, ids: s.path }));
      return tree.steps(steps);
    }
    if (!this.data) return tree.steps([]);
    const { now, later } = this.split(), ids = s => s.path.map(n => n.id);
    tree.steps([...[...now, ...later].map(s => ({ n: s.n, now: s.now, ids: ids(s) })), ...this.data.ascendancy.map((s, i) => ({ n: i + 1, now: true, ids: ids(s) }))]);
  },

  draw() {
    const box = $("plan");
    if (!box) return;
    const y = box.scrollTop, open = [...box.querySelectorAll("details")].map(d => d.open);
    box.innerHTML = this.html(); box.hidden = !this.open;
    box.querySelectorAll("details").forEach((d, i) => { d.open = !!open[i]; });
    box.scrollTop = y;
    $("t-plan").textContent = this.open ? "Hide the list" : "What to take"; $("t-plan").setAttribute("aria-expanded", this.open);
    this.mark();
  },

  async load(keep) {
    if (this.who !== app.me.id) { this.who = app.me.id; this.data = this.act = this.road = null; }
    goal.reset();
    this.act = goal.picked && goal.follows() ? goal.act : null;
    if (this.act !== null) {
      this.road = null;
      return this.showAct(this.act);
    }
    const first = !this.data || !keep, asked = app.me;
    this.draw(); // the last route stays while the new one is calculated
    $("plan").setAttribute("aria-busy", "true");
    try {
      const data = await read("route");
      if (asked !== app.me || !$("plan")) return;
      this.data = data; this.draw();
      if (first && this.act === null) tree.home();
    } catch (e) { say(e.message, true); }
    finally { $("plan")?.removeAttribute("aria-busy"); }
  },

  start() {
    const box = $("plan"), light = e => tree.light(JSON.parse(e.target.closest?.("[data-ids]")?.dataset.ids ?? "null"));
    box.addEventListener("pointerover", light); box.addEventListener("focusin", light);
    box.addEventListener("pointerleave", () => tree.light(null));
    $("t-plan").onclick = () => { this.open = !this.open; this.draw(); };
  },
};
actions["tree-show"] = ids => tree.over(ids);
actions["tree-which"] = name => tree.look(name);
actions["tree-go"] = id => tree.goTo(id);

views.passives = {
  html: tree.html,
  show(keep) { tree.show(keep); return plan.load(keep); },
  start() { tree.start(); plan.start(); },
};
